"""Unit tests for UC03's news-sentiment bucketing
(app/services/news_engine.py). Plain-number tests, same style as
test_ratio_engine.py - no DB/HTTP involved."""

from app.services.news_engine import classify_sentiment


def test_strongly_positive_score_is_a_strength():
    assert classify_sentiment(0.42) == "strength"


def test_strongly_negative_score_is_a_risk():
    assert classify_sentiment(-0.50) == "risk"


def test_boundary_scores_are_inclusive():
    assert classify_sentiment(0.15) == "strength"
    assert classify_sentiment(-0.15) == "risk"


def test_neutral_score_is_neither():
    assert classify_sentiment(0.0) is None
    assert classify_sentiment(0.02) is None
    assert classify_sentiment(-0.10) is None


def test_unscored_article_is_neither():
    assert classify_sentiment(None) is None
