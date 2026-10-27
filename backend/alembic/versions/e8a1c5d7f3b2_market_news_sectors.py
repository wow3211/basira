"""sector tags on world news

Revision ID: e8a1c5d7f3b2
Revises: d6b3e9f1a2c4
Create Date: 2026-10-27
"""
from alembic import op
import sqlalchemy as sa

revision = "e8a1c5d7f3b2"
down_revision = "d6b3e9f1a2c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("market_news") as batch:
        batch.add_column(sa.Column("sectors", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("market_news") as batch:
        batch.drop_column("sectors")
