"""widen shares_outstanding/volume to bigint

Revision ID: 8c1f2a9b3d4e
Revises: 4ae8c8eb0c50
Create Date: 2026-09-30 00:00:00.000000

Fixes a real bug caught live: Postgres's 32-bit `integer` type maxes out at
~2.14 billion, but large-cap companies (Tesla: ~3.95B shares) and some
high-volume trading days exceed that - inserting them raised
`psycopg2.errors.NumericValueOutOfRange`. Widening both columns to `bigint`.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8c1f2a9b3d4e'
down_revision: Union[str, None] = '4ae8c8eb0c50'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('stocks', 'shares_outstanding',
                     existing_type=sa.Integer(),
                     type_=sa.BigInteger(),
                     existing_nullable=True)
    op.alter_column('price_records', 'volume',
                     existing_type=sa.Integer(),
                     type_=sa.BigInteger(),
                     existing_nullable=False)


def downgrade() -> None:
    op.alter_column('price_records', 'volume',
                     existing_type=sa.BigInteger(),
                     type_=sa.Integer(),
                     existing_nullable=False)
    op.alter_column('stocks', 'shares_outstanding',
                     existing_type=sa.BigInteger(),
                     type_=sa.Integer(),
                     existing_nullable=True)
