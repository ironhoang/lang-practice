# Lang Practice — Monolithic

Phiên bản gọn nhẹ của hệ thống, thiết kế để demo trên VPS nhỏ (1–2 GB RAM).  
Thay thế 7+ container microservice bằng **1 FastAPI app + PostgreSQL** — API hoàn toàn tương thích với frontend hiện tại.

---

## Kiến trúc

```
Browser
    │
    ▼
FastAPI App (port 8000)
    ├── JWTAuthMiddleware  ← verify token trực tiếp, không cần gateway riêng
    │
    ├── /auth/*      → routers/auth.py
    ├── /users/*     → routers/users.py
    ├── /catalog/*   → routers/catalog.py
    └── /progress/*  → routers/progress.py

PostgreSQL (1 instance, 4 schema)
  schema: auth      ← AuthUser
  schema: profile   ← UserProfile
  schema: catalog   ← Level, Category, Unit, Phrase, Example
  schema: progress  ← UserCategory, UserUnitProgress
```

### So sánh với microservice

| | Microservice | Monolithic |
|---|---|---|
| Số container | 10+ | 2 (app + db) |
| RAM tối thiểu | ~4 GB | ~400 MB |
| gRPC | gateway → auth, auth → user | Không có — gọi function trực tiếp |
| JWT verify | gateway gọi gRPC auth-service | Middleware decode trực tiếp |
| Tạo profile sau register | gRPC CreateProfile (fire & forget) | Cùng transaction với register |
| Object storage | MinIO | — (audio chưa có trong bản này) |

---

## Cài đặt

### Yêu cầu

- Docker + Docker Compose v2

### Lần đầu

```bash
cp .env.example .env
# Mở .env, điền SECRET_KEY (bắt buộc):
#   openssl rand -hex 32
```

```bash
make init
```

Lệnh `make init` gồm 3 bước liên tiếp:
1. `docker compose up -d` — build image, khởi động `db` + `app`
2. `alembic upgrade head` — tạo bảng trong 4 schema
3. `python scripts/seed.py` — seed levels, categories, units, phrases, examples

Sau khi xong: API sẵn sàng tại `http://localhost:8000`

---

## Ngày thường

```bash
make start        # khởi động
make stop         # dừng, giữ data
make down-clean   # dừng + xóa volumes (reset toàn bộ data)
make logs         # xem logs
make ps           # trạng thái containers
make rebuild      # build lại app sau khi thay đổi code
```

---

## API

Tất cả request đến `http://localhost:8000`. API tương thích 100% với phiên bản microservice.

### Auth (không cần JWT)

```
POST /auth/register    Tạo tài khoản
POST /auth/login       Đăng nhập → access_token + refresh_token
POST /auth/refresh     Đổi refresh_token lấy cặp token mới
```

### Users (cần JWT)

```
GET   /users/me                     Lấy profile
PATCH /users/me                     Cập nhật display_name, bio, avatar_url
PATCH /users/me/level               Chọn trình độ  { level_id }
PATCH /users/me/onboarding-complete Hoàn thành onboarding
```

### Catalog (cần JWT)

```
GET /catalog/levels
GET /catalog/categories
GET /catalog/units?level_id=&category_id=
GET /catalog/units/:id
```

### Progress (cần JWT)

```
GET  /progress/categories
POST /progress/categories                  { category_ids: [...] }
GET  /progress/units/:id/progress
POST /progress/units/:id/progress          { status: in_progress | completed }
```

### Ví dụ nhanh

```bash
# Đăng ký
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","username":"myuser","password":"password123"}'

# Đăng nhập
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Lấy levels
curl http://localhost:8000/catalog/levels -H "Authorization: Bearer $TOKEN"
```

---

## Cấu trúc thư mục

```
lang-practice-mono/
├── app/
│   ├── main.py               ← FastAPI app, routers, CORS, middleware
│   ├── config.py             ← Settings từ .env
│   ├── database.py           ← SQLAlchemy async engine
│   ├── middleware/
│   │   └── auth.py           ← JWTAuthMiddleware (thay gateway + gRPC)
│   ├── models/               ← SQLAlchemy ORM models (4 schema)
│   ├── routers/              ← auth, users, catalog, progress
│   ├── schemas/              ← Pydantic request/response schemas
│   ├── core/
│   │   ├── security.py       ← JWT create/decode, password hash
│   │   └── deps.py           ← get_current_user dependency
│   └── services/
│       └── profile.py        ← create_profile() (thay gRPC CreateProfile)
├── alembic/                  ← Migration duy nhất cho 4 schema
├── scripts/
│   └── seed.py               ← Seed catalog data
├── data/                     ← txt files nguồn cho seed
├── db/
│   └── init.sql              ← Tạo 4 schema khi postgres khởi động
├── Dockerfile
├── docker-compose.yml
├── Makefile
└── .env.example
```

---

## Deploy VPS với HTTPS (không cần domain)

**Yêu cầu:** VPS Ubuntu 22.04, tối thiểu 1 GB RAM (DigitalOcean $6/tháng là đủ).  
**Không cần domain** — dùng `sslip.io` (DNS miễn phí map IP → hostname), Caddy tự xin cert Let's Encrypt.

### Luồng

```
Browser → Caddy (HTTPS :443)
              ├── /*           → static files (dist/ của frontend)
              └── /auth|users|catalog|progress|health → localhost:8000 (FastAPI)
```

---

### Bước 1 — Chuẩn bị VPS

```bash
# Cài Docker + Caddy
apt update && apt install -y docker.io docker-compose-plugin caddy

# Thêm swap 1 GB (bắt buộc — tránh OOM khi build image lần đầu)
fallocate -l 1G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

---

### Bước 2 — Deploy backend

```bash
git clone <repo-url> lang-practice-mono
cd lang-practice-mono

cp .env.example .env
```

Mở `.env`, điền 2 giá trị bắt buộc:

```env
SECRET_KEY=<chạy: openssl rand -hex 32>
POSTGRES_PASSWORD=<mật khẩu tuỳ chọn>
```

```bash
make init
```

Kiểm tra API đang chạy:

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

---

### Bước 3 — Build frontend (chạy ở máy local)

Thay `<VPS_IP>` bằng IP thật của droplet:

```bash
cd lang-practice-web
VITE_API_BASE_URL=https://<VPS_IP>.sslip.io npm run build
```

Copy `dist/` lên VPS:

```bash
rsync -avz dist/ root@<VPS_IP>:/var/www/lang-practice/
```

---

### Bước 4 — Cấu hình Caddy

```bash
# Trên VPS
mkdir -p /var/www/lang-practice
```

Tạo `/etc/caddy/Caddyfile`:

```
<VPS_IP>.sslip.io {
    # API routes — proxy về FastAPI
    handle /auth/* {
        reverse_proxy localhost:8000
    }
    handle /users/* {
        reverse_proxy localhost:8000
    }
    handle /catalog/* {
        reverse_proxy localhost:8000
    }
    handle /progress/* {
        reverse_proxy localhost:8000
    }
    handle /health {
        reverse_proxy localhost:8000
    }

    # Frontend — serve static files, fallback về index.html cho SPA routing
    root * /var/www/lang-practice
    try_files {path} /index.html
    file_server
}
```

```bash
systemctl restart caddy
```

---

### Bước 5 — Kiểm tra

Truy cập `https://<VPS_IP>.sslip.io` — cert hợp lệ, không cảnh báo trình duyệt.

```bash
# Kiểm tra cert và API từ máy local
curl https://<VPS_IP>.sslip.io/health
# {"status":"ok"}
```

---

### Cập nhật code sau này

**Backend:**
```bash
git pull
make rebuild   # build lại image + restart app, không mất data
```

**Frontend:**
```bash
# Máy local
npm run build
rsync -avz dist/ root@<VPS_IP>:/var/www/lang-practice/
# Không cần restart gì — Caddy serve file mới ngay lập tức
```

---

### Ước tính tài nguyên (DigitalOcean $6/tháng — 1 GB RAM)

| Thành phần | RAM |
|---|---|
| Ubuntu OS | ~200 MB |
| PostgreSQL | ~100 MB |
| FastAPI app | ~120 MB |
| Caddy | ~20 MB |
| **Tổng** | **~440 MB** |

Còn dư ~560 MB buffer. Static files không tốn RAM — Caddy stream trực tiếp từ disk.

---

## Ports

| Service | Port |
|---------|------|
| API | 8000 |
| PostgreSQL | 5432 (internal) |

---

## Migration

```bash
# Tạo migration mới sau khi thay đổi model
docker compose exec app alembic revision --autogenerate -m "add column X"
docker compose exec app alembic upgrade head
```
