import uuid
from datetime import datetime

from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class InvestmentThesisCard(Base):
    __tablename__ = "investment_thesis_cards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("assets.id"), nullable=False, index=True)
    generated_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    overall_assessment: Mapped[str] = mapped_column(String(20), nullable=False)  # Low | Medium | High risk

    evidence_items = relationship("Evidence", back_populates="thesis_card", cascade="all, delete-orphan")

    def compile_evidence(self) -> list[str]:
        return [item.get_supporting_data().get_explanation() for item in self.evidence_items]
