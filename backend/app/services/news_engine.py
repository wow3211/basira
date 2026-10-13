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
