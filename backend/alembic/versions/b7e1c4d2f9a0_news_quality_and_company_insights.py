"""news quality columns + company_insights (CEO, fundamentals, AI brief)

Revision ID: b7e1c4d2f9a0
Revises: a3d9e5f7b210
Create Date: 2026-10-20
"""
from alembic import op
import sqlalchemy as sa

revision = "b7e1c4d2f9a0"
down_revision = "a3d9e5f7b210"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("news_articles") as batch:
        batch.add_column(sa.Column("relevance_score", sa.Float(), nullable=True))
        batch.add_column(sa.Column("summary", sa.Text(), nullable=True))
        batch.add_column(sa.Column("language", sa.String(length=5), nullable=True))
        batch.add_column(sa.Column("sentiment_method", sa.String(length=20), nullable=True))

    op.create_table(
        "company_insights",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("ceo_name", sa.String(length=200), nullable=True),
        sa.Column("ceo_name_ar", sa.String(length=200), nullable=True),
        sa.Column("ceo_since", sa.String(length=10), nullable=True),
        sa.Column("ceo_source_url", sa.String(length=300), nullable=True),
        sa.Column("ceo_checked_at", sa.DateTime(), nullable=True),
        sa.Column("description", sa.String(length=4000), nullable=True),
        sa.Column("fundamentals", sa.JSON(), nullable=True),
        sa.Column("data_updated_at", sa.DateTime(), nullable=True),
        sa.Column("ai_brief", sa.JSON(), nullable=True),
    )
    op.create_index("ix_company_insights_asset_id", "company_insights", ["asset_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_company_insights_asset_id", table_name="company_insights")
    op.drop_table("company_insights")
    with op.batch_alter_table("news_articles") as batch:
        batch.drop_column("sentiment_method")
        batch.drop_column("language")
        batch.drop_column("summary")
        batch.drop_column("relevance_score")
