"""UC03 - Generate Investment Thesis Card. Orchestrates ratio_engine's and
news_engine's pure calculations into the persisted FinancialRatio /
NewsArticle / Evidence / InvestmentThesisCard rows the class diagram calls
for, and assembles the SupportingData realization pattern (Evidence ->
FinancialRatio.get_explanation() / NewsArticle.get_explanation())
documented in class_diagram_design_notes.md.

A financial statement is still required to generate a card at all - the
alternative flow in the report ("if data is insufficient... skip") is
exactly what `generate_thesis` returning None represents. News evidence is
additive on top of that: it enriches an existing card's strengths/risks but
doesn't gate whether a card gets generated, and it deliberately does NOT
factor into `overall_assessment` below - that stays driven purely by the
financial ratios, so a stock isn't flagged "High" risk just because of one
noisy headline.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.evidence import Evidence
from app.models.financial_ratio import FinancialRatio
from app.models.financial_statement import FinancialStatement
from app.models.investment_thesis_card import InvestmentThesisCard
from app.models.news_article import NewsArticle
from app.services.news_engine import classify_sentiment, dedupe_rows, terms_for_asset
from app.services.ratio_engine import compute_ratios

_RISK_RANK = {"Low": 0, "Medium": 1, "High": 2}

# How many of the most recent news articles to consider as evidence per
# card - bounded so one very newsy stock doesn't flood the thesis card with
# dozens of bullet points.
_MAX_NEWS_EVIDENCE = 10
_MAX_NEWS_PER_CATEGORY = 2


def generate_thesis(db: Session, asset_id: str) -> InvestmentThesisCard | None:
    """(Re)computes the thesis card for `asset_id` from its latest financial
    statement. Safe to call repeatedly - any previous card for this asset is
    replaced rather than accumulating duplicates, since the ratios always
    reflect "latest statement", not history."""
    statement = (
        db.query(FinancialStatement)
        .filter(FinancialStatement.asset_id == asset_id)
        .order_by(FinancialStatement.year.desc(), FinancialStatement.quarter.desc())
        .first()
    )
    if statement is None:
        return None

    # Clear out any previous card + its ratios/evidence for this asset so we
    # don't accumulate stale rows every time the dashboard is opened.
    old_cards = db.query(InvestmentThesisCard).filter(InvestmentThesisCard.asset_id == asset_id).all()
    for card in old_cards:
        db.delete(card)
    old_ratios = db.query(FinancialRatio).filter(FinancialRatio.financial_statement_id == statement.id).all()
    for ratio in old_ratios:
        db.delete(ratio)
    db.flush()

    ratio_rows: list[FinancialRatio] = []
    for result in compute_ratios(statement):
        row = FinancialRatio(
            financial_statement_id=statement.id,
            ratio_name=result.ratio_name,
            value=result.value,
            risk_label=result.risk_label,
            explanation=result.explanation,
        )
        db.add(row)
        ratio_rows.append(row)
    db.flush()  # assigns ids so Evidence can reference them below

    # Overall assessment = the worst individual ratio's risk label - a single
    # "High" (e.g. dangerous leverage) should dominate the headline even if
    # the other two ratios look fine, rather than being averaged away.
    overall = max((r.risk_label for r in ratio_rows), key=lambda label: _RISK_RANK[label])

    card = InvestmentThesisCard(asset_id=asset_id, overall_assessment=overall)
    db.add(card)
    db.flush()

    for ratio in ratio_rows:
        if ratio.risk_label == "Low":
            category = "strength"
        elif ratio.risk_label == "High":
            category = "risk"
        else:
            # Medium ratios are shown in the ratio breakdown on the dashboard
            # but don't get their own bullet in the strengths/risks lists -
            # they're not distinctive enough in either direction to call out.
            continue
        db.add(
            Evidence(
                thesis_card_id=card.id,
                description=ratio.get_explanation(),
                category=category,
                supporting_data_type="ratio",
                financial_ratio_id=ratio.id,
            )
        )

    # News evidence: NewsArticle rows are ingestion data and are never
    # deleted here (unlike FinancialRatio above) - only the Evidence rows
    # pointing at them get recreated each time, same as the ratio rows.
    recent_articles = (
        db.query(NewsArticle)
        .filter(NewsArticle.asset_id == asset_id)
        .order_by(NewsArticle.publish_date.desc())
        .limit(_MAX_NEWS_EVIDENCE * 4)
        .all()
    )
    # Same story syndicated to several sites must count once, not three times.
    asset = db.get(Asset, asset_id)
    recent_articles = dedupe_rows(recent_articles, _MAX_NEWS_EVIDENCE, about=terms_for_asset(asset) if asset else None)
    # Only the two strongest positive and two strongest negative stories become
    # evidence (strength x relevance) - the full list stays in the news section.
    by_category: dict[str, list] = {"strength": [], "risk": []}
    for article in recent_articles:
        category = classify_sentiment(article.sentiment_score)
        if category is not None:
            by_category[category].append(article)
    for category, articles in by_category.items():
        articles.sort(key=lambda a: abs(a.sentiment_score) * (a.relevance_score or 0.5), reverse=True)
        for article in articles[:_MAX_NEWS_PER_CATEGORY]:
            db.add(
                Evidence(
                    thesis_card_id=card.id,
                    description=article.get_explanation(),
                    category=category,
                    supporting_data_type="news",
                    news_article_id=article.id,
                )
            )

    db.commit()
    db.refresh(card)
    return card
