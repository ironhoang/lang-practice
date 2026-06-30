# Hệ thống Monolithic — Mô tả & Kế hoạch Build

## Tại sao Monolithic cho Demo

Hệ thống microservice hiện tại gồm 7+ container (gateway, auth, user, catalog, progress, audio-service, audio-worker, redis, minio, postgres) — cần tối thiểu 4–6 GB RAM. Để demo trên VPS nhỏ (1–2 GB RAM, 1 vCPU), cần gộp toàn bộ vào **1 FastAPI app + 1 Celery worker + PostgreSQL** — bỏ MinIO (dùng local disk), giữ Redis chỉ cho Celery.

---

## So sánh kiến trúc

| | Microservice (hiện tại) | Monolithic (demo) |
|---|---|---|
| Số container | 10+ | 4 (app, worker, db, redis) |
| RAM tối thiểu | ~4 GB | ~1.5 GB (không tải audio model) / ~2 GB (có model) |
| gRPC | auth → user (CreateProfile), gateway → auth (VerifyToken) | Không cần, gọi function trực tiếp |
| Object storage | MinIO | Local disk / volume mount |
| Database | 1 Postgres, 5 schema riêng | 1 Postgres, 5 schema trong cùng engine |
| API gateway | Service riêng (httpx proxy) | Middleware trong app chính |
| JWT verify | Gateway gọi gRPC auth | Middleware đọc SECRET_KEY trực tiếp |

---

## Kiến trúc Monolithic

```
Browser
    │
    ▼
FastAPI App (port 8000)
    │
    ├── /auth/*      → routers/auth.py
    ├── /users/*     → routers/users.py
    ├── /catalog/*   → routers/catalog.py
    ├── /progress/*  → routers/progress.py
    └── /audio/*     → routers/audio.py
                            │
                       Celery task (async)
                            │
                    ┌───────────────────┐
                    │  Silero VAD       │
                    │  faster-whisper   │
                    │  wav2vec2         │
                    │  LLM feedback     │
                    └───────────────────┘
                            │
                       Local disk (./uploads/)
                       PostgreSQL (5 schema)
                       Redis (broker)
```

### Luồng xác thực (thay gRPC bằng middleware)

```
Request → JWTMiddleware (decode token, set request.state.user_id)
       → Router handler (đọc request.state.user_id trực tiếp)
```

Không còn gateway service riêng. Middleware trong app chính làm nhiệm vụ verify JWT và inject `user_id` vào request context — tương đương logic gateway cũ nhưng in-process.

---

## Cấu trúc thư mục Monolithic

```
lang-practice-mono/
├── app/
│   ├── main.py               ← FastAPI app, mount tất cả routers
│   ├── config.py             ← Settings từ .env
│   ├── database.py           ← SQLAlchemy async engine
│   ├── middleware/
│   │   └── auth.py           ← JWT verify middleware (thay gateway+gRPC)
│   ├── models/
│   │   ├── user.py           ← User + Profile (gộp auth + user service)
│   │   ├── content.py        ← Level, Category, Unit, Phrase, Example
│   │   ├── progress.py       ← UserCategory, UnitProgress
│   │   └── audio.py          ← AudioSubmission, AudioResult
│   ├── routers/
│   │   ├── auth.py
│   │   ├── users.py
│   │   ├── catalog.py
│   │   ├── progress.py
│   │   └── audio.py
│   ├── schemas/              ← Pydantic schemas (copy từ các service)
│   ├── services/
│   │   ├── security.py       ← JWT create/decode (copy từ auth-service)
│   │   ├── storage.py        ← Local disk thay MinIO
│   │   ├── asr.py            ← faster-whisper (copy từ audio service)
│   │   ├── vad.py
│   │   ├── alignment.py
│   │   ├── pronunciation.py
│   │   └── feedback.py
│   ├── tasks/
│   │   └── process_audio.py  ← Celery task (copy từ audio service)
│   └── celery_app.py
├── alembic/                  ← 1 Alembic thay 5 cái riêng
│   └── versions/
├── scripts/
│   └── seed.py               ← Seed catalog data
├── data/                     ← txt files cho seed
├── uploads/                  ← File âm thanh (thay MinIO)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── alembic.ini
└── .env.example
```

---

## Thay đổi kỹ thuật chính

### 1. Bỏ gRPC, bỏ gateway service

Trong microservice:
- Gateway gọi `auth-service.VerifyToken` qua gRPC mỗi request
- `auth-service` gọi `user-service.CreateProfile` qua gRPC sau register

Trong monolithic:
- `JWTMiddleware` decode token trực tiếp bằng `python-jose`, set `request.state.user_id`
- Sau `register`, gọi `create_profile()` trực tiếp (function call trong cùng process)

### 2. Bỏ MinIO, dùng local disk

```python
# services/storage.py
UPLOAD_DIR = Path(settings.UPLOAD_DIR)  # ./uploads/

async def save_file(file: UploadFile) -> str:
    dest = UPLOAD_DIR / f"{uuid4()}.webm"
    async with aiofiles.open(dest, "wb") as f:
        await f.write(await file.read())
    return str(dest)
```

API `/audio/submissions/{id}/file` serve trực tiếp file từ disk qua `FileResponse`.

### 3. Gộp Alembic

Thay 5 alembic riêng bằng 1 alembic duy nhất. Schema prefix vẫn giữ nguyên (`auth.users`, `profile.profiles`, v.v.) để dữ liệu được tổ chức rõ ràng và dễ migrate lên microservice sau này nếu cần.

### 4. Docker Compose tối giản

```yaml
services:
  db:       # postgres:16-alpine
  redis:    # redis:7-alpine  (chỉ cần nếu có audio pipeline)
  app:      # FastAPI monolith
  worker:   # Celery worker   (chỉ cần nếu có audio pipeline)
```

**Tùy chọn không có audio pipeline** (demo nhẹ nhất, không cần Redis, không cần worker):
- Bỏ `redis` và `worker` khỏi compose
- `/audio/*` routes trả về `501 Not Implemented`
- Chỉ còn 2 container: `db` + `app` — RAM ~400 MB

---

## Các bước build Monolithic

### Bước 0 — Tạo repo mới

```bash
mkdir lang-practice-mono && cd lang-practice-mono
git init
```

### Bước 1 — Khung FastAPI + config

1. Tạo `app/main.py` với FastAPI instance, CORS, và include tất cả routers
2. Tạo `app/config.py` — đọc từ `.env` (SECRET_KEY, DATABASE_URL, REDIS_URL, UPLOAD_DIR, LLM_PROVIDER, OPENAI_API_KEY)
3. Tạo `app/database.py` — SQLAlchemy async engine (copy từ bất kỳ service nào, bỏ schema-specific config)

### Bước 2 — Models (SQLAlchemy)

Copy và hợp nhất models từ 5 service. Quan trọng:
- Giữ nguyên `__table_args__ = {"schema": "<tên_schema>"}` trong mỗi model
- `user.py`: gộp `auth.User` + `profile.Profile` vào 1 file, giữ 2 class riêng biệt với schema khác nhau

### Bước 3 — JWT Middleware

```python
# app/middleware/auth.py
class JWTAuthMiddleware(BaseHTTPMiddleware):
    SKIP_PATHS = {"/auth/login", "/auth/register", "/auth/refresh", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            request.state.user_id = payload["sub"]
        except JWTError:
            return JSONResponse({"detail": "Invalid token"}, status_code=401)
        return await call_next(request)
```

### Bước 4 — Routers

Copy routers từ từng service vào `app/routers/`. Thay đổi duy nhất:
- Bỏ header `X-User-Id` → đọc `request.state.user_id`
- Bỏ gRPC calls → gọi function/service trực tiếp
- `auth.py`: sau register, gọi `await create_profile(user_id, db)` trực tiếp

### Bước 5 — Alembic

```bash
pip install alembic
alembic init alembic
```

Cấu hình `alembic/env.py` để import tất cả models và chạy migration 1 lần cho toàn bộ schema.

```bash
alembic revision --autogenerate -m "init"
alembic upgrade head
```

### Bước 6 — Seed data

Copy `scripts/seed.py` từ `lang-practice-catalog/scripts/seed.py`, bỏ HTTP call, dùng SQLAlchemy session trực tiếp.

```bash
python scripts/seed.py
```

### Bước 7 — Audio pipeline (tùy chọn)

Chỉ thêm nếu VPS đủ RAM (~2 GB):

1. Copy `app/services/` từ `lang-practice-audio/app/services/` (asr, vad, alignment, pronunciation, feedback)
2. Thay `storage.py`: đổi MinIO calls thành local disk
3. Copy `app/tasks/process_audio.py`, cập nhật import paths
4. Thêm `redis` và `worker` vào `docker-compose.yml`

### Bước 8 — Dockerfile

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Bước 9 — Docker Compose

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: langpractice
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_user"]
      interval: 5s
      retries: 5

  app:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+asyncpg://app_user:${POSTGRES_PASSWORD}@db:5432/langpractice
      SECRET_KEY: ${SECRET_KEY}
      UPLOAD_DIR: /app/uploads
    volumes:
      - uploads:/app/uploads
    depends_on:
      db:
        condition: service_healthy

  # Thêm 2 service sau nếu cần audio:
  # redis:
  #   image: redis:7-alpine
  # worker:
  #   build: .
  #   command: celery -A app.celery_app worker --loglevel=info

volumes:
  postgres_data:
  uploads:
```

### Bước 10 — Deploy lên VPS

```bash
# Trên VPS (Ubuntu 22.04)
apt install docker.io docker-compose-v2 -y

git clone <repo> lang-practice-mono
cd lang-practice-mono
cp .env.example .env
# Điền SECRET_KEY và POSTGRES_PASSWORD

docker compose up -d --build
docker compose exec app alembic upgrade head
docker compose exec app python scripts/seed.py
```

Frontend build thành static files, serve qua nginx hoặc `caddy` cùng VPS:

```bash
# Build frontend
cd lang-practice-web
VITE_API_BASE_URL=https://yourdomain.com npm run build
# Copy dist/ lên VPS → serve bằng nginx/caddy
```

---

## Ước tính tài nguyên

| Cấu hình | RAM | Dùng cho |
|---|---|---|
| app + db (không audio) | ~400 MB | Demo cơ bản: auth, catalog, progress |
| app + db + redis + worker (có audio, không tải model) | ~700 MB | Audio pipeline, không xử lý |
| app + db + redis + worker (model whisper base) | ~1.2 GB | Demo đầy đủ với phát âm |
| app + db + redis + worker (model whisper + wav2vec2) | ~2 GB | Demo hoàn chỉnh với pronunciation score |

VPS 2 GB RAM là đủ cho demo đầy đủ nếu dùng `whisper base` + `wav2vec2`.

---

## Thứ tự ưu tiên khi build

1. **Auth + User + Catalog + Progress** — core app, không cần audio, ~400 MB
2. **Audio service** (upload + Celery) — thêm sau khi core ổn định
3. **Frontend build + nginx** — serve static files cùng VPS
4. **HTTPS** — dùng Caddy hoặc Certbot tự động cấp cert
