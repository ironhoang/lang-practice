# Lang Practice

Hệ thống học ngôn ngữ gồm frontend React và backend microservice.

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

### Ports

| App | URL |
|-----|-----|
| Frontend | http://localhost:5001 |
| API Gateway | http://localhost:8000 |

### Build production

```bash
npm run build      # output vào dist/
npm run preview    # preview bản build tại http://localhost:4173
```

---

## Backend

Hệ thống backend theo kiến trúc microservice, gồm 7 repository độc lập.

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
| `lang-practice-infra` | Docker Compose, DB init, cấu hình hạ tầng |

---

## Kiến trúc

```
Client
  │
  ▼
lang-practice-gateway  :8000   ← điểm vào duy nhất
  │  - verify JWT qua gRPC     ← gọi auth-service.VerifyToken
  │  - inject X-User-Id header ← downstream services tin tưởng header này
  │  - route theo path prefix
  │
  ├── /auth/*     ──► auth-service     :8001  gRPC :50051
  │                        │
  │                        │ gRPC CreateProfile (sau khi đăng ký)
  │                        ▼
  ├── /users/*    ──► user-service     :8002  gRPC :50052
  ├── /catalog/*  ──► catalog-service  :8003
  └── /progress/* ──► progress-service :8004

PostgreSQL (1 instance, 4 schema riêng biệt)
  schema: auth      ← auth-service
  schema: profile   ← user-service
  schema: catalog   ← catalog-service
  schema: progress  ← progress-service
```

### Luồng xác thực

Gateway là nơi duy nhất xác thực JWT. Sau khi verify, gateway bỏ `Authorization` header và thay bằng:
- `X-User-Id` — UUID của user
- `X-Username` — username

Downstream services đọc 2 header này, không tự decode JWT và không biết `SECRET_KEY`.

### Luồng gRPC nội bộ

- **gateway → auth-service** (`VerifyToken`): xác thực JWT mỗi request protected
- **auth-service → user-service** (`CreateProfile`): tạo profile ngay sau khi đăng ký thành công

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
git clone https://github.com/you/lang-practice-infra
```

Cấu trúc thư mục sau khi clone (docker-compose dùng đường dẫn `../`):

```
lang-practice/
├── lang-practice-proto/
├── lang-practice-gateway/
├── lang-practice-auth/
├── lang-practice-user/
├── lang-practice-catalog/
├── lang-practice-progress/
└── lang-practice-infra/
```

### Tạo file .env

```bash
cp lang-practice-infra/.env.example lang-practice-infra/.env
# Đổi SECRET_KEY thành giá trị ngẫu nhiên
```

### Khởi động (dùng Make — chạy từ root)

```bash
# Lần đầu: start toàn bộ stack → migrate → seed data
make init

# Hoặc từng bước nếu muốn kiểm soát
make start   # build + start từng service theo thứ tự, dừng ngay nếu lỗi
make setup   # migrate tất cả service + seed catalog data
```

> `make start` chờ từng service phản hồi HTTP trước khi sang service tiếp theo — nếu service nào fail sẽ dừng và báo rõ.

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
GET   /users/me                    Lấy profile
PATCH /users/me                    Cập nhật display_name, bio, avatar_url
PATCH /users/me/level              Chọn trình độ  { level_id }
PATCH /users/me/onboarding-complete  Hoàn thành onboarding
```

### Catalog (cần JWT)

```
GET /catalog/levels                Danh sách trình độ A1→C1
GET /catalog/categories            Danh sách chủ đề
GET /catalog/units?level_id=&category_id=   Danh sách bài học
GET /catalog/units/:id             Chi tiết bài học + phrases + examples
```

### Progress (cần JWT)

```
GET  /progress/categories                   Chủ đề đã chọn
POST /progress/categories                   Chọn chủ đề  { category_ids: [...] }
GET  /progress/units/:id/progress           Tiến độ 1 unit
POST /progress/units/:id/progress           Cập nhật tiến độ  { status: in_progress | completed }
```

### Ví dụ sử dụng

```bash
# Đăng ký
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "username": "myuser", "password": "password123"}'

# Đăng nhập
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123"}'

# Các request sau đây cần header Authorization
TOKEN="<access_token>"

# Chọn trình độ
curl -X PATCH http://localhost:8000/users/me/level \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"level_id": "<uuid>"}'

# Lấy danh sách bài học
curl "http://localhost:8000/catalog/units?level_id=<uuid>&category_id=<uuid>" \
  -H "Authorization: Bearer $TOKEN"

# Bắt đầu học một unit
curl -X POST http://localhost:8000/progress/units/<unit_id>/progress \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"status": "in_progress"}'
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
| PostgreSQL | 5432 | — | internal |

Chỉ gateway expose ra ngoài. Các service còn lại chỉ giao tiếp trong Docker network.

---

## Cập nhật Proto Contract

```bash
# 1. Sửa file trong lang-practice-proto/
# 2. Copy vào các service dùng gRPC
cp lang-practice-proto/*.proto lang-practice-gateway/proto/
cp lang-practice-proto/*.proto lang-practice-auth/proto/
cp lang-practice-proto/*.proto lang-practice-user/proto/

# 3. Commit từng repo, rebuild service liên quan
make rebuild-gateway
make rebuild-auth-service
```

---

## Make commands

Tất cả lệnh chạy từ thư mục root `lang-practice/`.

| Lệnh | Mô tả |
|------|-------|
| `make init` | Lần đầu: start + migrate + seed |
| `make start` | Build và start từng service theo thứ tự |
| `make setup` | Migrate tất cả service + seed catalog |
| `make down` | Dừng stack, giữ lại data |
| `make down-clean` | Dừng stack, xóa cả database volume |
| `make ps` | Xem trạng thái các container |
| `make logs` | Xem logs tất cả service |
| `make logs-<service>` | Xem logs 1 servi1ce cụ thể |
| `make rebuild-<service>` | Rebuild và restart 1 service |

```bash
# Ví dụ
make logs-auth-service
make logs-gateway
make rebuild-catalog-service
```
