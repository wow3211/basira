"""make debt/current assets/current liabilities nullable

Revision ID: a3d9e5f7b210
Revises: 8c1f2a9b3d4e
Create Date: 2026-10-14 00:00:00.000000

Saudi (Sahmk) statements don't include current assets/liabilities, so those
columns - and total_debt, which some providers omit - must allow NULL; the
ratio engine then skips any ratio whose inputs are missing.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3d9e5f7b210'
down_revision: Union[str, None] = '8c1f2a9b3d4e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = ('total_debt', 'current_assets', 'current_liabilities')


def upgrade() -> None:
    with op.batch_alter_table('financial_statements') as batch:
        for name in _COLUMNS:
            batch.alter_column(name, existing_type=sa.Float(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table('financial_statements') as batch:
        for name in _COLUMNS:
            batch.alter_column(name, existing_type=sa.Float(), nullable=False)
