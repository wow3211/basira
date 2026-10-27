import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MarketNews(Base):
    """World / economy headlines that move whole markets (oil, rates, wars,
    tariffs, elections...). Not tied to one company: the AI links them to
    sectors and stocks. Collected at most every few hours from free feeds."""

    __tablename__ = "market_news"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False, unique=True)
    publish_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    language: Mapped[str | None] = mapped_column(String(5), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Sector keys from services/sectors.py, e.g. ["energy", "macro"].
    sectors: Mapped[list | None] = mapped_column(JSON, nullable=True)
    retrieved_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AppCache(Base):
    """Small key/value store for app-wide cached results, e.g. the daily
    "what is happening in the world" AI brief (one row per language) and the
    time the world news was last collected."""

    __tablename__ = "app_cache"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
