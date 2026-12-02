from __future__ import annotations

import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import requests

from tech_digest.rank import LOOKBACK, Item, topic_match

USER_AGENT = "stockana-tech-digest/1.0"
LAB_HEAT = 140
NVIDIA_HEAT = 120
USAGE_HEAT = 90
CN_HEAT = 70
PAPER_VOTE_WEIGHT = 6

RSS_FEEDS = (
    ("OpenAI", "https://openai.com/news/rss.xml", LAB_HEAT, False),
    ("DeepMind", "https://deepmind.google/blog/rss.xml", LAB_HEAT, False),
    ("NVIDIA", "https://blogs.nvidia.com/feed/", NVIDIA_HEAT, True),
    ("Simon Willison", "https://simonwillison.net/atom/everything/", USAGE_HEAT, True),
    ("量子位", "https://www.qbitai.com/feed", CN_HEAT, False),
)

_ANTHROPIC_RE = re.compile(
    r'"title":"((?:\\.|[^"\\])*)","slug":\{"current":"([^"]+)"\},'
    r'"articleType":"[^"]*","publishedOn":"(\d{4}-\d{2}-\d{2})"'
)
_BLOCK_RE = re.compile(r"(?is)<(script|style).*?>.*?</\1>")
_TAG_RE = re.compile(r"(?s)<[^>]+>")


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    return session


def strip_html(value: str) -> str:
    text = _TAG_RE.sub(" ", _BLOCK_RE.sub(" ", value or ""))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _struct_to_dt(value) -> datetime | None:
    if not value:
        return None
    return datetime(*value[:6], tzinfo=timezone.utc)


def _within_lookback(published: datetime, now: datetime) -> bool:
    age = now - published
    return timedelta(hours=-3) <= age <= LOOKBACK


def parse_hn_hits(hits: list[dict], now: datetime) -> list[Item]:
    items: list[Item] = []
    for hit in hits:
        title = (hit.get("title") or "").strip()
        if not title:
            continue
        text = f"{title} {hit.get('story_text') or ''}"
        if not topic_match(text):
            continue
        published = _struct_to_dt(None)
        created = hit.get("created_at")
        if created:
            published = datetime.fromisoformat(created.replace("Z", "+00:00"))
        if published is None or not _within_lookback(published, now):
            continue
        points = int(hit.get("points") or 0)
        url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
        items.append(
            Item(
                title=title,
                url=url,
                source="Hacker News",
                published=published,
                heat=float(points),
                heat_label=f"Hacker News {points} 分",
                excerpt=strip_html(hit.get("story_text") or "")[:500],
            )
        )
    return items


def parse_papers(rows: list[dict], now: datetime) -> list[Item]:
    items: list[Item] = []
    for row in rows:
        paper = row.get("paper") or {}
        title = (paper.get("title") or row.get("title") or "").strip()
        stamp = paper.get("submittedOnDailyAt") or paper.get("publishedAt")
        if not title or not stamp:
            continue
        published = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if not _within_lookback(published, now):
            continue
        votes = int(paper.get("upvotes") or 0)
        paper_id = paper.get("id") or ""
        url = f"https://huggingface.co/papers/{paper_id}" if paper_id else "https://huggingface.co/papers"
        summary = strip_html(paper.get("summary") or row.get("summary") or "")
        items.append(
            Item(
                title=title,
                url=url,
                source="Hugging Face",
                published=published,
                heat=float(votes * PAPER_VOTE_WEIGHT),
                heat_label=f"Hugging Face {votes} 票",
                excerpt=summary[:800],
            )
        )
    return items


def parse_feed(name: str, content: bytes, now: datetime, heat: float, require_topic: bool) -> list[Item]:
    parsed = feedparser.parse(content)
    items: list[Item] = []
    for entry in parsed.entries[:30]:
        title = strip_html(entry.get("title") or "")
        if not title:
            continue
        if require_topic and not topic_match(f"{title} {entry.get('summary') or ''}"):
            continue
        published = _struct_to_dt(entry.get("published_parsed") or entry.get("updated_parsed"))
        if published is None and entry.get("published"):
            published = parsedate_to_datetime(entry.published)
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
        if published is None or not _within_lookback(published, now):
            continue
        url = entry.get("link") or ""
        if not url:
            continue
        items.append(
            Item(
                title=title,
                url=url,
                source=name,
                published=published,
                heat=heat,
                heat_label="官方发布，按时间计入",
                excerpt=strip_html(entry.get("summary") or entry.get("description") or "")[:800],
            )
        )
    return items


def _unescape_title(title: str) -> str:
    try:
        return json.loads(f'"{title}"')
    except json.JSONDecodeError:
        return html.unescape(title)


def parse_anthropic(page: str, now: datetime) -> list[Item]:
    normalized = page.replace('\\"', '"')
    items: list[Item] = []
    seen: set[str] = set()
    for title, slug, day in _ANTHROPIC_RE.findall(normalized):
        if slug in seen:
            continue
        seen.add(slug)
        published = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if not _within_lookback(published, now):
            continue
        items.append(
            Item(
                title=_unescape_title(title),
                url=f"https://www.anthropic.com/news/{slug}",
                source="Anthropic",
                published=published,
                heat=float(LAB_HEAT),
                heat_label="官方发布，按时间计入",
            )
        )
    return items


def _get(session: requests.Session, url: str, **kwargs) -> requests.Response:
    response = session.get(url, timeout=kwargs.pop("timeout", 25), **kwargs)
    response.raise_for_status()
    return response


def fetch_hn(session: requests.Session, now: datetime) -> list[Item]:
    since = int((now - LOOKBACK).timestamp())
    hits: dict[str, dict] = {}
    front = _get(
        session,
        "https://hn.algolia.com/api/v1/search",
        params={"tags": "front_page", "hitsPerPage": 40},
    )
    for hit in front.json().get("hits", []):
        hits[str(hit.get("objectID"))] = hit
    queries = (
        "LLM OR GPT OR Claude OR Gemini OR OpenAI OR Anthropic",
        "NVIDIA OR GPU OR semiconductor OR TSMC OR chip",
        "DeepSeek OR Qwen OR Grok OR Hugging Face",
    )
    for query in queries:
        found = _get(
            session,
            "https://hn.algolia.com/api/v1/search",
            params={
                "query": query,
                "tags": "story",
                "hitsPerPage": 20,
                "numericFilters": f"created_at_i>{since},points>20",
            },
        )
        for hit in found.json().get("hits", []):
            hits[str(hit.get("objectID"))] = hit
    return parse_hn_hits(list(hits.values()), now)


def fetch_papers(session: requests.Session, now: datetime) -> list[Item]:
    response = _get(session, "https://huggingface.co/api/daily_papers", params={"limit": 20})
    return parse_papers(response.json(), now)


def fetch_feed(session: requests.Session, name: str, url: str, now: datetime, heat: float, require_topic: bool) -> list[Item]:
    response = _get(session, url)
    return parse_feed(name, response.content, now, heat, require_topic)


def fetch_anthropic(session: requests.Session, now: datetime) -> list[Item]:
    response = _get(session, "https://www.anthropic.com/news")
    return parse_anthropic(response.text, now)


def collect(now: datetime | None = None) -> tuple[list[Item], list[str]]:
    now = now or datetime.now(timezone.utc)
    session = make_session()
    jobs = [
        ("Hacker News", lambda: fetch_hn(session, now)),
        ("Hugging Face", lambda: fetch_papers(session, now)),
        ("Anthropic", lambda: fetch_anthropic(session, now)),
    ]
    jobs.extend(
        (
            name,
            lambda name=name, url=url, heat=heat, topic=topic: fetch_feed(
                session, name, url, now, heat, topic
            ),
        )
        for name, url, heat, topic in RSS_FEEDS
    )
    items: list[Item] = []
    notes: list[str] = []
    for name, job in jobs:
        try:
            found = job()
        except Exception as exc:
            message = str(exc).replace("\n", " ")[:160]
            print(f"[digest] {name} failed: {message}", file=sys.stderr)
            notes.append(f"{name}：这次没取到")
            continue
        items.extend(found)
        notes.append(f"{name}：窗口内 {len(found)} 条")
    return items, notes


def attach_body(session: requests.Session, item: Item) -> None:
    if item.body:
        return
    try:
        response = session.get(item.url, timeout=20, stream=True)
        response.raise_for_status()
        chunks: list[bytes] = []
        size = 0
        for chunk in response.iter_content(65536):
            if not chunk:
                continue
            chunks.append(chunk)
            size += len(chunk)
            if size >= 2_000_000:
                break
        raw = b"".join(chunks)
        page = raw.decode(response.encoding or "utf-8", errors="replace")
        import trafilatura

        text = trafilatura.extract(page, url=item.url, include_comments=False, include_tables=False) or ""
        item.body = re.sub(r"\s+", " ", text).strip()[:7000]
    except Exception as exc:
        print(f"[digest] body {item.source} failed: {type(exc).__name__}", file=sys.stderr)
        item.body = ""
