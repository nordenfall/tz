"""Widen the accumulated account balance."""

import sqlalchemy as sa
from alembic import op


revision = "0003_account_balance_precision"
down_revision = "0002_generation_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("accounts", "balance", existing_type=sa.Numeric(18, 2), type_=sa.Numeric(38, 2))


def downgrade() -> None:
    op.alter_column("accounts", "balance", existing_type=sa.Numeric(38, 2), type_=sa.Numeric(18, 2))
