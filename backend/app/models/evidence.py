import uuid

from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Evidence(Base):
    """Association between an InvestmentThesisCard and one piece of
    SupportingData. True polymorphic association (one FK that can point at
    either table) needs either single-table inheritance for FinancialRatio
    and NewsArticle or a generic-relationship hack - both add complexity for
    little benefit at this scale, so instead: two nullable FKs plus a
    `supporting_data_type` discriminator, with exactly one of the two FKs
    populated depending on the type. get_supporting_data() below hides that
    detail from callers, which is what the class diagram's
    Evidence.getSupportingData(): SupportingData signature promises."""

    __tablename__ = "evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thesis_card_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("investment_thesis_cards.id"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)  # "strength" | "risk"

    supporting_data_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "ratio" | "news"
    financial_ratio_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("financial_ratios.id"), nullable=True)
    news_article_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("news_articles.id"), nullable=True)

    thesis_card = relationship("InvestmentThesisCard", back_populates="evidence_items")
    financial_ratio = relationship("FinancialRatio")
    news_article = relationship("NewsArticle")

    def get_supporting_data(self):
        return self.financial_ratio if self.supporting_data_type == "ratio" else self.news_article
