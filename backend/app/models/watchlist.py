import uuid
from datetime import datetime

from sqlalchemy import String, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Watchlist(Base):
    """One watchlist per user (User 'owns' Watchlist, 0..1, in the class
    diagram) - enforced here with a unique constraint on user_id."""

    __tablename__ = "watchlists"
    __table_args__ = (UniqueConstraint("user_id", name="uq_watchlist_user"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    date_created: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="watchlist")
    items = relationship("WatchlistItem", back_populates="watchlist", cascade="all, delete-orphan")


class WatchlistItem(Base):
    """Association class between Watchlist and Asset (carries date_added -
    the reason a plain many-to-many table wasn't used, per the class-diagram
    design notes)."""

    __tablename__ = "watchlist_items"
    __table_args__ = (UniqueConstraint("watchlist_id", "asset_id", name="uq_watchlist_asset"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    watchlist_id: Mapped[str] = mapped_column(String(36), ForeignKey("watchlists.id"), nullable=False, index=True)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, index=True)
    date_added: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    watchlist = relationship("Watchlist", back_populates="items")
    asset = relationship("Asset")
