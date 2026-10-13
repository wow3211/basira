import uuid
from datetime import date as date_type, datetime

from sqlalchemy import String, ForeignKey, Float, BigInteger, Date, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PriceRecord(Base):
    """One OHLCV record for an asset on a given date. Carries the shared
    ExternalData provenance fields (retrieved_date / source_provider) inline
    rather than via a separate ExternalData table, since SQL doesn't need an
    abstract-class table the way the UML model does - the provenance columns
    are just repeated on PriceRecord, FinancialStatement and NewsArticle."""

    __tablename__ = "price_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, index=True)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    open_price: Mapped[float] = mapped_column(Float, nullable=False)
    close_price: Mapped[float] = mapped_column(Float, nullable=False)
    high_price: Mapped[float] = mapped_column(Float, nullable=False)
    low_price: Mapped[float] = mapped_column(Float, nullable=False)
    # BigInteger, not Integer: same overflow risk as Stock.shares_outstanding
    # - a handful of high-volume days (meme-stock spikes, etc.) can exceed
    # Postgres's 32-bit integer range.
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)

    retrieved_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    data_source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("data_sources.id"), nullable=True)

    def get_price_change(self) -> float:
        return self.close_price - self.open_price
