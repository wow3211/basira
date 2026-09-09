import uuid
from datetime import datetime

from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DataSource(Base):
    """Admin-managed external provider config (UC10 - Manage API Keys / Data
    Sources), e.g. Alpha Vantage or Yahoo Finance. PriceRecord, FinancialStatement
    and NewsArticle each reference one via data_source_id (the shared
    ExternalData.sourceProvider link from the class diagram)."""

    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    api_key: Mapped[str] = mapped_column(String(255), nullable=False)
    endpoint_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="inactive")  # active | inactive | invalid
    last_validated: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
