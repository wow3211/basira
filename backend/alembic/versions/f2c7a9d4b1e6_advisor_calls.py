"""experimental AI advisor calls

Revision ID: f2c7a9d4b1e6
Revises: e8a1c5d7f3b2
Create Date: 2026-11-03
"""
from alembic import op
import sqlalchemy as sa

revision = "f2c7a9d4b1e6"
down_revision = "e8a1c5d7f3b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "advisor_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asset_id", sa.String(36), sa.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ticker", sa.String(20), nullable=False),
        sa.Column("stance", sa.String(10), nullable=False),
        sa.Column("confidence", sa.String(10), nullable=False),
        sa.Column("horizon_months", sa.Integer(), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("benchmark_entry", sa.Float(), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_advisor_calls_user_id", "advisor_calls", ["user_id"])
    op.create_index("ix_advisor_calls_asset_id", "advisor_calls", ["asset_id"])


def downgrade() -> None:
    op.drop_index("ix_advisor_calls_asset_id", table_name="advisor_calls")
    op.drop_index("ix_advisor_calls_user_id", table_name="advisor_calls")
    op.drop_table("advisor_calls")
