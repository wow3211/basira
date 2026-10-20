"""Arabic news for Saudi (Tadawul) companies.

Sahmk has no news endpoint and Alpha Vantage only covers US tickers, so for
Saudi stocks we read Google News' public RSS search feed in Arabic, limited to
the last 30 days. These headlines arrive without a sentiment score; when an
Anthropic key is configured, ai_analyst.score_headlines() scores them (and
judges whether each one is really about the company). Without a key they are
still shown, marked as unscored.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

RSS_URL = "https://news.google.com/rss/search"


class NewsFeedError(Exception):
    pass


def build_query(name_ar: str | None, name_en: str | None, code: str) -> str:
    names = [n for n in (name_ar, name_en) if n]
    if not names:
        names = [code]
    quoted = " OR ".join(f'"{n}"' for n in names)
    return f"({quoted}) when:30d"


def fetch_saudi_news(name_ar: str | None, name_en: str | None, code: str, limit: int = 20) -> list[dict]:
    params = {"q": build_query(name_ar, name_en, code), "hl": "ar", "gl": "SA", "ceid": "SA:ar"}
    try:
        response = httpx.get(RSS_URL, params=params, timeout=15.0, headers={"User-Agent": "Basira/1.0"})
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise NewsFeedError(f"Couldn't fetch news: {exc}") from exc
    return parse_rss(response.text, limit)


def parse_rss(xml_text: str, limit: int = 20) -> list[dict]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise NewsFeedError("News feed returned invalid XML") from exc
    articles = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        source = (item.findtext("source") or "").strip()
        published = _parse_date(item.findtext("pubDate"))
        if not title or not link or published is None:
            continue
        # Google appends " - Source" to every title; keep the clean headline.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(f" - {source}")].strip()
        articles.append(
            {
                "headline": title[:500],
                "source": (source or "Google News")[:120],
                "url": link[:1000],
                "publish_date": published,
                "sentiment_score": None,
                "relevance_score": None,
                "summary": None,
                "language": "ar",
            }
        )
        if len(articles) >= limit:
            break
    return articles


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return parsed
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


# World / economy headlines (Google News "Business" section) - the events
# that move whole markets. English and Arabic editions, free, no key.
WORLD_FEEDS = {
    "en": "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en",
    "ar": "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ar&gl=SA&ceid=SA:ar",
}


def fetch_world_news(lang: str, limit: int = 25) -> list[dict]:
    try:
        response = httpx.get(WORLD_FEEDS[lang], timeout=15.0, headers={"User-Agent": "Basira/1.0"})
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise NewsFeedError(f"Couldn't fetch world news: {exc}") from exc
    items = parse_rss(response.text, limit)
    for item in items:
        item["language"] = lang
    return items
