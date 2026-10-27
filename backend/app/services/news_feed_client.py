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


def parse_rss(xml_text: str, limit: int = 20, default_source: str = "Google News") -> list[dict]:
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
                "source": (source or default_source)[:120],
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


# World / economy headlines - the events that move whole markets. Several
# free RSS feeds, so one provider blocking or redirecting a cloud server
# (Google News sometimes sends data-centre traffic to a consent page) doesn't
# leave the page empty. Fetched in parallel; each failure is logged and skipped.
import logging
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger("basira.news")

WORLD_FEEDS = [
    ("en", "CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html"),
    ("en", "CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("en", "BBC", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("en", "MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
    ("en", "Yahoo Finance", "https://finance.yahoo.com/news/rssindex"),
    ("en", "Google News", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en"),
    ("ar", "BBC عربي", "https://feeds.bbci.co.uk/arabic/rss.xml"),
    ("ar", "Google News", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ar&gl=SA&ceid=SA:ar"),
]

_HEADERS = {
    # A normal browser-like UA: several feeds refuse obviously automated clients.
    "User-Agent": "Mozilla/5.0 (compatible; BasiraNewsReader/1.0; +https://basira.app)",
    "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
}


def _fetch_feed(lang: str, name: str, url: str, limit: int) -> list[dict]:
    try:
        response = httpx.get(url, timeout=10.0, headers=_HEADERS, follow_redirects=True)
        response.raise_for_status()
        items = parse_rss(response.text, limit, default_source=name)
    except (httpx.HTTPError, NewsFeedError) as exc:
        logger.warning("World news feed failed (%s %s): %s", name, url, exc)
        return []
    for item in items:
        item["language"] = lang
    return items


def fetch_world_news(lang: str | None = None, limit: int = 25) -> list[dict]:
    """Headlines from every feed (optionally one language), newest first."""
    feeds = [f for f in WORLD_FEEDS if lang is None or f[0] == lang]
    with ThreadPoolExecutor(max_workers=len(feeds)) as pool:
        batches = pool.map(lambda f: _fetch_feed(f[0], f[1], f[2], limit), feeds)
    items = [item for batch in batches for item in batch]
    if not items:
        raise NewsFeedError("No world news feed could be reached.")
    items.sort(key=lambda a: a["publish_date"], reverse=True)
    return items
