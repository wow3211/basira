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
    relevance_score: float | None = None
    language: str | None = None
    sentiment_method: str | None = None


class InvestmentThesisOut(BaseModel):
    """UC03 output shape: the XAI Investment Thesis card, its overall risk
    assessment, and its evidence split into strengths/risks - each evidence
    string already includes the ratio's own get_explanation() text, so the
    frontend can render it directly without knowing about FinancialRatio."""

    model_config = ConfigDict(from_attributes=True)

    overall_assessment: str
    strengths: list[str]
    risks: list[str]


class CeoOut(BaseModel):
    name: str
    name_ar: str | None = None
    since: str | None = None
    source_url: str | None = None


class ValuationMethodOut(BaseModel):
    key: str  # graham | epv | dcf
    value: float | None
    skipped: str | None = None
    inputs: dict = {}


class ValuationOut(BaseModel):
    """Fair value from reported financials (valuation_engine.py)."""

    methods: list[ValuationMethodOut]
    low: float | None
    high: float | None
    mid: float | None
    price: float | None
    verdict: str  # undervalued | fair | overvalued | insufficient_data | unknown
    gap_pct: float | None
    analyst_target: float | None
    target_gap_pct: float | None


class KeyStatsOut(BaseModel):
    """Per-share figures a beginner looks for first. Each is None when the
    provider did not report it; P/E and the dividend yield are calculated
    from the last stored closing price."""

    eps: float | None = None
    pe_ratio: float | None = None
    dividend_per_share: float | None = None
    dividend_yield_pct: float | None = None


class AssetDetailOut(AssetSummaryOut):
    """Full shape for the asset detail page: profile + recent prices +
    latest financial statement + the computed ratios and XAI thesis card for
    that statement (None if there isn't a financial statement yet)."""

    prices: list[PriceRecordOut] = []
    financial_statements: list[FinancialStatementOut] = []
    financial_ratios: list[FinancialRatioOut] = []
    news_articles: list[NewsArticleOut] = []
    investment_thesis: InvestmentThesisOut | None = None
    ceo: CeoOut | None = None
    valuation: ValuationOut | None = None
    ai_available: bool = False
    shares_outstanding: float | None = None
    key_stats: KeyStatsOut | None = None
    # "As of" information, so the reader always knows how old the data is.
    price_source: str | None = None
    data_updated_at: datetime | None = None
