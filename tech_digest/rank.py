from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TOPIC = re.compile(
    r"\b("
    r"ai|llm|gpt|chatgpt|claude|gemini|grok|openai|anthropic|nvidia|gpu|cuda|"
    r"deepseek|qwen|huggingface|transformer|inference|chips?|semiconductor|"
    r"tsmc|asml|blackwell|rubin|hbm|npu|asic|intel|amd|foundry|wafer|"
    r"geforce|rtx|robotics?"
    r")\b|"
    r"人工智能|大模型|芯片|英伟达|算力|半导体|光刻|机器人|开源模型",
    re.IGNORECASE,
)

FRESH = timedelta(hours=36)
LOOKBACK = timedelta(hours=72)


@dataclass
class Item:
    title: str
    url: str
    source: str
    published: datetime
    heat: float
    heat_label: str
    excerpt: str = ""
    body: str = ""
    analysis: dict | None = field(default=None)


def topic_match(text: str) -> bool:
    return TOPIC.search(text or "") is not None


def normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=False)
        if not key.lower().startswith("utm_")
    ]
    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path.rstrip("/"),
            urlencode(query),
            "",
        )
    )


def dedupe(items: list[Item]) -> list[Item]:
    by_url: dict[str, Item] = {}
    for item in items:
        key = normalize_url(item.url) or re.sub(r"\s+", " ", item.title).casefold()
        current = by_url.get(key)
        if current is None or (item.heat, item.published) > (current.heat, current.published):
            by_url[key] = item
    by_title: dict[str, Item] = {}
    for item in by_url.values():
        key = re.sub(r"\s+", " ", item.title).casefold()
        current = by_title.get(key)
        if current is None or item.heat > current.heat:
            by_title[key] = item
    return list(by_title.values())


def _age_ok(item: Item, now: datetime, limit: timedelta) -> bool:
    age = now - item.published
    return timedelta(hours=-3) <= age <= limit


def select(items: list[Item], now: datetime, limit: int = 3) -> list[Item]:
    """Prefer the last 36 hours. Use the 72-hour pool only to fill an empty slot."""
    pool = [item for item in dedupe(items) if _age_ok(item, now, LOOKBACK)]
    fresh = [item for item in pool if _age_ok(item, now, FRESH)]
    older = [item for item in pool if item not in fresh]
    fresh.sort(key=lambda item: (item.heat, item.published), reverse=True)
    older.sort(key=lambda item: (item.heat, item.published), reverse=True)
    chosen = fresh[:limit]
    if len(chosen) < limit:
        chosen.extend(older[: limit - len(chosen)])
    return chosen
