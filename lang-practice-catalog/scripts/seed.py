"""
Seed catalog data: levels, categories, units, phrases, examples.
Chạy: docker compose exec catalog-service python scripts/seed.py
Idempotent — chạy nhiều lần không bị duplicate.
"""

import asyncio
import re
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.config import settings
from app.models.content import Category, Example, Level, Phrase, Unit

DATA_DIR = Path(__file__).parent.parent / "data"

# ── Seed definitions ──────────────────────────────────────────────────────────

LEVELS = [
    {"code": "A1", "name": "Beginner",           "display_order": 1},
    {"code": "A2", "name": "Elementary",          "display_order": 2},
    {"code": "B1", "name": "Intermediate",        "display_order": 3},
    {"code": "B2", "name": "Upper-Intermediate",  "display_order": 4},
    {"code": "C1", "name": "Advanced",            "display_order": 5},
]

CATEGORIES = [
    {"slug": "life", "name": "Cuộc sống", "icon": "🏠",
     "description": "Cụm từ về thói quen, giao tiếp và cuộc sống hàng ngày"},
    {"slug": "tech", "name": "Công nghệ", "icon": "💻",
     "description": "Cụm từ chuyên ngành lập trình và vận hành hệ thống"},
    {"slug": "work", "name": "Công việc", "icon": "💼",
     "description": "Cụm từ trong môi trường làm việc chuyên nghiệp"},
]

# file → (category_slug, level_code)
FILE_MAP = {
    "life2.txt": ("life", "A2"),
    "life1.txt": ("life", "B1"),
    "tech.txt":  ("tech", "B1"),
    "tech2.txt": ("tech", "B2"),
    "work1.txt": ("work", "B1"),
}


# ── Parser ────────────────────────────────────────────────────────────────────

def parse_txt(path: Path) -> list[dict]:
    """
    Parse txt file thành list phrase dicts.
    Hỗ trợ 2 format:
      Format 1 (có Vietnamese + ①②):
        N. Phrase text (Vietnamese)
        ① Example 1
        ② Example 2

      Format 2 (không có Vietnamese, dùng dòng trắng):
        N. Phrase text
        Example 1

        Example 2
    """
    text = path.read_text(encoding="utf-8")
    phrases = []
    current: dict | None = None

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        # Bỏ qua dòng tiêu đề LỚP / ghi chú
        if line.startswith("LỚP") or line.startswith("🧠") or line.startswith("Dưới đây"):
            if current and current.get("examples"):
                phrases.append(current)
                current = None
            continue

        # Dòng bắt đầu bằng số: "1. Phrase text (Vietnamese)"
        m = re.match(r"^(\d+)\.\s+(.+)$", line)
        if m:
            if current and current.get("examples"):
                phrases.append(current)
            raw = m.group(2).strip()
            # Tách text và translation nếu có dấu (...)
            t = re.match(r"^(.+?)\s*\((.+)\)\s*$", raw)
            current = {
                "text":        t.group(1).strip() if t else raw,
                "translation": t.group(2).strip() if t else "",
                "examples":    [],
            }
            continue

        # Câu ví dụ ①② hoặc dòng thường
        if current is not None:
            example_text = re.sub(r"^[①②]\s*", "", line).strip()
            if example_text:
                current["examples"].append(example_text)

    if current and current.get("examples"):
        phrases.append(current)

    return phrases


def group_into_units(phrases: list[dict], title_prefix: str) -> list[dict]:
    """Ghép từng cặp 2 phrase liên tiếp thành 1 unit."""
    units = []
    for i in range(0, len(phrases) - 1, 2):
        pair = phrases[i:i + 2]
        if len(pair) == 2:
            units.append({
                "title":   f"{title_prefix} {len(units) + 1}",
                "phrases": pair,
            })
    return units


# ── Seeder ────────────────────────────────────────────────────────────────────

async def seed(db: AsyncSession) -> None:
    print("▶ Seeding levels...")
    level_map: dict[str, uuid.UUID] = {}
    for data in LEVELS:
        existing = await db.execute(select(Level).where(Level.code == data["code"]))
        level = existing.scalar_one_or_none()
        if not level:
            level = Level(**data, description="")
            db.add(level)
            await db.flush()
            print(f"  + Level {data['code']}")
        level_map[data["code"]] = level.id

    print("▶ Seeding categories...")
    category_map: dict[str, uuid.UUID] = {}
    for data in CATEGORIES:
        existing = await db.execute(select(Category).where(Category.slug == data["slug"]))
        cat = existing.scalar_one_or_none()
        if not cat:
            cat = Category(**data)
            db.add(cat)
            await db.flush()
            print(f"  + Category {data['slug']}")
        category_map[data["slug"]] = cat.id

    print("▶ Seeding units, phrases, examples...")
    for filename, (cat_slug, level_code) in FILE_MAP.items():
        filepath = DATA_DIR / filename
        if not filepath.exists():
            print(f"  ! Không tìm thấy {filename}, bỏ qua")
            continue

        phrases = parse_txt(filepath)
        units = group_into_units(phrases, title_prefix=f"{cat_slug.capitalize()} {level_code}")
        cat_id = category_map[cat_slug]
        level_id = level_map[level_code]

        # Kiểm tra đã seed file này chưa
        existing = await db.execute(
            select(Unit).where(Unit.category_id == cat_id, Unit.level_id == level_id).limit(1)
        )
        if existing.scalar_one_or_none():
            print(f"  ~ {filename} đã được seed, bỏ qua")
            continue

        for order, unit_data in enumerate(units, start=1):
            unit = Unit(
                category_id=cat_id,
                level_id=level_id,
                title=unit_data["title"],
                display_order=order,
            )
            db.add(unit)
            await db.flush()

            for phrase_order, phrase_data in enumerate(unit_data["phrases"], start=1):
                phrase = Phrase(
                    unit_id=unit.id,
                    text=phrase_data["text"],
                    translation=phrase_data["translation"],
                    display_order=phrase_order,
                )
                db.add(phrase)
                await db.flush()

                for ex_order, ex_text in enumerate(phrase_data["examples"][:2], start=1):
                    db.add(Example(phrase_id=phrase.id, text=ex_text, display_order=ex_order))

        print(f"  + {filename} → {len(units)} units")

    await db.commit()
    print("✓ Seed hoàn tất")


async def main() -> None:
    engine = create_async_engine(settings.DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as db:
        await seed(db)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
