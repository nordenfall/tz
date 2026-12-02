from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.domain.credits import ACCOUNT_BALANCE_PRECISION


class Base(DeclarativeBase):
    pass


accounts = Table(
    "accounts",
    Base.metadata,
    Column("user_id", Text(), primary_key=True),
    Column("balance", Numeric(ACCOUNT_BALANCE_PRECISION, 2), nullable=False, server_default="0"),
    CheckConstraint(
        "balance >= 0 AND balance <> 'NaN'::numeric",
        name="ck_accounts_balance_nonnegative",
    ),
)


class GenerationRow(Base):
    __tablename__ = "generations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'done', 'failed')", name="ck_generations_status"
        ),
        CheckConstraint(
            "cost > 0 AND cost <> 'NaN'::numeric", name="ck_generations_cost_positive"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        Text, ForeignKey("accounts.user_id", name="fk_generations_account")
    )
    status: Mapped[str] = mapped_column(Text)
    cost: Mapped[Decimal] = mapped_column(Numeric(18, 2))


credit_operations = Table(
    "credit_operations",
    Base.metadata,
    Column("id", BigInteger(), Identity(), primary_key=True),
    Column(
        "user_id",
        Text(),
        ForeignKey("accounts.user_id", name="fk_credit_operations_account"),
        nullable=False,
    ),
    Column("type", Text(), nullable=False),
    Column("amount", Numeric(18, 2), nullable=False),
    Column("payment_id", Text()),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column(
        "generation_id",
        BigInteger(),
        ForeignKey("generations.id", name="fk_credit_operations_generation"),
    ),
    UniqueConstraint("payment_id", name="uq_credit_operations_payment_id"),
    UniqueConstraint("generation_id", "type", name="uq_credit_operations_generation_type"),
)
Index(
    "ix_credit_operations_history",
    credit_operations.c.user_id,
    credit_operations.c.created_at.desc(),
    credit_operations.c.id.desc(),
)
