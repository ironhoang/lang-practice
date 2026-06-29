# Backend API Spec — Microservice Architecture
## FastAPI + PostgreSQL (shared, schema-per-service) + Docker Compose

> Chưa implement — đây là spec thiết kế để học kiến trúc microservice.

---

## Tại sao Microservice?

| Monolith | Microservice |
|----------|--------------|
| Một codebase duy nhất | Mỗi service độc lập |
| Scale toàn bộ app | Scale từng service riêng |
| Deploy cùng nhau | Deploy độc lập |
| Dễ bắt đầu | Phức tạp hơn, nhưng linh hoạt hơn |

**Nguyên tắc cốt lõi:**
- Mỗi service chỉ làm **một việc** (Single Responsibility)
- Mỗi service có **schema riêng** trong DB — không query chéo schema
- Các service giao tiếp qua **HTTP/REST** hoặc **message queue**
- **API Gateway** là điểm vào duy nhất từ client

---

## Chiến lược DB: Schema-per-Service

Dùng **một PostgreSQL instance**, nhưng mỗi service kết nối vào **schema riêng**. Đây là điểm cân bằng giữa chi phí vận hành và sự tách biệt logic.

```
PostgreSQL instance (một cái duy nhất)
├── schema: auth      ← auth-service sở hữu
│   └── table: users
└── schema: profile   ← user-service sở hữu
    └── table: user_profiles
```

**Quy tắc bắt buộc khi code:**
- `auth-service` chỉ được dùng `search_path = auth`
- `user-service` chỉ được dùng `search_path = profile`
- Không service nào được `SELECT * FROM auth.users` trong code của service kia
- Giao tiếp giữa services phải qua **HTTP**, không qua SQL

> **Đánh đổi so với DB riêng biệt:** Vẫn dùng chung một server Postgres (rẻ hơn, ít container hơn), nhưng ranh giới tách biệt chỉ là convention trong code — không có database-level enforcement. Phù hợp cho giai đoạn học và MVP.

---

## Kiến trúc tổng quan

```
Client (Browser / Mobile)
        │
        ▼
┌───────────────┐
│  API Gateway  │  :80  ← Nginx reverse proxy
│  (Nginx)      │       ← Route request đến đúng service
└───────┬───────┘       ← Che giấu port nội bộ
        │
   ┌────┴────┐
   │         │
   ▼         ▼
┌──────┐  ┌──────────────┐
│ Auth │  │ User Profile │   ... (thêm services sau)
│ Svc  │  │     Svc      │
│ :8001│  │    :8002     │
└──┬───┘  └──────┬───────┘
   │              │
   └──────┬───────┘
          ▼
   ┌─────────────┐
   │  PostgreSQL │  ← Một instance duy nhất
   │  schema:auth│
   │  schema:    │
   │    profile  │
   └─────────────┘
```

---

## Services

### 1. `auth-service` — Xác thực
- Đăng ký tài khoản
- Đăng nhập, trả JWT
- Refresh token
- Verify token (được gọi nội bộ bởi các service khác)

### 2. `user-service` — Hồ sơ người dùng
- Lấy/cập nhật thông tin cá nhân
- Mọi request đều phải qua xác thực JWT

### 3. `api-gateway` — Nginx
- Route `/auth/*` → auth-service
- Route `/users/*` → user-service
- Single entry point, che giấu port nội bộ

---

## Cấu trúc thư mục

```
backend/
├── docker-compose.yml
├── .env
├── nginx/
│   └── nginx.conf
│
├── auth-service/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py          # connect với search_path=auth
│       ├── models/
│       │   └── user.py
│       ├── schemas/
│       │   └── auth.py
│       ├── routers/
│       │   └── auth.py          # /register, /login, /refresh, /verify
│       └── core/
│           └── security.py
│
└── user-service/
    ├── Dockerfile
    ├── requirements.txt
    └── app/
        ├── main.py
        ├── config.py
        ├── database.py          # connect với search_path=profile
        ├── models/
        │   └── user.py
        ├── schemas/
        │   └── user.py
        ├── routers/
        │   └── users.py
        └── core/
            └── deps.py          # Verify JWT qua auth-service
```

---

## Docker Compose

```yaml
# docker-compose.yml
services:

  # ── API Gateway ──────────────────────────────────────
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - auth-service
      - user-service

  # ── Auth Service ──────────────────────────────────────
  auth-service:
    build: ./auth-service
    environment:
      DATABASE_URL: postgresql+asyncpg://app_user:secret@db:5432/langpractice?options=-csearch_path%3Dauth
      SECRET_KEY: ${SECRET_KEY}
      ACCESS_TOKEN_EXPIRE_MINUTES: 60
      REFRESH_TOKEN_EXPIRE_DAYS: 7
    depends_on:
      - db
    # Không expose port ra ngoài host — chỉ nginx và các service nội bộ gọi được

  # ── User Service ──────────────────────────────────────
  user-service:
    build: ./user-service
    environment:
      DATABASE_URL: postgresql+asyncpg://app_user:secret@db:5432/langpractice?options=-csearch_path%3Dprofile
      AUTH_SERVICE_URL: http://auth-service:8001
    depends_on:
      - db
      - auth-service

  # ── Database (shared, schema-per-service) ─────────────
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: secret
      POSTGRES_DB: langpractice
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    ports:
      - "5432:5432"   # expose để debug local, bỏ ở production

volumes:
  postgres_data:
```

### Init SQL — tạo schema khi DB khởi động lần đầu

```sql
-- db/init.sql
CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS profile;
```

---

## Nginx Config (API Gateway)

```nginx
# nginx/nginx.conf
http {
  upstream auth_service {
    server auth-service:8001;
  }

  upstream user_service {
    server user-service:8002;
  }

  server {
    listen 80;

    location /auth/ {
      proxy_pass http://auth_service/;
    }

    location /users/ {
      proxy_pass http://user_service/;
    }
  }
}
```

---

## Auth Service

### Kết nối DB với schema cố định

```python
# auth-service/app/database.py
# search_path=auth đã được set trong DATABASE_URL qua options
# → mọi query của service này tự động chạy trong schema auth
# → không thể vô tình query schema profile nếu không gõ tường minh "profile.xxx"
engine = create_async_engine(settings.DATABASE_URL)
```

### Database Model

```python
# auth-service/app/models/user.py
class AuthUser(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "auth"}   # tường minh để Alembic migrate đúng schema

    id: Mapped[uuid.UUID]         # PK, UUID
    email: Mapped[str]            # unique, not null
    username: Mapped[str]         # unique, not null
    hashed_password: Mapped[str]
    is_active: Mapped[bool]       # default True
    created_at: Mapped[datetime]
```

> Dùng UUID làm PK — tránh xung đột ID nếu sau này tách DB thật sự.

### Schemas

```python
# auth-service/app/schemas/auth.py

class RegisterRequest:
    email: str      # valid email
    username: str   # min 3, max 50
    password: str   # min 8 chars

class LoginRequest:
    email: str
    password: str

class TokenResponse:
    access_token: str
    refresh_token: str
    token_type: str     # "bearer"

class VerifyTokenRequest:       # Internal
    token: str

class VerifyTokenResponse:
    user_id: str        # UUID
    username: str
    is_valid: bool
```

### Endpoints

| Method | Path        | Mô tả                                       |
|--------|-------------|---------------------------------------------|
| POST   | `/register` | Tạo tài khoản mới                           |
| POST   | `/login`    | Đăng nhập, trả access + refresh token       |
| POST   | `/refresh`  | Dùng refresh token lấy access token mới     |
| POST   | `/verify`   | **Internal** — service khác gọi để xác thực JWT |

> `/verify` không được expose ra ngoài qua Nginx. Chỉ gọi được trong Docker network nội bộ.

---

## User Service

### Database Model

```python
# user-service/app/models/user.py
class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = {"schema": "profile"}   # schema riêng, không đụng schema auth

    id: Mapped[uuid.UUID]     # Cùng UUID với auth.users — không có FK liên schema
    username: Mapped[str]
    display_name: Mapped[str]
    bio: Mapped[str | None]
    avatar_url: Mapped[str | None]
    updated_at: Mapped[datetime]
```

> Không dùng FK sang `auth.users` — đây là ranh giới service. Nếu muốn enforce tính nhất quán thì dùng event/saga pattern, không dùng DB constraint.

### Endpoints

| Method | Path   | Mô tả                                  | Auth |
|--------|--------|----------------------------------------|------|
| GET    | `/me`  | Lấy profile của user hiện tại          | JWT  |
| PATCH  | `/me`  | Cập nhật display_name, bio, avatar_url | JWT  |

### Cách xác thực JWT

```python
# user-service/app/core/deps.py

async def get_current_user(token: str) -> VerifyTokenResponse:
    # Delegate verify cho auth-service — không tự decode JWT
    # Lý do: user-service không giữ SECRET_KEY
    response = await http_client.post(
        "http://auth-service:8001/verify",
        json={"token": token}
    )
    if not response.json()["is_valid"]:
        raise HTTPException(401)
    return response.json()
```

---

## Luồng đăng ký

```
Client → POST /auth/register
  └→ Nginx → auth-service /register
       └→ INSERT vào auth.users
       └→ Gọi HTTP user-service /internal/users (tạo profile tương ứng)
            └→ INSERT vào profile.user_profiles
       └→ Trả UserResponse
```

## Luồng đăng nhập

```
Client → POST /auth/login
  └→ Nginx → auth-service /login
       └→ Query auth.users, verify password
       └→ Tạo access_token (60 phút) + refresh_token (7 ngày)
       └→ Trả TokenResponse
```

## Luồng truy cập resource cần auth

```
Client → GET /users/me  (Authorization: Bearer <token>)
  └→ Nginx → user-service /me
       └→ Gọi HTTP auth-service /verify
       └→ auth-service trả {user_id, username, is_valid: true}
       └→ Query profile.user_profiles
       └→ Trả UserProfile
```

---

## Inter-Service Communication

Dùng **synchronous HTTP** (đơn giản, dễ debug khi học).

Khi hệ thống lớn hơn, có thể chuyển sang **async messaging**:

```
Pattern nâng cao (chưa implement):
auth-service publish event "user.registered"
    └→ Message broker (RabbitMQ / Kafka)
         └→ user-service subscribe, tự tạo UserProfile
         → Ưu điểm: auth-service không cần biết user-service tồn tại
```

| Approach        | Ưu điểm                   | Nhược điểm                                     |
|-----------------|---------------------------|------------------------------------------------|
| Sync HTTP       | Đơn giản, dễ debug        | auth-service down → đăng ký bị ảnh hưởng      |
| Async messaging | Loose coupling, resilient | Phức tạp hơn, cần broker, eventual consistency |

---

## Biến môi trường

```env
# .env
SECRET_KEY=change-me-in-production-use-openssl-rand-hex-32

POSTGRES_USER=app_user
POSTGRES_PASSWORD=secret
POSTGRES_DB=langpractice

ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7

AUTH_SERVICE_URL=http://auth-service:8001
```

---

## Lệnh khởi động

```bash
# Khởi động toàn bộ stack
docker compose up --build

# Chạy migration cho từng service (schema riêng nên migrate riêng)
docker compose exec auth-service alembic upgrade head
docker compose exec user-service alembic upgrade head

# API docs
open http://localhost/auth/docs
open http://localhost/users/docs

# Xem logs
docker compose logs -f auth-service
docker compose logs -f user-service
```

---

## Dependencies

```
# auth-service/requirements.txt
fastapi
uvicorn[standard]
sqlalchemy[asyncio]
asyncpg
alembic
python-jose[cryptography]
passlib[bcrypt]
pydantic[email]
python-dotenv

# user-service/requirements.txt
fastapi
uvicorn[standard]
sqlalchemy[asyncio]
asyncpg
alembic
httpx               # gọi HTTP đến auth-service
pydantic[email]
python-dotenv
```

---

## Thứ tự implement khi bắt đầu

1. `db/init.sql` + Docker Compose + tạo 2 schema
2. `auth-service` — model + Alembic + `/register` + `/login`
3. `user-service` — model + Alembic + `/me` GET + JWT verify qua auth-service
4. Nginx gateway kết nối hai service
5. `/refresh` token
6. `/me` PATCH
7. Luồng register tạo UserProfile tự động
