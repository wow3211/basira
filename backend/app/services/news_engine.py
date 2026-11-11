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


# A stock's news list should be about that company. Two kinds of "general"
# articles slip through a provider's relevance score: market round-ups that
# list many tickers ("5 stocks to watch", "Wall Street closes higher") and
# pieces that only mention the company in passing. general_article() spots both.
STRONG_RELEVANCE = 0.75

_NAME_NOISE = _re.compile(
    r"\b(inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|usa|sa|nv|ag|"
    r"class [a-c]|common stock|ordinary shares?|adr)\b\.?", _re.IGNORECASE)
_ROUNDUP_EN = _re.compile(
    r"\b(stocks? to (buy|watch|sell|avoid)|top \d+|best \w+ stocks|\d+ (\w+ )?(stocks|shares|companies)|"
    r"market (wrap|recap|update|today|open|close|rally|sell-?off)|stock market today|wall street|dow jones|"
    r"s&p 500|nasdaq composite|pre-?market|after-?hours|movers|week ahead|what to watch|"
    r"earnings (calendar|this week|to watch)|stock futures|futures (rise|fall|slip|climb))\b", _re.IGNORECASE)
_ROUNDUP_AR = _re.compile(
    r"(تاسي|مؤشر السوق|المؤشر العام|السوق السعودي[ة]? (يغلق|ينهي|يرتفع|يتراجع|يفتتح|يصعد|يهبط)|"
    r"الأسهم السعودية|سوق الأسهم|الأسهم الأكثر|أبرز الأسهم|ملخص السوق|إغلاق السوق|تداولات اليوم)")
_ARABIC = _re.compile(r"[؀-ۿ]")


def company_terms(ticker: str | None, *names: str | None) -> list[str]:
    """Words that show a headline is about this company: its ticker and the
    core of each known name ("Rocket Lab USA Inc" -> "rocket lab")."""
    terms: list[str] = []
    code = (ticker or "").split(".")[0].strip()
    if len(code) >= 3:
        terms.append(code.lower())
    for name in names:
        if not name:
            continue
        core = _re.sub(r"\(.*?\)", " ", name)
        core = " ".join(_NAME_NOISE.sub(" ", core).replace(",", " ").replace(".com", " ").split())
        core = _re.sub(r"^(شركة|مجموعة)\s+", "", core).strip().lower()
        if len(core) >= 3:
            terms.append(core)
            words = core.split()
            if len(words) > 2:
                terms.append(" ".join(words[:2]))
    return list(dict.fromkeys(terms))


def terms_for_asset(asset) -> list[str]:
    """company_terms() for a stored asset, with the curated English and
    Arabic spellings of well-known companies."""
    from app.services import symbol_lookup

    return company_terms(asset.ticker, asset.asset_name, *symbol_lookup.aliases_for(asset.ticker))


def names_company(headline: str, terms: list[str]) -> bool:
    text = (headline or "").lower()
    for term in terms:
        if _ARABIC.search(term):  # Arabic attaches prefixes (و، ل، ب) to a name
            if term in text:
                return True
        elif _re.search(rf"(?<!\w){_re.escape(term)}(?!\w)", text):
            return True
    return False


def general_article(headline: str, terms: list[str] | None, relevance: float | None = None) -> bool:
    """True for a market round-up, or for an article that does not name the
    company and whose relevance is not clearly high."""
    if not terms:
        return False
    if names_company(headline, terms):
        return False
    if _ROUNDUP_EN.search(headline or "") or _ROUNDUP_AR.search(headline or ""):
        return True
    return relevance is not None and relevance < STRONG_RELEVANCE


def select_articles(articles: list[dict], limit: int = 10, now: _dt | None = None,
                    about: list[str] | None = None) -> list[dict]:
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
        if general_article(art["headline"], about, art.get("relevance_score")):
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


def dedupe_rows(rows: list, limit: int = 10, min_relevance: float = 0.50, about: list[str] | None = None) -> list:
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
        if general_article(row.headline, about, relevance):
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
