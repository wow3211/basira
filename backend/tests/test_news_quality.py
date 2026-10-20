"""News quality: relevance filter, ticker-specific sentiment, dedupe, Arabic RSS."""
from datetime import datetime, timedelta

from app.services import alpha_vantage_client as av
from app.services import news_feed_client
from app.services.news_engine import headline_key, select_articles

NOW = datetime(2026, 10, 20, 12, 0)


def _art(headline, url, days, relevance=None):
    return {"headline": headline, "url": url, "publish_date": NOW - timedelta(days=days), "relevance_score": relevance}


def test_duplicates_by_url_and_headline_are_removed():
    articles = [
        _art("Apple beats estimates - Reuters", "u1", 1),
        _art("Apple beats estimates", "u2", 2),          # same story, other site
        _art("Apple beats estimates - Reuters", "u1", 3),  # same URL again
        _art("Apple opens new plant", "u3", 1),
    ]
    kept = select_articles(articles, now=NOW)
    assert {a["url"] for a in kept} == {"u1", "u3"}


def test_old_articles_dropped_and_relevant_first():
    kept = select_articles(
        [_art("old", "o", 200), _art("minor mention", "m", 1, 0.35), _art("main story", "s", 2, 0.9)], now=NOW
    )
    assert [a["url"] for a in kept] == ["s", "m"]


def test_headline_key_ignores_source_suffix_and_punctuation():
    assert headline_key("Aramco's profit rises! - Argaam") == headline_key("aramco s profit rises")


def test_alpha_vantage_feed_uses_ticker_score_and_filters_low_relevance(monkeypatch):
    feed = {
        "feed": [
            {"title": "About Apple", "url": "a", "time_published": "20261019T100000", "source": "X",
             "summary": "s", "overall_sentiment_score": "0.9",
             "ticker_sentiment": [{"ticker": "AAPL", "relevance_score": "0.8", "ticker_sentiment_score": "-0.4"}]},
            {"title": "Market roundup", "url": "b", "time_published": "20261019T090000", "source": "Y",
             "ticker_sentiment": [{"ticker": "AAPL", "relevance_score": "0.05", "ticker_sentiment_score": "0.3"}]},
            {"title": "No breakdown", "url": "c", "time_published": "20261019T080000", "source": "Z",
             "overall_sentiment_score": "0.7"},
        ]
    }
    monkeypatch.setattr(av, "_get", lambda params, key: feed)
    items = av.get_news_sentiment("AAPL", "k")
    assert [i["url"] for i in items] == ["a", "c"]
    assert items[0]["sentiment_score"] == -0.4  # ticker-specific, not the overall 0.9
    assert items[0]["relevance_score"] == 0.8 and items[0]["summary"] == "s"
    assert items[1]["sentiment_score"] is None  # no ticker breakdown -> unscored


RSS = """<?xml version="1.0"?><rss><channel>
<item><title>أرامكو تعلن نتائج الربع الثالث - أرقام</title><link>https://n/1</link>
<pubDate>Mon, 19 Oct 2026 08:00:00 GMT</pubDate><source url="https://argaam.com">أرقام</source></item>
<item><title>بدون تاريخ</title><link>https://n/2</link></item>
</channel></rss>"""


def test_parse_google_news_rss():
    items = news_feed_client.parse_rss(RSS)
    assert len(items) == 1
    assert items[0]["headline"] == "أرامكو تعلن نتائج الربع الثالث"
    assert items[0]["source"] == "أرقام" and items[0]["language"] == "ar"
    assert items[0]["publish_date"] == datetime(2026, 10, 19, 8, 0)
