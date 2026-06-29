# Lession từ Unit

## Tổng quan

Mỗi **unit** chứa nhiều phrases, mỗi phrase có nhiều examples. Khi người dùng bắt đầu học một unit, hệ thống tạo ra một **lession** — một phiên luyện tập gồm chuỗi các bài tập được random từ nội dung của unit đó.

Audio cho từng phrase/example được lấy từ Cloudflare R2 CDN, được sync vào DB qua lệnh `make sync-audio` (parse từ các file HTML trong `html-with-audio/`).

---

## Yêu cầu tối thiểu để tạo lession

| Yếu tố | Tối thiểu |
|--------|-----------|
| Phrases lấy từ unit | 2 |
| Examples lấy từ unit | 4 |
| Số lần bài tập ordering (cộng dồn) | 5 |

> Nếu unit có ít hơn 2 phrases hoặc ít hơn 4 examples → không tạo được lession, hiển thị thông báo "Unit chưa đủ nội dung".

---

## Các loại bài tập

### 1. Phrase Word Order — Sắp xếp cụm từ

Cho người dùng một cụm từ đã được xáo trộn các từ. Người dùng bấm từng từ theo đúng thứ tự gốc.

**Ví dụ:**
- Cụm gốc: `"Stick to a routine"`
- Các từ xáo trộn: `["a", "to", "Stick", "routine"]`
- Người dùng bấm lần lượt: `Stick` → `to` → `a` → `routine`

**Tương tác:**
```
┌──────────────────────────────────────────┐
│  Khu vực đáp án (trên)                   │
│  ┌───────┐ ┌────┐ ┌───┐                  │
│  │ Stick │ │ to │ │ a │  …              │
│  └───────┘ └────┘ └───┘                  │
├──────────────────────────────────────────┤
│  Từ xáo trộn (dưới)                      │
│  ┌─────────┐                             │
│  │ routine │                             │
│  └─────────┘                             │
│                          🔈 [nghe mẫu]  │
└──────────────────────────────────────────┘
```

- Bấm từ ở **dưới** → di chuyển lên khu vực đáp án (giữ nguyên thứ tự bấm)
- Bấm từ ở **trên** → xoá khỏi đáp án, trả về pool bên dưới (theo thứ tự id gốc)
- Nút 🔈 → phát audio mẫu từ CDN (nếu có `audio_url`)
- Khi đặt đủ tất cả từ → tự động kiểm tra
  - Đúng: hiệu ứng thành công, sang bài tiếp
  - Sai: shake animation, giữ nguyên để sửa

---

### 2. Example Word Order — Sắp xếp câu ví dụ

Giống hệt Phrase Word Order, nhưng nội dung là một câu example (thường dài hơn).

**Gộp token:** Nếu câu > 8 từ, gộp thành các cụm 2 từ liền kề để số chip ≤ 6.

---

### 3. Pronunciation — Phát âm

Hiển thị cụm từ / câu example. Người dùng có thể nghe mẫu trước, rồi bấm ghi âm và đọc to.

**Luật pass:**
- Thời gian ghi âm ≥ 2 giây (tính từ lúc bắt đầu đến lúc dừng)
- Không đánh giá nội dung âm thanh — chỉ cần đủ thời gian

**Tương tác:**
```
┌──────────────────────────────────────────┐
│  "Stick to a routine"   🔈              │
│  (Kiên trì giữ một thói quen)            │
│                                          │
│       ┌───────────────────┐              │
│       │  🎙 Bắt đầu ghi  │  ← idle     │
│       └───────────────────┘              │
│                                          │
│       ⏹ Dừng  (2.4s)    ← recording    │
│                                          │
│       ✅ Tốt lắm!                        │
└──────────────────────────────────────────┘
```

- State: `idle` → `recording` → `done` / `too_short` (< 2s → thử lại ngay)
- Nút 🔈 phát audio mẫu bất kỳ lúc nào (kể cả đang ở state `recording`)

---

## Cấu trúc một Lession

### Bước 1: Khởi tạo pool

```
pool_phrases  = shuffle(unit.phrases)[0..N_PHRASES]   // N_PHRASES ≥ 2
pool_examples = shuffle(unit.examples)[0..N_EXAMPLES] // N_EXAMPLES ≥ 4
```

### Bước 2: Sinh exercise queue

Từ pool, tạo danh sách bài tập:

| STT | Loại | Nguồn |
|-----|------|-------|
| 1 | Phrase Word Order | phrase[0] |
| 2 | Pronunciation | phrase[0] |
| 3 | Phrase Word Order | phrase[1] |
| 4 | Example Word Order | example[0] |
| 5 | Pronunciation | example[0] |
| 6 | Example Word Order | example[1] |
| 7 | Pronunciation | phrase[1] |
| 8 | Example Word Order | example[2] |
| 9 | Example Word Order | example[3] |
| 10 | Pronunciation | example[2] |
| … | … | … |

Sau khi sinh xong → shuffle toàn bộ queue.

**Đảm bảo:** Word Order ≥ 5. Nếu thiếu → lặp lại phrase exercises với shuffle khác.

### Bước 3: Thực hiện

- Progress bar: `bài X / tổng Y`
- Mỗi bài tập là 1 màn hình full
- Không có nút "Bỏ qua" — phải hoàn thành mới qua
- Pronunciation < 2s → hiện "Hãy đọc ít nhất 2 giây", thử lại (không tính thất bại)

### Bước 4: Kết thúc

- Gọi `POST /progress/units/{unit_id}/progress` với `status = "completed"`
- Màn hình kết quả: tổng bài / đúng lần đầu / % chính xác
- Nút "Làm lại" và "Về bài học"

---

## Màn hình & Navigation

```
/units/:unitId          UnitDetailPage  (xem phrases + examples + nút 🔈 từng dòng)
        ↓ bấm "Bắt đầu luyện tập"
/lession/:unitId        LessionPage     (tạo queue ở client)
        ↓ hoàn thành
/lession/:unitId/done   LessionDonePage (stats + mark completed)
        ↓
/units                  UnitsPage
```

> Lession queue giữ trong local state. Thoát giữa chừng → bắt đầu lại từ đầu.

---

## Data model (client-side)

```typescript
type ExerciseType = 'word_order' | 'pronunciation'

interface Chip { id: number; text: string }

interface Exercise {
  uid: string
  type: ExerciseType
  sourceText: string    // cụm/câu gốc
  translation?: string
  audioUrl?: string | null  // URL CDN để phát mẫu
  chips: Chip[]         // đã shuffle (word_order only)
  answer: string[]      // thứ tự đúng (word_order only)
}
```

---

## API cần có

| Method | Endpoint | Mục đích |
|--------|----------|----------|
| GET | `/catalog/units/:id` | Lấy phrases + examples + `audio_url` |
| POST | `/progress/units/:unitId/progress` | Cập nhật trạng thái unit |

> Không cần API mới — logic tạo queue và check đáp án chạy hoàn toàn ở client.

---

## Audio — sync từ HTML

Các file HTML trong `html-with-audio/` chứa URL audio từ Cloudflare R2 CDN, gắn theo từng phrase và example qua attribute `data-src`.

### Cột `audio_url` trong DB

```
catalog.phrases.audio_url  VARCHAR(500) NULLABLE
catalog.examples.audio_url VARCHAR(500) NULLABLE
```

### Lệnh sync

```bash
make sync-audio
# Chạy: docker compose exec catalog-service python -m scripts.sync_audio
```

Script parse tất cả `*.html` trong `html-with-audio/`, match theo text (case-insensitive strip), update `audio_url` vào DB. Idempotent — chạy lại không gây trùng.

---

## Migration guide

### Trường hợp 1 — Migrate từ đầu (DB trống, chưa có gì)

Chạy đúng thứ tự:

```bash
make init              # start services + migrate + seed
make sync-audio        # sync audio URLs
```

`make init` đã bao gồm auto-generate migration, `alembic upgrade head`, và seed data. Sau đó `sync-audio` điền `audio_url` vào các rows vừa seed.

---

### Trường hợp 2 — DB đang có data, chỉ thêm `audio_url`

Khi pull code mới về (đã có `audio_url` column trong model nhưng chưa có trong DB):

**Bước 1 — Generate migration mới cho column `audio_url`:**

```bash
make migrate-gen-catalog-service MSG=add_audio_url
```

Kiểm tra file vừa tạo trong `lang-practice-catalog/alembic/versions/` — phải thấy:
```python
op.add_column('phrases',  sa.Column('audio_url', sa.String(500), nullable=True), schema='catalog')
op.add_column('examples', sa.Column('audio_url', sa.String(500), nullable=True), schema='catalog')
```

**Bước 2 — Apply migration (không mất data):**

```bash
cd lang-practice-infra && docker compose exec catalog-service alembic upgrade head
```

Vì column `NULLABLE`, migration chạy mà không ảnh hưởng data cũ. Các rows hiện tại sẽ có `audio_url = NULL`.

**Bước 3 — Rebuild catalog-service** (để mount volume `html-with-audio/` mới):

```bash
make rebuild-catalog-service
```

**Bước 4 — Sync audio:**

```bash
make sync-audio
```

---

### Lưu ý khi setup.sh chạy tự động

`make setup` (chạy trong `make init`) tự-generate migration nếu `versions/` rỗng. Vì vậy:

- **DB trống** → `setup.sh` generate 1 migration duy nhất gồm tất cả columns (bao gồm `audio_url`) → không cần generate thêm.
- **DB đang chạy, pull code mới** → phải chạy tay `migrate-gen-catalog-service` như Trường hợp 2 trên, vì `setup.sh` bỏ qua generate khi `versions/` đã có file.

---

## Edge cases

| Tình huống | Xử lý |
|-----------|-------|
| Phrase chỉ có 1 từ | Bỏ qua Word Order, chỉ làm Pronunciation |
| Example < 3 từ | Gộp thành 1 chip, bỏ qua Word Order |
| Unit < 2 phrases hoặc < 4 examples | Không tạo lession, hiện thông báo |
| User thoát giữa chừng | Bắt đầu lại từ đầu |
| Tất cả từ đặt vào nhưng sai thứ tự | Shake animation, giữ đáp án để sửa |
| `audio_url = null` | Ẩn nút 🔈, exercise vẫn hoạt động bình thường |
| Chưa chạy `sync-audio` | Audio button không hiện, không ảnh hưởng lession |
| CDN không phản hồi | Audio silently fail, user vẫn làm bài bình thường |
