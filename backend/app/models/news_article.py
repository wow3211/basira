import uuid
from datetime import datetime

from sqlalchemy import String, ForeignKey, Float, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, index=True)
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    publish_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # -1.0..1.0, set by NLP classifier
    # How much the article is about *this* company (0..1). Alpha Vantage
    # provides it for US news; the AI scores it for Arabic (Saudi) news.
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # "provider" (Alpha Vantage's own score) or "ai" (scored by Claude).
    sentiment_method: Mapped[str | None] = mapped_column(String(20), nullable=True)

    retrieved_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    data_source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("data_sources.id"), nullable=True)

    def get_explanation(self) -> str:
        """Realizes the same SupportingData interface as FinancialRatio.get_explanation()
        (see app/models/financial_ratio.py) so Evidence can treat both uniformly."""
        sentiment = f"{self.sentiment_score:+.2f} sentiment" if self.sentiment_score is not None else "unscored"
        return f'"{self.headline}" ({self.source}, {self.publish_date.date()}, {sentiment})'
