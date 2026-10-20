"""long-range weekly price history on company_insights

Revision ID: c4f2a8e6b1d3
Revises: b7e1c4d2f9a0
Create Date: 2026-10-21
"""
from alembic import op
import sqlalchemy as sa

revision = "c4f2a8e6b1d3"
down_revision = "b7e1c4d2f9a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("company_insights") as batch:
        batch.add_column(sa.Column("price_history", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("price_history_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("company_insights") as batch:
        batch.drop_column("price_history_at")
        batch.drop_column("price_history")
