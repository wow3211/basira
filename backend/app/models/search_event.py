import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SearchEvent(Base):
    """One user looking up a stock, for the admin search report.

    kind: "view" (opened a stock already in the database), "fetch" (first
    time, retrieved from the provider) or "query" (a typed search; `found`
    says whether it matched a stock). Repeated views of the same stock by the
    same user within 30 minutes are counted once."""

    __tablename__ = "search_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    ticker: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    query: Mapped[str | None] = mapped_column(String(120), nullable=True)
    found: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
