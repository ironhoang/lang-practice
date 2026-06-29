# Thiết kế chương trình học ngoại ngữ

> Chưa implement — đây là spec thiết kế.

---

## Tổng quan

Người dùng sau khi đăng ký sẽ trải qua onboarding để chọn **level** và **category**. Hệ thống hiển thị danh sách **unit** phù hợp với lựa chọn đó. Mỗi unit chứa 2 cụm từ, mỗi cụm từ có 2 câu ví dụ.

---

## Cấu trúc dữ liệu học

```
Level (trình độ)
└── Category (chủ đề — user chọn nhiều)
    └── Unit (bài học)
        └── Phrase × 2 (cụm từ)
            └── Example × 2 (câu ví dụ)
```

---

## Database Schema

### Bảng `levels`

```
id            uuid  PK
code          varchar   A1 | A2 | B1 | B2 | C1
name          varchar   Beginner | Elementary | Intermediate | Upper-Intermediate | Advanced
description   text
display_order int       1 → 5
```

Seed:

| code | name              | display_order |
|------|-------------------|---------------|
| A1   | Beginner          | 1             |
| A2   | Elementary        | 2             |
| B1   | Intermediate      | 3             |
| B2   | Upper-Intermediate| 4             |
| C1   | Advanced          | 5             |

---

### Bảng `categories`

```
id          uuid  PK
slug        varchar   life | tech | work
name        varchar
description text
icon        varchar   tên icon (emoji hoặc icon key)
```

Seed:

| slug | name       | icon |
|------|------------|------|
| life | Cuộc sống  | 🏠   |
| tech | Công nghệ  | 💻   |
| work | Công việc  | 💼   |

---

### Bảng `units`

```
id            uuid  PK
category_id   uuid  FK → categories
level_id      uuid  FK → levels
title         varchar   tên bài học (lấy từ tên LỚP trong file txt)
display_order int       thứ tự trong category + level
```

---

### Bảng `phrases` (cụm từ)

```
id            uuid  PK
unit_id       uuid  FK → units
text          varchar   cụm từ tiếng Anh  "Stick to a routine"
translation   varchar   nghĩa tiếng Việt  "Kiên trì giữ một thói quen"
display_order int       1 hoặc 2 trong unit
```

---

### Bảng `examples` (câu ví dụ)

```
id            uuid  PK
phrase_id     uuid  FK → phrases
text          text      câu ví dụ tiếng Anh
display_order int       1 hoặc 2
```

---

### Mở rộng bảng `users` (trong user-service, schema: profile)

```
current_level_id      uuid  FK → levels   NULL nếu chưa onboarding
onboarding_completed  bool  default false
```

---

### Bảng `user_categories` (many-to-many)

```
user_id       uuid  FK → users
category_id   uuid  FK → categories
chosen_at     timestamptz
PK (user_id, category_id)
```

---

### Bảng `user_unit_progress`

```
user_id       uuid  FK → users
unit_id       uuid  FK → units
status        enum  not_started | in_progress | completed
started_at    timestamptz nullable
completed_at  timestamptz nullable
PK (user_id, unit_id)
```

---

## Quan hệ tổng thể

```
levels ──────────────────────────────────┐
  │                                      │
  │ (user chọn 1)                        │ (unit thuộc level nào)
  ▼                                      ▼
users ──── user_categories ──── categories ──── units ──── phrases ──── examples
  │              (nhiều)                            │
  └──── user_unit_progress ────────────────────────┘
```

---

## Onboarding flow (lần đầu đăng nhập)

```
Đăng ký / Đăng nhập
        │
        ▼
onboarding_completed = false?
        │ YES
        ▼
  Bước 1: Chọn level
  Hiển thị 5 level A1→C1 với mô tả ngắn
  → Lưu users.current_level_id
        │
        ▼
  Bước 2: Chọn category (chọn nhiều)
  Hiển thị Life / Tech / Work
  → Lưu user_categories
        │
        ▼
  users.onboarding_completed = true
        │
        ▼
  Dashboard: danh sách unit
  filter: category IN (chosen) AND level = current_level
```

---

## Seed data từ file txt

### Quy tắc mapping

Mỗi file txt chứa **20 cụm từ**, chia thành **4 LỚP** (mỗi LỚP 5 cụm từ).  
Mỗi LỚP → **2 unit** (dùng cụm từ 1–2 cho unit A, cụm từ 3–4 cho unit B).  
Cụm từ thứ 5 mỗi LỚP → bỏ qua trong seed (có thể bổ sung sau).

Tổng mỗi file: **8 unit × 2 cụm từ × 2 ví dụ = 32 ví dụ**.

---

### Category: Life

#### `life2.txt` → Level A2

| Unit | Title | Cụm từ 1 | Cụm từ 2 |
|------|-------|----------|----------|
| 1 | Daily Habits I | Stay in shape | Take a quick nap |
| 2 | Daily Habits II | Get enough sleep | Catch a cold |
| 3 | Social Life I | Stay in touch | Make a decision |
| 4 | Social Life II | Change your mind | Waste time / money |
| 5 | Work & Planning I | Run out of... | Make progress |
| 6 | Work & Planning II | Take your time | Keep an eye on... |
| 7 | Emotions I | Deal with... | Look forward to... |
| 8 | Emotions II | Make a mistake | Get used to... |

#### `life1.txt` → Level B1

| Unit | Title | Cụm từ 1 | Cụm từ 2 |
|------|-------|----------|----------|
| 1 | Daily Habits I | Stick to a routine | Squeeze in a workout |
| 2 | Daily Habits II | Clear my mind | Keep track of expenses |
| 3 | Communication I | Get straight to the point | Keep someone informed |
| 4 | Communication II | Be on the same page | Share the financial burden |
| 5 | Work & Time I | Meet a tight deadline | Make a career transition |
| 6 | Work & Time II | Balance work and life | Take something for granted |
| 7 | Decisions I | Weigh the pros and cons | Take a calculated risk |
| 8 | Decisions II | Learn it the hard way | Come up with a solution |

---

### Category: Tech

#### `tech.txt` → Level B1

| Unit | Title | Cụm từ 1 | Cụm từ 2 |
|------|-------|----------|----------|
| 1 | Backend & Deploy I | Build the backend using | Deploy the application with |
| 2 | Backend & Deploy II | Handle background tasks | Implement a state machine logic |
| 3 | Database I | Use X as the primary database | Use Redis for caching |
| 4 | Database II | Prepare seed data | Optimize database queries |
| 5 | API I | Expose an API endpoint | Implement user authentication |
| 6 | API II | Set up a cron job | Integrate a third-party API |
| 7 | Monitoring I | Monitor system performance | Track down an issue |
| 8 | Monitoring II | Scale out the system | Write unit tests |

#### `tech2.txt` → Level B2

| Unit | Title | Cụm từ 1 | Cụm từ 2 |
|------|-------|----------|----------|
| 1 | Git & Workflow I | Merge the code into... | Resolve a conflict |
| 2 | Git & Workflow II | Revert a commit | Set up the CI/CD pipeline |
| 3 | Data & Security I | Parse the data | Encrypt the password |
| 4 | Data & Security II | Check the application logs | Grant permission / access |
| 5 | Performance I | Hit the rate limit | Reduce API latency |
| 6 | Performance II | Cause a memory leak | Ensure zero downtime |
| 7 | Testing I | Reproduce a bug | Push to staging environment |
| 8 | Testing II | Go live / Deploy to production | Run automated tests |

---

### Category: Work

#### `work1.txt` → Level B1

| Unit | Title | Cụm từ 1 | Cụm từ 2 |
|------|-------|----------|----------|
| 1 | Status & Alignment I | Give an update on... | Schedule a meeting |
| 2 | Status & Alignment II | Move the deadline | Keep things on track |
| 3 | Collaboration I | Assign a task to... | Take responsibility for... |
| 4 | Collaboration II | Work as a team | Share the workload |
| 5 | Problem Solving I | Point out... | Address an issue |
| 6 | Problem Solving II | Propose a solution | Take actions |
| 7 | Evaluation I | Meet expectations | Evaluate performance |
| 8 | Evaluation II | Provide feedback | Make an adjustment |

---

## API endpoints cần thiết

### Onboarding

```
GET  /levels                        Danh sách level để chọn
GET  /categories                    Danh sách category để chọn

PATCH /users/me/level               Lưu level đã chọn
      body: { level_id }

POST  /users/me/categories          Lưu categories đã chọn
      body: { category_ids: [...] }

PATCH /users/me/onboarding-complete Đánh dấu hoàn thành onboarding
```

### Học tập

```
GET /units                          Danh sách unit (filter theo level + category của user)
GET /units/:id                      Chi tiết unit gồm phrases + examples
GET /units/:id/progress             Tiến độ của user với unit này

POST /units/:id/progress            Cập nhật tiến độ (in_progress / completed)
     body: { status }
```

---

## Quy tắc hiển thị unit

- Chỉ hiện unit thuộc **level = user.current_level_id**
- Chỉ hiện unit thuộc **category ∈ user_categories**
- Sắp xếp theo `display_order` trong từng category
- Unit đã `completed` hiển thị ở cuối danh sách

---

## Ghi chú thiết kế

- `levels` và `categories` là dữ liệu tĩnh, ít thay đổi → có thể cache
- `user_unit_progress` chỉ tạo record khi user bắt đầu học unit đó (không tạo sẵn cho toàn bộ)
- Cụm từ thứ 5 của mỗi LỚP trong file txt chưa được seed — để dành bổ sung khi thêm unit mới
- Nếu user muốn đổi level sau onboarding → cần API `PATCH /users/me/level`, progress cũ vẫn giữ nguyên
