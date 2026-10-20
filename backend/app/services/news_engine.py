"""News sentiment classification (UC03's second half - "generates ...
risks [from] news sentiment"). Alpha Vantage's NEWS_SENTIMENT endpoint
already scores each article from -1 (very negative) to +1 (very positive)
- see alpha_vantage_client.get_news_sentiment() - so there's no separate NLP
model to train or run here; this module only turns that pre-computed score
into the same strength/risk categorisation the ratio engine uses for
evidence, following ratio_engine.py's pure-function-no-DB pattern so it's
just as easy to unit-test.

Thresholds mirror Alpha Vantage's own published bucket boundaries
(https://www.alphavantage.co/documentation/#news-sentiment: <=-0.35 Bearish,
-0.35..-0.15 Somewhat-Bearish, -0.15..0.15 Neutral, 0.15..0.35
Somewhat-Bullish, >=0.35 Bullish) so what we call a "risk" or "strength"
lines up with what Alpha Vantage itself would label bearish/bullish.
"""

from __future__ import annotations

BULLISH_THRESHOLD = 0.15
BEARISH_THRESHOLD = -0.15


def classify_sentiment(score: float | None) -> str | None:
    """Returns "strength", "risk", or None.

    None covers both an unscored article (Alpha Vantage didn't return a
    ticker-specific or overall score) and a neutral one - same reasoning as
    ratio_engine skipping "Medium" ratios: not distinctive enough in either
    direction to call out as its own bullet on the thesis card.
    """
    if score is None:
        return None
    if score >= BULLISH_THRESHOLD:
        return "strength"
    if score <= BEARISH_THRESHOLD:
        return "risk"
    return None


# ---------------------------------------------------------------------------
# News quality: one story often appears many times (syndicated to several
# sites, or re-fetched on every refresh) and a lot of "news" is generic market
# chatter. select_articles() keeps the distinct, relevant, recent ones.
# ---------------------------------------------------------------------------
import re as _re
from datetime import datetime as _dt, timedelta as _td

MAX_AGE_DAYS = 90

_PUNCT = _re.compile(r"[^\w\s]", _re.UNICODE)


def headline_key(headline: str) -> str:
    """Normalised headline used to spot the same story from different sites:
    lower-case, no punctuation, no trailing " - Source" suffix, first 12 words."""
    text = headline or ""
    if " - " in text:
        text = text.rsplit(" - ", 1)[0]
    text = _PUNCT.sub(" ", text.lower())
    return " ".join(text.split()[:12])


def select_articles(articles: list[dict], limit: int = 10, now: _dt | None = None) -> list[dict]:
    """Dedupe by URL and by headline, drop anything older than MAX_AGE_DAYS,
    then rank: most relevant first, newest breaking ties. Each article is a
    dict with headline/url/publish_date and optional relevance_score."""
    now = now or _dt.utcnow()
    cutoff = now - _td(days=MAX_AGE_DAYS)
    seen_urls: set[str] = set()
    seen_heads: set[str] = set()
    kept = []
    # Newest first so that, among duplicates, the most recent copy wins.
    for art in sorted(articles, key=lambda a: a["publish_date"], reverse=True):
        if art["publish_date"] < cutoff:
            continue
        key = headline_key(art["headline"])
        if art["url"] in seen_urls or (key and key in seen_heads):
            continue
        seen_urls.add(art["url"])
        if key:
            seen_heads.add(key)
        kept.append(art)
    kept.sort(
        key=lambda a: ((a.get("relevance_score") or 0.5), a["publish_date"]),
        reverse=True,
    )
    return kept[:limit]


def dedupe_rows(rows: list, limit: int = 10, min_relevance: float = 0.30) -> list:
    """Same idea as select_articles() but for stored NewsArticle rows (newest
    first): hides duplicates and low-relevance rows already in the database,
    including any saved before these quality rules existed."""
    seen_urls: set[str] = set()
    seen_heads: set[str] = set()
    kept = []
    for row in rows:
        relevance = getattr(row, "relevance_score", None)
        if relevance is not None and relevance < min_relevance:
            continue
        key = headline_key(row.headline)
        if row.url in seen_urls or (key and key in seen_heads):
            continue
        seen_urls.add(row.url)
        if key:
            seen_heads.add(key)
        kept.append(row)
        if len(kept) >= limit:
            break
    return kept
