import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AdvisorCall(Base):
    """One opinion of the experimental AI advisor (admin-only lab). The price
    on the day of the call is stored, so the call can later be scored
    against what the stock really did."""

    __tablename__ = "advisor_calls"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(20), nullable=False)
    stance: Mapped[str] = mapped_column(String(10), nullable=False)  # buy | hold | avoid
    confidence: Mapped[str] = mapped_column(String(10), nullable=False)  # low | medium | high
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    benchmark_entry: Mapped[float | None] = mapped_column(Float, nullable=True)  # SPY on the same day, if stored
    detail: Mapped[dict] = mapped_column(JSON, nullable=False)  # summary, reasons, risks, change_mind, sources, lang, model
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
