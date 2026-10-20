"""world market news + app cache (daily AI market brief)

Revision ID: d6b3e9f1a2c4
Revises: c4f2a8e6b1d3
Create Date: 2026-10-21
"""
from alembic import op
import sqlalchemy as sa

revision = "d6b3e9f1a2c4"
down_revision = "c4f2a8e6b1d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_news",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("headline", sa.String(length=500), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False, unique=True),
        sa.Column("publish_date", sa.DateTime(), nullable=False),
        sa.Column("language", sa.String(length=5), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("sentiment_score", sa.Float(), nullable=True),
        sa.Column("retrieved_date", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_market_news_publish_date", "market_news", ["publish_date"])
    op.create_table(
        "app_cache",
        sa.Column("key", sa.String(length=100), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("app_cache")
    op.drop_index("ix_market_news_publish_date", table_name="market_news")
    op.drop_table("market_news")
