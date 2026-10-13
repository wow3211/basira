from datetime import date as date_type, datetime

from pydantic import BaseModel, ConfigDict


class PriceRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date_type
    open_price: float
    close_price: float
    high_price: float
    low_price: float
    volume: int


class FinancialStatementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    year: int
    quarter: int
    revenue: float
    net_income: float
    total_debt: float | None
    total_equity: float
    current_assets: float | None
    current_liabilities: float | None


class AssetSummaryOut(BaseModel):
    """Lightweight shape for search results - no prices/financials."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    ticker: str
    asset_name: str
    asset_type: str
    sector: str | None
    exchange: str | None
    currency: str = "USD"


class FinancialRatioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ratio_name: str
    value: float
    risk_label: str
    explanation: str


class NewsArticleOut(BaseModel):
    """UC03 (news-sentiment half) - a recent news article for this asset
    with Alpha Vantage's pre-computed sentiment score (-1..1, None if it
    couldn't be scored). Shown on the dashboard independently of whether the
    article ended up as thesis-card evidence, so the user can see the actual
    news the XAI considered rather than only the bucketed strengths/risks."""

    model_config = ConfigDict(from_attributes=True)

    headline: str
    source: str
    url: str
    publish_date: datetime
    sentiment_score: float | None


class InvestmentThesisOut(BaseModel):
    """UC03 output shape: the XAI Investment Thesis card, its overall risk
    assessment, and its evidence split into strengths/risks - each evidence
    string already includes the ratio's own get_explanation() text, so the
    frontend can render it directly without knowing about FinancialRatio."""

    model_config = ConfigDict(from_attributes=True)

    overall_assessment: str
    strengths: list[str]
    risks: list[str]


class AssetDetailOut(AssetSummaryOut):
    """Full shape for the asset detail page: profile + recent prices +
    latest financial statement + the computed ratios and XAI thesis card for
    that statement (None if there isn't a financial statement yet)."""

    prices: list[PriceRecordOut] = []
    financial_statements: list[FinancialStatementOut] = []
    financial_ratios: list[FinancialRatioOut] = []
    news_articles: list[NewsArticleOut] = []
    investment_thesis: InvestmentThesisOut | None = None
