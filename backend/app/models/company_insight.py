import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CompanyInsight(Base):
    """Per-company extras that sit beside the core market data:

    - who the CEO is (from Wikidata, with a link to check it);
    - the fundamentals the fair-value engine needs (EPS, book value, cash,
      debt, free-cash-flow history, analyst target) as reported by the
      provider - kept as JSON because providers differ in what they report;
    - the cached AI brief, one per language, so we only pay for a new one
      when the underlying data changed.
    """

    __tablename__ = "company_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, unique=True, index=True)

    ceo_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ceo_name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ceo_since: Mapped[str | None] = mapped_column(String(10), nullable=True)
    ceo_source_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ceo_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    description: Mapped[str | None] = mapped_column(String(4000), nullable=True)
    fundamentals: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    data_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Weekly closes [{date, close}] newest first, for the 1Y/5Y/Max chart.
    # Refreshed at most weekly to save the data provider's daily quota.
    price_history: Mapped[list | None] = mapped_column(JSON, nullable=True)
    price_history_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # {"ar": {...brief..., "generated_at": iso, "model": str}, "en": {...}}
    ai_brief: Mapped[dict | None] = mapped_column(JSON, nullable=True)
