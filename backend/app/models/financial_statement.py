import uuid
from datetime import datetime

from sqlalchemy import String, ForeignKey, Float, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FinancialStatement(Base):
    """One quarterly statement for an asset. FinancialRatio rows are computed
    from this (see app/services/ratio_engine.py) rather than stored as
    generated columns, so the calculation logic stays inspectable/testable."""

    __tablename__ = "financial_statements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, index=True)
    quarter: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)

    revenue: Mapped[float] = mapped_column(Float, nullable=False)
    net_income: Mapped[float] = mapped_column(Float, nullable=False)
    # Nullable: not every provider reports these (Sahmk has no current
    # assets/liabilities) - the ratio engine skips ratios it lacks inputs for.
    total_debt: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_equity: Mapped[float] = mapped_column(Float, nullable=False)
    current_assets: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_liabilities: Mapped[float | None] = mapped_column(Float, nullable=True)

    retrieved_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    data_source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("data_sources.id"), nullable=True)

    ratios = relationship("FinancialRatio", back_populates="financial_statement", cascade="all, delete-orphan")
