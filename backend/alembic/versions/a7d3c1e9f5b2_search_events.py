"""search events for the admin search report

Revision ID: a7d3c1e9f5b2
Revises: f2c7a9d4b1e6
Create Date: 2026-11-03
"""
from alembic import op
import sqlalchemy as sa

revision = "a7d3c1e9f5b2"
down_revision = "f2c7a9d4b1e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "search_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("ticker", sa.String(20), nullable=True),
        sa.Column("query", sa.String(120), nullable=True),
        sa.Column("found", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_search_events_user_id", "search_events", ["user_id"])
    op.create_index("ix_search_events_ticker", "search_events", ["ticker"])
    op.create_index("ix_search_events_created_at", "search_events", ["created_at"])


def downgrade() -> None:
    for name in ("ix_search_events_created_at", "ix_search_events_ticker", "ix_search_events_user_id"):
        op.drop_index(name, table_name="search_events")
    op.drop_table("search_events")
