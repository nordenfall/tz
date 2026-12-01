"""Create generations and link credit operations to them."""

import sqlalchemy as sa
from alembic import op


revision = "0002_generation_schema"
down_revision = "0001_credit_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "generations",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("accounts.user_id", name="fk_generations_account"),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("cost", sa.Numeric(18, 2), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'done', 'failed')", name="ck_generations_status"
        ),
        sa.CheckConstraint(
            "cost > 0 AND cost <> 'NaN'::numeric", name="ck_generations_cost_positive"
        ),
    )
    op.add_column(
        "credit_operations",
        sa.Column(
            "generation_id",
            sa.BigInteger(),
            sa.ForeignKey("generations.id", name="fk_credit_operations_generation"),
        ),
    )
    op.create_unique_constraint(
        "uq_credit_operations_generation_type", "credit_operations", ["generation_id", "type"]
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_credit_operations_generation_type", "credit_operations", type_="unique"
    )
    op.drop_constraint("fk_credit_operations_generation", "credit_operations", type_="foreignkey")
    op.drop_column("credit_operations", "generation_id")
    op.drop_table("generations")
