import uuid

from sqlalchemy import String, ForeignKey, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Asset(Base):
    """Abstract-in-UML Asset base, implemented as joined-table inheritance:
    one `assets` row per ticker plus a `stocks` or `etfs` row for the
    subtype-specific fields. Mirrors the Asset <|-- Stock/ETF generalization
    in the class diagram directly, rather than flattening into one table."""

    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    ticker: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    asset_name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(10), nullable=False)  # "stock" | "etf" (discriminator)
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(50), nullable=True)

    __mapper_args__ = {"polymorphic_identity": "asset", "polymorphic_on": asset_type}


class Stock(Asset):
    __tablename__ = "stocks"

    id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), primary_key=True)
    shares_outstanding: Mapped[int | None] = mapped_column(Integer, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __mapper_args__ = {"polymorphic_identity": "stock"}


class ETF(Asset):
    __tablename__ = "etfs"

    id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), primary_key=True)
    expense_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    fund_family: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __mapper_args__ = {"polymorphic_identity": "etf"}
