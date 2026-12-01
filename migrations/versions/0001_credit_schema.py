"""Create accounts and credit operation history."""

import sqlalchemy as sa
from alembic import op


revision = "0001_credit_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("user_id", sa.Text(), primary_key=True),
        sa.Column("balance", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "balance >= 0 AND balance <> 'NaN'::numeric",
            name="ck_accounts_balance_nonnegative",
        ),
    )
    op.create_table(
        "credit_operations",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("accounts.user_id", name="fk_credit_operations_account"),
            nullable=False,
        ),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("payment_id", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("payment_id", name="uq_credit_operations_payment_id"),
    )
    op.create_index(
        "ix_credit_operations_history",
        "credit_operations",
        ["user_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )


def downgrade() -> None:
    op.drop_index("ix_credit_operations_history", table_name="credit_operations")
    op.drop_table("credit_operations")
    op.drop_table("accounts")
