# Audio Processing — Implementation Steps

> Mỗi step được thiết kế để Claude hoàn thành trong 1 session.  
> Mỗi step có scope rõ ràng, file cụ thể, và tiêu chí "done" kiểm tra được.

---

## Tổng quan thứ tự

```
Step 1  Infrastructure          Redis + MinIO vào docker-compose
Step 2  Service skeleton        lang-practice-audio boot được
Step 3  DB schema               audio_submissions + audio_results
Step 4  Upload endpoint         POST /audio/submissions (lưu MinIO + DB)
Step 5  Celery + polling        Async task stub + GET /audio/submissions/:id
Step 6  VAD                     Silero VAD trong task
Step 7  ASR                     faster-whisper trong task
Step 8  Alignment               WhisperX trong task
Step 9  Pronunciation score     WavLM / wav2vec2 trong task
Step 10 Feedback                GPT / DeepSeek trong task
Step 11 Gateway routing         /audio/* qua API Gateway
Step 12 Frontend API + hook     upload + poll logic
Step 13 Frontend UI             PronunciationExercise + FeedbackPanel
```

---

## Step 1 — Infrastructure: Redis + MinIO

**Mục tiêu:** Thêm Redis và MinIO vào docker-compose, 2 service boot sạch.

**Files thay đổi:**
- `lang-practice-infra/docker-compose.yml` — thêm `redis`, `minio`, `minio_data` volume
- `lang-practice-infra/.env.example` — thêm `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`

**Không chạm đến:** các service hiện có, `.env` thật.

**Done khi:**
```bash
docker compose up redis minio
# → redis healthy
# → minio healthy, http://localhost:9001 mở được (login minioadmin/minioadmin)
```

---

## Step 2 — Service skeleton: `lang-practice-audio`

**Mục tiêu:** Tạo service mới boot được, có `/health` endpoint, kết nối được DB.

**Files tạo mới:**
```
lang-practice-audio/
├── app/
│   ├── __init__.py
│   ├── main.py          FastAPI app, mount router, lifespan DB init
│   ├── config.py        pydantic-settings, đọc env
│   ├── database.py      async engine + session
│   ├── models.py        placeholder (chưa có table thật)
│   └── schemas.py       placeholder
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/        (rỗng)
├── requirements.txt     fastapi, uvicorn, asyncpg, sqlalchemy, alembic, pydantic-settings
└── Dockerfile
```

**Thêm vào docker-compose:**
```yaml
audio-service:
  build: ../lang-practice-audio
  ports: ["8005:8005"]
  depends_on: [db, redis, minio]
```

**Done khi:**
```bash
docker compose up audio-service
curl http://localhost:8005/health
# → {"status": "ok"}
```

---

## Step 3 — DB schema: audio_submissions + audio_results

**Mục tiêu:** Tạo SQLAlchemy models và Alembic migration cho 2 bảng mới.

**Files thay đổi:**
- `lang-practice-audio/app/models.py` — viết đầy đủ 2 model
- `lang-practice-audio/alembic/versions/<timestamp>_init_audio.py` — migration tạo schema `audio` + 2 bảng

**Schema cần tạo:**

```
audio.audio_submissions
  id, user_id, exercise_type (enum), target_id, target_text,
  reference_url, user_audio_url, status (enum), failure_reason,
  created_at, completed_at

audio.audio_results
  id, submission_id (FK UNIQUE), transcript, word_alignments (jsonb),
  pronunciation_score, mispronounced (jsonb), feedback_text, created_at
```

**Done khi:**
```bash
docker compose exec audio-service alembic upgrade head
# → bảng tồn tại trong DB, không lỗi
```

---

## Step 4 — Upload endpoint: POST /audio/submissions

**Mục tiêu:** Nhận file audio từ client, upload lên MinIO, tạo record DB, trả `submission_id`.  
Chưa có Celery — chỉ lưu, không xử lý.

**Files thay đổi/tạo:**
- `lang-practice-audio/app/services/storage.py` — MinIO client (boto3), hàm `upload_audio(file_bytes, filename) → url`
- `lang-practice-audio/app/routers/submissions.py` — `POST /audio/submissions`
- `lang-practice-audio/app/schemas.py` — `SubmissionCreate`, `SubmissionResponse`
- `lang-practice-audio/app/main.py` — mount router

**Request:**
```
multipart/form-data:
  file          audio blob
  exercise_type "phrase" | "example"
  target_id     uuid
  target_text   string
  reference_url string (optional)
  unit_id       uuid
```

**Response:**
```json
{ "submission_id": "...", "status": "pending", "poll_url": "/audio/submissions/..." }
```

**Done khi:**
```bash
curl -X POST http://localhost:8005/audio/submissions \
  -F "file=@test.wav" -F "exercise_type=phrase" \
  -F "target_id=..." -F "target_text=Stick to a routine"
# → submission_id trả về
# → file xuất hiện trong MinIO console
# → record trong DB với status=pending
```

---

## Step 5 — Celery + polling: GET /audio/submissions/:id

**Mục tiêu:** Celery task chạy async (stub, chưa làm AI), GET endpoint để poll kết quả.  
Sau step này luồng end-to-end hoạt động với dữ liệu giả.

**Files thay đổi/tạo:**
- `lang-practice-audio/app/celery_app.py` — Celery instance, kết nối Redis
- `lang-practice-audio/app/tasks/process_audio.py` — task `process_audio(submission_id)`:
  - Cập nhật status → processing
  - Sleep 2s (giả lập xử lý)
  - Tạo `audio_results` với dữ liệu giả
  - Cập nhật status → completed
- `lang-practice-audio/app/routers/submissions.py` — thêm `GET /audio/submissions/{id}`
- `lang-practice-audio/app/routers/submissions.py` — `POST` enqueue task sau khi lưu
- `lang-practice-infra/docker-compose.yml` — thêm `audio-worker` service

**Done khi:**
```bash
# POST tạo submission → trả pending
# GET /audio/submissions/:id → lúc đầu "processing", sau 2s "completed" với dummy data
```

---

## Step 6 — Silero VAD

**Mục tiêu:** Thay dummy step đầu tiên bằng Silero VAD thật.

**Files thay đổi/tạo:**
- `lang-practice-audio/requirements.txt` — thêm `torch`, `torchaudio`, `silero-vad`
- `lang-practice-audio/app/services/vad.py` — hàm `detect_speech(audio_bytes) → bool`
  - Download file từ MinIO
  - Chạy Silero VAD
  - Return `True` nếu có speech, `False` nếu silence
- `lang-practice-audio/app/tasks/process_audio.py` — gọi `detect_speech`, nếu False → `status=failed, failure_reason=no_speech`

**Done khi:**
```bash
# Upload file có giọng nói → task tiếp tục sang bước tiếp (dummy)
# Upload file im lặng → status=failed, failure_reason=no_speech
```

---

## Step 7 — ASR: faster-whisper

**Mục tiêu:** Transcribe audio thành text, lưu vào `audio_results.transcript`.

**Files thay đổi/tạo:**
- `lang-practice-audio/requirements.txt` — thêm `faster-whisper`
- `lang-practice-audio/app/services/asr.py` — hàm `transcribe(audio_path) → str`
  - Load model từ env `WHISPER_MODEL` (mặc định `base`)
  - Trả về transcript text
- `lang-practice-audio/app/tasks/process_audio.py` — gọi `transcribe`, lưu vào `audio_results.transcript`

**Done khi:**
```bash
# Upload "Stick to a routine" → audio_results.transcript = "Stick to a routine" (hoặc gần đúng)
```

---

## Step 8 — Alignment: WhisperX

**Mục tiêu:** Gắn timestamp từng từ, lưu vào `audio_results.word_alignments`.

**Files thay đổi/tạo:**
- `lang-practice-audio/requirements.txt` — thêm `whisperx`
- `lang-practice-audio/app/services/alignment.py` — hàm `align(audio_path, transcript) → list[WordTimestamp]`
  - Chạy WhisperX forced alignment
  - Trả về `[{word, start, end}]`
- `lang-practice-audio/app/tasks/process_audio.py` — gọi `align`, lưu vào `audio_results.word_alignments` (jsonb)

**Done khi:**
```bash
# audio_results.word_alignments = [{"word":"Stick","start":0.1,"end":0.4}, ...]
```

---

## Step 9 — Pronunciation score: WavLM / wav2vec2

**Mục tiêu:** So sánh phát âm user với reference, lưu score và danh sách từ sai.

**Files thay đổi/tạo:**
- `lang-practice-audio/requirements.txt` — thêm `transformers`, `librosa`
- `lang-practice-audio/app/services/pronunciation.py` — hàm `score_pronunciation(user_audio, reference_url, word_alignments) → PronunciationResult`
  - Nếu `reference_url` là None → skip, trả score=None
  - Download reference audio
  - Trích xuất embeddings (WavLM hoặc wav2vec2) theo từng word segment
  - Cosine similarity per word → overall score
  - Trả `{score: float, mispronounced: [{word, hint}]}`
- `lang-practice-audio/app/tasks/process_audio.py` — gọi, lưu vào `audio_results`

**Done khi:**
```bash
# audio_results.pronunciation_score = 0.0–1.0
# audio_results.mispronounced = [{word: "routine", hint: "..."}] hoặc []
```

---

## Step 10 — Feedback: GPT / DeepSeek

**Mục tiêu:** Sinh nhận xét tự nhiên bằng tiếng Việt, lưu vào `audio_results.feedback_text`.

**Files thay đổi/tạo:**
- `lang-practice-audio/requirements.txt` — thêm `openai` (hoặc `httpx` cho DeepSeek)
- `lang-practice-audio/app/services/feedback.py` — hàm `generate_feedback(target_text, transcript, score, mispronounced) → str`
  - Build prompt với context
  - Gọi GPT-4o-mini hoặc DeepSeek
  - Trả về feedback_text tiếng Việt
- `lang-practice-audio/app/tasks/process_audio.py` — gọi, lưu `feedback_text`, set `status=completed`

**Done khi:**
```bash
# audio_results.feedback_text = "Phát âm khá tốt! Chú ý từ 'routine'..."
# status = completed
```

---

## Step 11 — Gateway routing: /audio/*

**Mục tiêu:** API Gateway (port 8000) forward `/audio/*` đến `audio-service:8005`.

**Files thay đổi:**
- `lang-practice-gateway/app/config.py` — thêm `AUDIO_SERVICE_URL`
- `lang-practice-gateway/app/` — thêm route proxy `/audio/{path}` (httpx reverse proxy, cùng pattern với các service khác)
- `lang-practice-infra/docker-compose.yml` — thêm `AUDIO_SERVICE_URL` vào env của gateway, thêm `audio-service` vào `depends_on`

**Done khi:**
```bash
curl -X POST http://localhost:8000/audio/submissions -F "file=@test.wav" ...
# → cùng kết quả như gọi thẳng port 8005
```

---

## Step 12 — Frontend: API client + useAudioSubmission hook

**Mục tiêu:** TypeScript layer để upload audio và poll kết quả.

**Files tạo mới:**
- `lang-practice-web/src/api/audio.ts`
  ```ts
  submitAudio(blob: Blob, params): Promise<{ submission_id, poll_url }>
  getSubmission(id: string): Promise<SubmissionResult>
  ```
- `lang-practice-web/src/hooks/useAudioSubmission.ts`
  ```ts
  // upload blob → bắt đầu poll mỗi 2s → trả { status, result, error }
  useAudioSubmission(): { submit, status, result, reset }
  ```

**Types cần thêm vào `src/api/audio.ts`:**
```ts
interface SubmissionResult {
  submission_id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  transcript?: string
  pronunciation_score?: number
  mispronounced?: { word: string; hint: string }[]
  feedback_text?: string
  failure_reason?: string
}
```

**Done khi:**
```ts
// hook tự dọn interval khi unmount, không leak
// status chuyển: idle → uploading → polling → completed | failed
```

---

## Step 13 — Frontend UI: PronunciationExercise + FeedbackPanel

**Mục tiêu:** Thay logic ghi âm hiện tại bằng flow upload + feedback.

**Files thay đổi/tạo:**
- `lang-practice-web/src/components/PronunciationExercise.tsx`
  - Dùng `useAudioSubmission` hook
  - State: `idle → recording → uploading → polling → done`
  - Gọi `submit()` khi dừng ghi âm (nếu ≥ 2s)
  - Hiện spinner khi polling
- `lang-practice-web/src/components/FeedbackPanel.tsx`
  - Hiện score (0–100%), danh sách từ sai, feedback_text
  - Nút "Thử lại" (nếu score < 0.7) và "Tiếp tục" (luôn có)

**Logic pass/fail:**
```
score >= 0.7 → PASS, tự động chuyển bài sau 2s
score < 0.7  → FAIL, hiện FeedbackPanel, user chọn thử lại hoặc bỏ qua
failure_reason = no_speech → toast "Không phát hiện giọng nói"
```

**Done khi:**
- Ghi âm → upload → spinner → hiện feedback
- Không có memory leak (interval dọn khi unmount)
- `audio_url = null` → nút 🔈 ẩn, flow vẫn chạy bình thường

---

## Checklist tổng

| Step | Mô tả | Status |
|------|-------|--------|
| 1 | Redis + MinIO docker-compose | ⬜ |
| 2 | audio-service skeleton | ⬜ |
| 3 | DB schema migration | ⬜ |
| 4 | Upload endpoint + MinIO | ⬜ |
| 5 | Celery setup + polling | ⬜ |
| 6 | Silero VAD | ⬜ |
| 7 | faster-whisper ASR | ⬜ |
| 8 | WhisperX Alignment | ⬜ |
| 9 | Pronunciation score | ⬜ |
| 10 | GPT/DeepSeek Feedback | ⬜ |
| 11 | Gateway routing | ⬜ |
| 12 | Frontend hook | ⬜ |
| 13 | Frontend UI | ⬜ |
