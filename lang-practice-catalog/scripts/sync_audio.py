"""
Parse HTML files in /app/data/html/ and sync audio_url into phrases/examples.

Matching: exact text (strip + lower) against catalog.phrases.text and catalog.examples.text.

Usage (inside container):
    python -m scripts.sync_audio
"""
import asyncio
import os
import re
from html.parser import HTMLParser
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models.content import Example, Phrase

HTML_DIR = Path("/app/data/html")


# ── HTML Parser ─────────────────────────────────────────────────

class AudioParser(HTMLParser):
    """Extracts (text, audio_url, kind) from entry-card HTML blocks."""

    def __init__(self):
        super().__init__()
        self.entries: list[dict] = []  # [{text, audio_url, kind}]
        self._current_text: str | None = None
        self._in_text_span = False
        self._pending_kind: str | None = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "span":
            cls = attrs.get("class", "")
            if "phrase-en" in cls or "sent-text" in cls:
                self._in_text_span = True
                self._current_text = ""
                self._pending_kind = "phrase" if "phrase-en" in cls else "sent"
        if tag == "button" and attrs.get("class", "").startswith("audio-btn"):
            src = attrs.get("data-src", "")
            kind = attrs.get("data-kind", "")
            if src and self._current_text is not None:
                self.entries.append({
                    "text": self._current_text.strip(),
                    "audio_url": src,
                    "kind": kind,
                })
                self._current_text = None
                self._in_text_span = False

    def handle_endtag(self, tag):
        if tag == "span" and self._in_text_span:
            self._in_text_span = False

    def handle_data(self, data):
        if self._in_text_span:
            self._current_text = (self._current_text or "") + data

    def handle_entityref(self, name):
        # e.g. &amp; → &
        from html import unescape
        if self._in_text_span:
            self._current_text = (self._current_text or "") + unescape(f"&{name};")

    def handle_charref(self, name):
        from html import unescape
        if self._in_text_span:
            self._current_text = (self._current_text or "") + unescape(f"&#{name};")


def parse_html(path: Path) -> dict[str, str]:
    """Returns {normalized_text → audio_url} for both phrases and examples."""
    parser = AudioParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return {e["text"].lower().strip(): e["audio_url"] for e in parser.entries if e["text"]}


# ── DB sync ──────────────────────────────────────────────────────

async def sync():
    if not HTML_DIR.exists():
        print(f"[sync_audio] HTML dir not found: {HTML_DIR}")
        return

    html_files = sorted(HTML_DIR.glob("*.html"))
    if not html_files:
        print(f"[sync_audio] No HTML files in {HTML_DIR}")
        return

    # Build combined text→url map from all HTML files
    audio_map: dict[str, str] = {}
    for f in html_files:
        entries = parse_html(f)
        print(f"  {f.name}: {len(entries)} entries")
        audio_map.update(entries)

    print(f"[sync_audio] Total unique audio entries: {len(audio_map)}")

    engine = create_async_engine(
        settings.DATABASE_URL,
        connect_args={"server_settings": {"search_path": settings.DB_SCHEMA}},
    )
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # --- Phrases ---
        result = await session.execute(select(Phrase))
        phrases = result.scalars().all()
        phrase_updated = 0
        for phrase in phrases:
            url = audio_map.get(phrase.text.lower().strip())
            if url and phrase.audio_url != url:
                phrase.audio_url = url
                phrase_updated += 1

        # --- Examples ---
        result = await session.execute(select(Example))
        examples = result.scalars().all()
        ex_updated = 0
        for ex in examples:
            url = audio_map.get(ex.text.lower().strip())
            if url and ex.audio_url != url:
                ex.audio_url = url
                ex_updated += 1

        await session.commit()

    await engine.dispose()
    print(f"[sync_audio] Done — phrases updated: {phrase_updated}, examples updated: {ex_updated}")


if __name__ == "__main__":
    asyncio.run(sync())
