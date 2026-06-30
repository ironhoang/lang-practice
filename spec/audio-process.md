# Audio Processing — Spec & Gap Analysis

> Chưa implement — đây là spec thiết kế.

---

## Quy trình tổng thể

```
Frontend (ghi âm)
        │  upload audio blob
        ▼
Audio Service  ──────────────────────────────────────────────────┐
        │                                                         │
        ▼                                                         │
[1] Silero VAD                                                    │
    Phát hiện đoạn có tiếng nói                                   │
        │                                                         │
        ▼                                                         │
[2] faster-whisper (ASR)                                          │
    Speech → Text                                                 │
        │                                                         │
        ▼                                                         │
[3] CTC Forced Alignment / WhisperX                               │
    Gắn timestamp từng từ vào audio                               │
        │                                                         │
        ▼                                                         │
[4] WavLM / wav2vec2 (Pronunciation)                              │
    So sánh phát âm user vs reference                             │
        │                                                         │
        ▼                                                         │
[5] GPT / DeepSeek (Feedback)                                     │
    Sinh nhận xét ngôn ngữ tự nhiên                               │
        │                                                         ▼
        └──────────────────────────────────────────► PostgreSQL (lưu kết quả)
```

---

## Hiện trạng hệ thống

### Có sẵn

| Thành phần | Trạng thái |
|------------|------------|
| Frontend (React/Vite) | Có, ghi âm kiểm tra ≥ 2 giây, **không gửi audio lên server** |
| FastAPI microservices (auth, user, catalog, progress, gateway) | Có |
| PostgreSQL | Có |
| Reference audio URLs (Cloudflare R2 CDN) | Có (`audio_url` trong `phrases`, `examples`) |
| Docker Compose | Có, **chưa có audio-service** |

### Còn thiếu

| Thành phần | Lý do cần |
|------------|-----------|
| **Audio Service** (FastAPI mới) | Nhận audio upload, điều phối toàn bộ pipeline |
| **Silero VAD** | Phát hiện speech, cắt silence đầu/cuối |
| **faster-whisper** | Transcribe audio thành text |
| **CTC Forced Alignment / WhisperX** | Gắn timestamp từng từ để biết user đọc sai chỗ nào |
| **WavLM / wav2vec2** | So sánh pronunciation score |
| **GPT / DeepSeek** | Sinh feedback ngôn ngữ tự nhiên |
| **Storage cho user audio** | R2 bucket riêng hoặc local volume |
| **Task queue (Celery + Redis)** | Xử lý audio async, tránh timeout HTTP |
| **DB schema** | Bảng lưu submission, transcription, score, feedback |
| **Frontend gửi audio** | Hiện chỉ check duration, không upload |
| **Proto / gateway route** | Expose audio endpoint qua API Gateway |

---

## Kiến trúc Audio Service

### Service mới: `lang-practice-audio`

```
lang-practice-audio/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── routers/
│   │   └── submissions.py     # POST /audio/submissions
│   ├── services/
│   │   ├── vad.py             # Silero VAD
│   │   ├── asr.py             # faster-whisper
│   │   ├── alignment.py       # WhisperX / CTC
│   │   ├── pronunciation.py   # WavLM / wav2vec2
│   │   └── feedback.py        # GPT / DeepSeek
│   ├── tasks/
│   │   └── process_audio.py   # Celery task
│   ├── models.py              # SQLAlchemy models
│   └── schemas.py             # Pydantic schemas
├── requirements.txt
├── Dockerfile
└── alembic/
```

### Luồng xử lý trong service

```
POST /audio/submissions
        │
        ├─ Validate: file format (wav/webm/ogg), size ≤ 10MB
        ├─ Upload blob → MinIO (bucket: user-recordings)
        ├─ Tạo record `audio_submissions` (status=pending)
        └─ Enqueue Celery task → trả ngay submission_id + status=pending

Celery worker nhận task:
        │
        ├─ [1] Silero VAD
        │      Nếu no_speech → status=failed, reason=no_speech
        │
        ├─ [2] faster-whisper
        │      transcript text
        │
        ├─ [3] WhisperX Alignment
        │      word-level timestamps [{word, start, end}]
        │
        ├─ [4] Pronunciation Score
        │      So sánh MFCCs / embeddings user vs reference audio_url
        │      Trả về score (0.0–1.0) và danh sách từ phát âm sai
        │
        ├─ [5] GPT / DeepSeek Feedback
        │      Input: target_text, transcript, mispronounced_words, score
        │      Output: feedback_text (tiếng Việt hoặc tiếng Anh)
        │
        └─ Cập nhật DB: status=completed, ghi đủ kết quả
```

### Polling từ Frontend

```
POST /audio/submissions  →  { submission_id, status: "pending" }
GET  /audio/submissions/:id  →  { status, score, feedback, ... }

Frontend poll mỗi 2 giây đến khi status = "completed" | "failed"
```

---

## Database Schema (schema: `audio`)

### Bảng `audio_submissions`

```
id                uuid        PK
user_id           uuid        FK → users
exercise_type     enum        'phrase' | 'example'
target_id         uuid        FK → phrases.id HOẶC examples.id
target_text       text        text cần đọc
reference_url     varchar     URL reference audio (từ CDN)
user_audio_url    varchar     URL recording của user (MinIO)
status            enum        pending | processing | completed | failed
failure_reason    varchar     NULL | no_speech | processing_error
created_at        timestamptz
completed_at      timestamptz NULL
```

### Bảng `audio_results`

```
id                uuid        PK
submission_id     uuid        FK → audio_submissions  UNIQUE
transcript        text        Kết quả ASR
word_alignments   jsonb       [{word, start, end, score}]
pronunciation_score float     0.0 – 1.0
mispronounced     jsonb       [{word, expected_phoneme, actual_phoneme}]
feedback_text     text        Nhận xét từ GPT/DeepSeek
created_at        timestamptz
```

---

## API Endpoints

### Audio Service (port 8005)

| Method | Path | Mô tả |
|--------|------|-------|
| `POST` | `/audio/submissions` | Upload audio, tạo submission, enqueue task |
| `GET`  | `/audio/submissions/:id` | Lấy kết quả (poll) |
| `GET`  | `/audio/submissions?unit_id=&user_id=` | Lịch sử submission của user trong unit |

### Request `POST /audio/submissions`

```
Content-Type: multipart/form-data

file          (binary)    audio blob (webm/wav/ogg)
exercise_type (string)    "phrase" | "example"
target_id     (uuid)      ID của phrase hoặc example
reference_url (string)    URL reference audio
unit_id       (uuid)      để link với progress
```

### Response

```json
{
  "submission_id": "...",
  "status": "pending",
  "poll_url": "/audio/submissions/..."
}
```

### Kết quả khi `completed`

```json
{
  "submission_id": "...",
  "status": "completed",
  "transcript": "Stick to a routine",
  "pronunciation_score": 0.82,
  "mispronounced": [
    { "word": "routine", "hint": "Đọc là /ruːˈtiːn/, không phải /ˈruːtaɪn/" }
  ],
  "feedback_text": "Phát âm khá tốt! Chỉ cần chú ý từ 'routine' — trọng âm rơi vào âm tiết thứ hai.",
  "word_alignments": [
    { "word": "Stick",   "start": 0.1, "end": 0.4 },
    { "word": "to",      "start": 0.4, "end": 0.55 },
    { "word": "a",       "start": 0.55, "end": 0.65 },
    { "word": "routine", "start": 0.65, "end": 1.1 }
  ]
}
```

---

## Docker Compose — Service cần thêm

```yaml
# Thêm vào lang-practice-infra/docker-compose.yml

  redis:
    image: redis:7-alpine
    expose: ["6379"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER:-minioadmin}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD:-minioadmin}
    volumes:
      - minio_data:/data
    ports:
      - "9000:9000"   # S3 API
      - "9001:9001"   # Web console (http://localhost:9001)
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 5s
      timeout: 5s
      retries: 5

  audio-service:
    build:
      context: ../lang-practice-audio
      dockerfile: Dockerfile
    environment:
      DATABASE_URL: postgresql+asyncpg://${POSTGRES_USER:-app_user}:${POSTGRES_PASSWORD:-secret}@db:5432/${POSTGRES_DB:-langpractice}
      DB_SCHEMA: audio
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
      MINIO_ACCESS_KEY: ${MINIO_ROOT_USER:-minioadmin}
      MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD:-minioadmin}
      MINIO_BUCKET: user-recordings
      MINIO_SECURE: "false"
      OPENAI_API_KEY: ${OPENAI_API_KEY}     # hoặc DeepSeek key
      WHISPER_MODEL: base                   # tiny | base | small | medium
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    ports:
      - "8005:8005"

  audio-worker:
    build:
      context: ../lang-practice-audio
      dockerfile: Dockerfile
    command: celery -A app.tasks worker --loglevel=info
    environment:
      DATABASE_URL: postgresql+asyncpg://${POSTGRES_USER:-app_user}:${POSTGRES_PASSWORD:-secret}@db:5432/${POSTGRES_DB:-langpractice}
      DB_SCHEMA: audio
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
      MINIO_ACCESS_KEY: ${MINIO_ROOT_USER:-minioadmin}
      MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD:-minioadmin}
      MINIO_BUCKET: user-recordings
      MINIO_SECURE: "false"
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      WHISPER_MODEL: base
    depends_on:
      - audio-service
      - redis
      - minio
```

Thêm `minio_data` vào block `volumes:` trong docker-compose.yml (cùng cấp với `postgres_data`).

### Route thêm vào Gateway

```python
# lang-practice-gateway/app/config.py
AUDIO_SERVICE_URL: str = "http://audio-service:8005"
```

---

## Frontend — Thay đổi cần làm

### Hiện tại (spec `lession-from-unit.md`)

```
Recording → check ≥ 2s → PASS
(Không gửi audio, không có feedback)
```

### Sau khi có Audio Service

```
Recording → upload → poll → hiển thị score + feedback
```

### Luồng mới trong `LessionPage`

```
1. User bấm ghi âm
2. Ghi âm (MediaRecorder API → blob webm)
3. Bấm dừng → tính thời gian:
   - < 2s → "Hãy đọc ít nhất 2 giây", thử lại
   - ≥ 2s → POST /audio/submissions (upload blob)
4. Hiển thị "Đang phân tích..." + spinner
5. Poll GET /audio/submissions/:id mỗi 2s
6. Khi completed:
   - score ≥ 0.7 → PASS, hiển thị feedback nhẹ, chuyển bài tiếp
   - score < 0.7 → hiển thị mispronounced words + feedback + nút "Thử lại" / "Bỏ qua"
7. Khi failed (no_speech):
   - "Không phát hiện giọng nói, hãy thử lại"
```

### Component mới cần viết

| File | Mô tả |
|------|-------|
| `src/api/audio.ts` | `submitAudio()`, `getSubmission()` |
| `src/components/PronunciationExercise.tsx` | Thay thế logic ghi âm hiện tại |
| `src/components/FeedbackPanel.tsx` | Hiển thị score, mispronounced, feedback text |
| `src/hooks/useAudioSubmission.ts` | Upload + poll logic |

---

## Thứ tự implement

| # | Việc cần làm | Phụ thuộc |
|---|-------------|-----------|
| 1 | Tạo `lang-practice-audio` service skeleton | — |
| 2 | Thêm Redis vào docker-compose | — |
| 3 | DB schema `audio_submissions` + `audio_results` | 1 |
| 4 | API `POST /audio/submissions` (nhận file, lưu R2, enqueue) | 2, 3 |
| 5 | Celery worker + Silero VAD step | 4 |
| 6 | faster-whisper ASR step | 5 |
| 7 | WhisperX Alignment step | 6 |
| 8 | WavLM / wav2vec2 Pronunciation step | 7 |
| 9 | GPT / DeepSeek Feedback step | 8 |
| 10 | Gateway route `/audio/*` | 4 |
| 11 | Frontend: upload audio + poll | 10 |
| 12 | Frontend: FeedbackPanel component | 11 |

---

## Lưu ý thiết kế

- **Async bắt buộc**: Xử lý audio có thể mất 3–10s tùy model → không thể trả sync HTTP. Dùng Celery + Redis.
- **Model size vs latency**: `whisper base` nhanh nhưng kém chính xác; `whisper small` cân bằng hơn. Cấu hình qua env `WHISPER_MODEL`.
- **No reference audio fallback**: Nếu `reference_url = null`, bỏ qua bước pronunciation scoring, chỉ làm ASR + feedback dựa trên transcript.
- **Score threshold**: 0.7 là ngưỡng PASS mặc định, có thể cấu hình per-level (A1/A2 dễ hơn B2/C1).
- **User audio storage**: Lưu MinIO bucket `user-recordings`, TTL 30 ngày (không cần giữ mãi). MinIO tương thích S3 API (`boto3` / `minio` Python SDK đều dùng được).
- **MinIO Web Console**: Truy cập `http://localhost:9001` để xem/xoá file trong lúc dev.
- **Production**: Có thể swap MinIO → Cloudflare R2 / AWS S3 chỉ bằng đổi env `MINIO_ENDPOINT` + credentials, không cần sửa code.
- **Privacy**: Không dùng audio của user để train lại model mà không có consent rõ ràng.
