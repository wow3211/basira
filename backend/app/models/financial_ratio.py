import uuid

from sqlalchemy import String, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FinancialRatio(Base):
    """Realizes the SupportingData interface from the class diagram
    (get_explanation() below) so Evidence can point to either a ratio or a
    NewsArticle interchangeably - see app/models/evidence.py."""

    __tablename__ = "financial_ratios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    financial_statement_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("financial_statements.id"), nullable=False, index=True
    )
    ratio_name: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "Debt-to-Equity"
    value: Mapped[float] = mapped_column(Float, nullable=False)
    risk_label: Mapped[str] = mapped_column(String(10), nullable=False)  # Low | Medium | High
    explanation: Mapped[str] = mapped_column(String(500), nullable=False)

    financial_statement = relationship("FinancialStatement", back_populates="ratios")

    def get_explanation(self) -> str:
        return f"{self.ratio_name} = {self.value:.2f} ({self.risk_label} risk): {self.explanation}"
