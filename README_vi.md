# Lang Practice

Nền tảng học tiếng Anh ứng dụng AI — nơi người học không chỉ đọc bài mà còn được AI **nhận xét phát âm theo thời gian thực**, **chấm điểm từng từ** và **đưa ra phản hồi cá nhân hóa bằng tiếng Việt**. Hệ thống được xây dựng theo kiến trúc microservice thực thụ, kết hợp gRPC nội bộ, JWT authentication, async task queue — là môi trường thực hành thiết kế hệ thống phân tán kết hợp AI end-to-end.

---

## Tính năng nổi bật

### Luyện phát âm với AI

- **Ghi âm trực tiếp trên trình duyệt** — người dùng nhấn mic, đọc câu tiếng Anh, hệ thống nhận file audio (WebM/WAV/OGG).
- **Speech-to-Text bằng Whisper** (`faster-whisper`, chạy trên CPU, quantized int8) — nhận diện chính xác những gì người dùng đã đọc.
- **Chấm điểm phát âm từng từ bằng Wav2Vec2** (Facebook, `wav2vec2-base`) — so sánh embedding âm thanh với văn bản gốc, phát hiện từ nào phát âm chưa đúng và gán confidence score.
- **Căn chỉnh word-level alignment** — biết chính xác từng từ xuất hiện tại giây thứ mấy trong file audio.
- **Phản hồi tự nhiên từ LLM (DeepSeek / OpenAI)** — AI đóng vai giáo viên tiếng Anh, khen hoặc động viên người học bằng tiếng Việt, gợi ý cụ thể cách sửa từng từ sai.
- **Xử lý bất đồng bộ với Celery + Redis** — upload xong trả ngay `submission_id`, frontend poll kết quả sau; người dùng không bị block chờ AI xử lý.
- **Lưu trữ audio trên MinIO (S3-compatible)** — mỗi lần ghi âm được lưu lại, có thể nghe lại.

### Nền tảng học tập

- **Catalog nội dung phân cấp**: Level (A1→C1) → Category (Life, Tech, Work) → Unit → Phrase → Example.
- **Onboarding flow**: chọn trình độ → chọn chủ đề → vào học ngay.
- **Theo dõi tiến độ**: đánh dấu unit `in_progress` / `completed`, xem lại chủ đề đang học.
- **Bài tập đa dạng**: pronunciation exercise (đọc to), word-order exercise (sắp xếp từ).

### Kiến trúc & thiết kế hệ thống

- **API Gateway** xác thực JWT một lần duy nhất, inject `X-User-Id` header — các downstream service không cần biết `SECRET_KEY`.
- **gRPC nội bộ**: gateway gọi auth-service (`VerifyToken`), auth-service gọi user-service (`CreateProfile`) ngay sau đăng ký.
- **PostgreSQL 1 instance, 4 schema riêng biệt** — tách biệt data domain mà không cần 4 database server.
- **Celery Worker** xử lý pipeline AI nặng (Whisper + Wav2Vec2 + LLM) tách khỏi API thread.
- **Phiên bản monolithic** (`lang-practice-mono`) tương thích API 100%, chạy trên VPS 1 GB RAM — lý tưởng để demo và so sánh trade-off với microservice.

---

## Giao diện

### Trang chủ
Sau khi đăng nhập, người dùng thấy ngay trình độ hiện tại (badge góc phải), thanh trình độ A1→C1 để chuyển đổi nhanh, và các chủ đề đang học với số bài còn lại. Trình độ chưa có nội dung hiển thị mờ "Sắp có" thay vì ẩn đi — người học biết được lộ trình tổng thể.

![Trang chủ](docs/images/home.png)

### Chi tiết bài học
Mỗi unit hiển thị danh sách cụm từ tiếng Anh kèm nghĩa tiếng Việt và 2 câu ví dụ thực tế có thể nghe audio. Nút "Bắt đầu luyện tập" ở cuối trang dẫn vào chế độ luyện tập có AI chấm phát âm.

![Chi tiết bài học](docs/images/lession.png)

### Hồ sơ
Avatar tự sinh từ chữ cái đầu tên, hiển thị trình độ hiện tại và cho phép đổi trình độ hoặc chủ đề học bất cứ lúc nào — không cần làm lại onboarding từ đầu.

![Hồ sơ](docs/images/profile.png)

---

## Kiến trúc tổng thể

```
Browser (React + Vite)
    │
    ▼
lang-practice-gateway  :8000   ← điểm vào duy nhất, xác thực JWT qua gRPC
    │
    ├── /auth/*     ──► auth-service     :8001  gRPC :50051
    │                        └── gRPC CreateProfile ──► user-service
    ├── /users/*    ──► user-service     :8002  gRPC :50052
    ├── /catalog/*  ──► catalog-service  :8003
    ├── /progress/* ──► progress-service :8004
    └── /audio/*    ──► audio-service    :8005
                             │
                             ├── MinIO (object storage — lưu file audio)
                             ├── Redis  (Celery broker)
                             └── Celery Worker
                                      ├── Whisper    (speech-to-text, CPU int8)
                                      ├── Wav2Vec2   (pronunciation scoring)
                                      └── LLM        (DeepSeek / OpenAI — AI feedback)

PostgreSQL (1 instance, 4 schema: auth | profile | catalog | progress | audio)
```

### Pipeline AI xử lý audio

```
POST /audio/submissions  (upload file + target_text)
    │
    ▼
Lưu file lên MinIO ──► tạo AudioSubmission (status: pending) ──► Celery.delay()
    │
    ▼  (async, Celery worker)
VAD — phát hiện vùng có giọng nói
    │
    ▼
Whisper — speech-to-text + word timestamps
    │
    ▼
Wav2Vec2 — pronunciation score từng từ, detect mispronounced
    │
    ▼
LLM (DeepSeek / OpenAI) — sinh feedback tiếng Việt cá nhân hóa
    │
    ▼
Lưu AudioResult (transcript, score, mispronounced[], feedback_text, word_alignments[])

GET /audio/submissions/:id  ← frontend poll để lấy kết quả
```

---

## Repositories

| Repo | Vai trò |
|------|---------|
| `lang-practice-proto` | gRPC contract dùng chung giữa các service |
| `lang-practice-gateway` | API Gateway — xác thực JWT, routing, single entry point |
| `lang-practice-auth` | Đăng ký, đăng nhập, phát hành JWT |
| `lang-practice-user` | Hồ sơ người dùng, onboarding |
| `lang-practice-catalog` | Nội dung học: level, category, unit, phrase, example |
| `lang-practice-progress` | Tiến độ học: category đã chọn, trạng thái từng unit |
| `lang-practice-audio` | AI audio service: Whisper + Wav2Vec2 + LLM feedback |
| `lang-practice-infra` | Docker Compose, DB init, cấu hình hạ tầng |
| `lang-practice-web` | Frontend React 19 — ghi âm, hiển thị feedback AI |

---

## Frontend (lang-practice-web)

**Tech stack:** React 19 + Vite + TypeScript + TanStack Query + Zustand

### Chạy frontend

```bash
cd lang-practice-web
npm install        # lần đầu
npm run dev        # http://localhost:5173
```

> Frontend gọi API qua gateway tại `http://localhost:8000` — cần backend đang chạy.

### Build production

```bash
npm run build      # output vào dist/
npm run preview    # preview bản build tại http://localhost:4173
```

---

## Onboarding flow

```
Đăng ký → Đăng nhập
  │
  ▼
POST /users/me/level              ← chọn trình độ (A1→C1)
  │
  ▼
POST /progress/categories         ← chọn chủ đề học (Life, Tech, Work)
  │
  ▼
PATCH /users/me/onboarding-complete
  │
  ▼
GET /catalog/units?level_id=&category_id=   ← danh sách bài học
  │
  ▼
Luyện tập: đọc to → AI chấm phát âm → nhận feedback
```

---

## Cài đặt local

### Yêu cầu

- Docker Desktop

### Clone tất cả repo về cùng một thư mục

```bash
mkdir lang-practice && cd lang-practice

git clone https://github.com/you/lang-practice-proto
git clone https://github.com/you/lang-practice-gateway
git clone https://github.com/you/lang-practice-auth
git clone https://github.com/you/lang-practice-user
git clone https://github.com/you/lang-practice-catalog
git clone https://github.com/you/lang-practice-progress
git clone https://github.com/you/lang-practice-audio
git clone https://github.com/you/lang-practice-infra
git clone https://github.com/you/lang-practice-web
```

### Tạo file .env

```bash
cp lang-practice-infra/.env.example lang-practice-infra/.env
# Điền SECRET_KEY, DEEPSEEK_API_KEY (hoặc OPENAI_API_KEY)
```

### Khởi động

```bash
# Lần đầu: start toàn bộ stack → migrate → seed data
make init

# Hoặc từng bước
make start   # build + start từng service theo thứ tự, dừng nếu lỗi
make setup   # migrate tất cả service + seed catalog data
```

> `make start` chờ từng service phản hồi HTTP trước khi sang service tiếp theo.

---

## API

Tất cả request đi qua gateway tại `http://localhost:8000`.

### Auth (không cần JWT)

```
POST /auth/register    Tạo tài khoản
POST /auth/login       Đăng nhập, nhận access_token + refresh_token
POST /auth/refresh     Đổi refresh_token lấy cặp token mới
```

### User (cần JWT)

```
GET   /users/me                      Lấy profile
PATCH /users/me                      Cập nhật display_name, bio, avatar_url
PATCH /users/me/level                Chọn trình độ  { level_id }
PATCH /users/me/onboarding-complete  Hoàn thành onboarding
```

### Catalog (cần JWT)

```
GET /catalog/levels                               Danh sách trình độ A1→C1
GET /catalog/categories                           Danh sách chủ đề
GET /catalog/units?level_id=&category_id=         Danh sách bài học
GET /catalog/units/:id                            Chi tiết bài học + phrases + examples
```

### Progress (cần JWT)

```
GET  /progress/categories              Chủ đề đã chọn
POST /progress/categories              Chọn chủ đề  { category_ids: [...] }
GET  /progress/units/:id/progress      Tiến độ 1 unit
POST /progress/units/:id/progress      Cập nhật tiến độ  { status: in_progress | completed }
```

### Audio — AI Pronunciation Check (cần JWT)

```
POST /audio/submissions    Upload file audio + target_text → { submission_id, poll_url }
GET  /audio/submissions/:id  Poll kết quả AI: transcript, score, mispronounced[], feedback_text
```

**Ví dụ luyện phát âm:**

```bash
TOKEN="<access_token>"

# Upload bản ghi âm
curl -X POST http://localhost:8000/audio/submissions \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@recording.webm;type=audio/webm" \
  -F "exercise_type=pronunciation" \
  -F "target_id=<phrase_uuid>" \
  -F "target_text=Hello, how are you doing today?"

# Poll kết quả
curl http://localhost:8000/audio/submissions/<submission_id> \
  -H "Authorization: Bearer $TOKEN"

# Response mẫu khi xong:
# {
#   "status": "completed",
#   "transcript": "hello how are you doing today",
#   "pronunciation_score": 0.82,
#   "mispronounced": [{"word": "doing", "score": 0.45}],
#   "feedback_text": "Bạn đọc khá tốt! Chú ý từ 'doing' — âm /uː/ cần kéo dài hơn một chút.",
#   "word_alignments": [{"word": "hello", "start": 0.12, "end": 0.48}, ...]
# }
```

---

## Ports

| Service | HTTP | gRPC | Expose |
|---------|------|------|--------|
| gateway | 8000 | — | public |
| auth-service | 8001 | 50051 | internal |
| user-service | 8002 | 50052 | internal |
| catalog-service | 8003 | — | internal |
| progress-service | 8004 | — | internal |
| audio-service | 8005 | — | internal |
| PostgreSQL | 5432 | — | internal |
| MinIO | 9000 | — | internal |
| Redis | 6379 | — | internal |

Chỉ gateway expose ra ngoài. Các service còn lại chỉ giao tiếp trong Docker network.

---

## Make commands

| Lệnh | Mô tả |
|------|-------|
| `make init` | Lần đầu: start + migrate + seed |
| `make start` | Build và start từng service theo thứ tự |
| `make setup` | Migrate tất cả service + seed catalog |
| `make down` | Dừng stack, giữ lại data |
| `make down-clean` | Dừng stack, xóa cả database volume |
| `make ps` | Xem trạng thái các container |
| `make logs` | Xem logs tất cả service |
| `make logs-<service>` | Xem logs 1 service cụ thể |
| `make rebuild-<service>` | Rebuild và restart 1 service |

```bash
make logs-audio-service
make rebuild-gateway
```

---

## Thêm bài học mới

Không cần động vào code hay database. Chỉ cần tạo file `.txt` theo đúng format và chạy lại seed.

### Format file

```
1. Tên cụm từ (Nghĩa tiếng Việt)
① Câu ví dụ thứ nhất.
② Câu ví dụ thứ hai.

2. Cụm từ tiếp theo (Nghĩa tiếng Việt)
① Câu ví dụ thứ nhất.
② Câu ví dụ thứ hai.
```

Mỗi 2 cụm từ liền nhau sẽ tự động gom thành 1 unit. File có 10 cụm từ → 5 unit.

### Ví dụ thực tế (`data/life1.txt`)

```
1. Stick to a routine (Kiên trì giữ một thói quen)
① It is hard but rewarding to stick to a routine of exercising every morning.
② If you want to improve your English, you need to stick to a study routine.

2. Squeeze in a workout (Tranh thủ thời gian để tập thể dục)
① Even on busy days, I try to squeeze in a workout like a quick 20-minute run.
② I usually squeeze in a workout in the evening after finishing all my tasks.
```

### Các bước thêm bài

**1. Tạo file data** trong thư mục `lang-practice-catalog/data/` (hoặc `lang-practice-mono/data/`):

```bash
# Ví dụ: thêm bài Work cấp B2
touch data/work2.txt
# Viết nội dung theo format trên
```

**2. Đăng ký file** trong `scripts/seed.py`:

```python
FILE_MAP = {
    "life2.txt": ("life", "A2"),
    "life1.txt": ("life", "B1"),
    "tech.txt":  ("tech", "B1"),
    "tech2.txt": ("tech", "B2"),
    "work1.txt": ("work", "B1"),
    "work2.txt": ("work", "B2"),   # ← thêm dòng này
}
```

**3. Chạy seed** (idempotent — file đã seed sẽ được bỏ qua, không bị duplicate):

```bash
# Microservice
make setup

# Monolithic
docker compose exec app python scripts/seed.py
```

Bài học mới xuất hiện ngay trên giao diện sau khi seed xong — không cần restart service.

---

## Phiên bản monolithic (`lang-practice-mono`)

Phiên bản gọn nhẹ thay thế 10+ container bằng **1 FastAPI app + PostgreSQL**, API tương thích 100% — lý tưởng để chạy demo trên VPS $6/tháng (1 GB RAM ~440 MB sử dụng).

> Xem chi tiết: [`lang-practice-mono/README.md`](lang-practice-mono/README.md)

| | Microservice | Monolithic |
|---|---|---|
| Số container | 10+ | 2 (app + db) |
| RAM tối thiểu | ~4 GB | ~440 MB |
| AI audio service | Celery Worker riêng | Chưa tích hợp (coming soon) |
| gRPC | gateway → auth, auth → user | Không có — gọi function trực tiếp |
