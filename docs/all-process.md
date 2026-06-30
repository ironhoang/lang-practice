# Hướng dẫn chạy toàn bộ hệ thống (Full Stack + Audio Pipeline)

## Tổng quan kiến trúc

```
Browser / App
    │
    ▼
Gateway :8000  (httpx reverse proxy)
    ├── /auth      → auth-service   :8001
    ├── /users     → user-service   :8002
    ├── /catalog   → catalog-service:8003
    ├── /progress  → progress-service:8004
    └── /audio     → audio-service  :8005
                          │
                    Redis (broker)
                          │
                    audio-worker  (Celery)
                          │
              ┌─────────────────────────┐
              │  Silero VAD             │
              │  faster-whisper ASR     │
              │  wav2vec2 Pronunciation │
              │  OpenAI / DeepSeek LLM  │
              └─────────────────────────┘
                          │
                       MinIO (object storage)
                       PostgreSQL (8 schemas)
```

### Danh sách services

| Service         | Port  | Mô tả                                     |
|-----------------|-------|-------------------------------------------|
| gateway         | 8000  | Reverse proxy, JWT auth header inject      |
| auth-service    | 8001  | Đăng ký / đăng nhập / refresh token        |
| user-service    | 8002  | Profile người dùng                         |
| catalog-service | 8003  | Units, phrases, examples + audio URLs      |
| progress-service| 8004  | Tiến độ học theo unit                      |
| audio-service   | 8005  | Upload + poll kết quả phát âm              |
| audio-worker    | —     | Celery worker xử lý pipeline audio         |
| redis           | 6379  | Celery broker + backend                    |
| minio           | 9000/9001 | Object storage (WAV / WebM)           |
| db (PostgreSQL) | 5432  | Tất cả data, schema riêng mỗi service      |

---

## Yêu cầu

- **Docker Desktop** ≥ 24 (hoặc Docker Engine + Compose v2)
- **Node.js** ≥ 20 + npm (cho frontend)
- **Git**
- RAM: ít nhất 4 GB (audio-worker load model ~360 MB)

---

## Lần đầu khởi chạy

### Bước 1 — Cấu hình môi trường

```bash
cd lang-practice-infra
cp .env.example .env
```

Mở `.env` và điền:

```env
SECRET_KEY=<chạy: openssl rand -hex 32>
POSTGRES_PASSWORD=<mật khẩu tuỳ chọn>

# Chọn LLM provider (hoặc bỏ trống → dùng fallback cứng)
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...

# Hoặc DeepSeek (rẻ hơn)
# LLM_PROVIDER=deepseek
# DEEPSEEK_API_KEY=...
```

MinIO mặc định dùng `minioadmin / minioadmin` — có thể giữ nguyên cho môi trường dev.

---

### Bước 2 — Build + Start toàn bộ stack

```bash
make init
```

Lệnh này gồm 2 bước liên tiếp:
1. `make start` — build images, khởi động từng service theo đúng thứ tự, chờ healthy
2. `make setup` — chạy Alembic migration cho tất cả 5 service, seed dữ liệu catalog

Quá trình lần đầu tốn ~5–10 phút (download model wav2vec2 ~360 MB vào Docker volume `hf_cache`).

Sau khi xong:
- Gateway: http://localhost:8000
- MinIO Console: http://localhost:9001 (minioadmin / minioadmin)

---

## Ngày thường

### Khởi động lại

```bash
make start          # start tất cả services
```

### Dừng

```bash
make down           # dừng, giữ nguyên data
make down-clean     # dừng + xoá toàn bộ volumes (reset data)
```

### Xem trạng thái

```bash
make ps             # docker compose ps
```

---

## Frontend

```bash
cd lang-practice-web
npm install
npm run dev         # http://localhost:5173
```

Frontend gọi gateway qua `VITE_API_BASE_URL` (mặc định `http://localhost:8000`).

---

## Audio Pipeline — Vận hành

### Khởi động riêng audio stack (khi debug)

```bash
make start-audio    # Redis + MinIO + audio-service + audio-worker
```

### Dừng audio stack

```bash
make stop-audio
```

### Xem logs audio

```bash
make logs-audio     # cả audio-service lẫn audio-worker cùng lúc
make logs-worker    # chỉ worker
```

### Rebuild sau khi thay đổi code audio

```bash
make rebuild-audio  # build lại audio-service + audio-worker
```

---

## Kiểm tra Audio Pipeline thủ công

### Tạo file âm thanh test

```bash
ffmpeg -f lavfi -i 'sine=frequency=440:duration=3' test.wav
# hoặc record mic:
ffmpeg -f avfoundation -i ':0' -t 3 test.wav    # macOS
ffmpeg -f alsa -i default -t 3 test.wav          # Linux
```

### Upload và lấy submission_id

```bash
make test-audio
```

Kết quả trả về JSON có `submission_id`.

### Poll kết quả (thay `<id>` bằng submission_id)

```bash
make poll-audio ID=<submission_id>
```

Chờ đến khi `"status": "completed"` xuất hiện. Lần đầu tốn ~20–30 giây (load model).

### Ví dụ kết quả thành công

```json
{
  "submission_id": "abc123...",
  "status": "completed",
  "transcript": "stick to a routine",
  "pronunciation_score": 0.82,
  "mispronounced": [],
  "feedback_text": "Phát âm tốt! Hãy chú ý ...",
  "word_alignments": [
    { "word": "stick", "start": 0.1, "end": 0.4, "score": 0.91 },
    ...
  ]
}
```

---

## Celery Worker

### Xem task đang xử lý

```bash
make worker-inspect
```

### Xem task đang chờ trong queue

```bash
make worker-queue
```

---

## Migration

### Tạo migration mới sau khi thay đổi model

```bash
# audio-service
make migrate-gen-audio MSG="add column X"

# service khác (ví dụ catalog-service)
make migrate-gen-catalog-service MSG="add column Y"
```

### Sync audio URLs từ HTML vào DB (catalog)

```bash
make sync-audio
```

---

## Luồng hoàn chỉnh khi người dùng phát âm

```
1. [Browser] Thu âm WebM qua MediaRecorder
        ↓
2. [Frontend] POST /audio/submissions  (FormData: file + exercise_type + target_text ...)
        ↓ Gateway inject x-user-id từ JWT
3. [audio-service] Lưu file → MinIO, tạo AudioSubmission (status=pending), enqueue Celery task
        ↓
4. [audio-worker] Celery nhận task process_audio:
        a. Silero VAD → kiểm tra có giọng nói không
        b. faster-whisper → transcript + word timestamps
        c. alignment.py → chuẩn hoá word_alignments
        d. wav2vec2 → pronunciation_score, mispronounced[]
        e. OpenAI/DeepSeek → feedback_text (tiếng Việt)
        f. Lưu AudioResult, cập nhật AudioSubmission → completed
        ↓
5. [Frontend] Poll GET /audio/submissions/{id} mỗi 2s
        ↓ status = completed
6. [FeedbackPanel] Hiện score, từ sai, feedback
        ↓ score ≥ 0.7 → "Tiếp tục" (next exercise)
          score < 0.7 → "Thử lại" hoặc "Bỏ qua"
```

---

## Xử lý sự cố thường gặp

### audio-worker không nhận task

```bash
make logs-worker
# Thường do REDIS_URL sai hoặc redis chưa ready
make worker-inspect   # nếu trả về empty list → worker đang idle, bình thường
```

### MinIO bucket không tồn tại

Bucket `user-recordings` được tạo tự động khi audio-service start (`ensure_bucket()`).
Nếu lỗi, vào console http://localhost:9001 và tạo thủ công.

### Model wav2vec2 download lại mỗi lần rebuild

Docker volume `hf_cache` lưu model. Chỉ bị mất khi chạy `make down-clean`.
Kiểm tra:
```bash
docker volume ls | grep hf_cache
```

### LLM trả về fallback cứng

Nếu `OPENAI_API_KEY` trống, feedback trả về câu mặc định. Điền key vào `.env` và:
```bash
cd lang-practice-infra && docker compose up -d audio-service audio-worker
```

### TypeScript lỗi ở frontend

```bash
cd lang-practice-web && npx tsc --noEmit
```
