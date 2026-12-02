from decimal import Decimal, localcontext
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


ACCOUNT_BALANCE_PRECISION = 38
CreditAmount = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
_credit_amount = TypeAdapter(CreditAmount)


class InsufficientCredits(Exception):
    pass


class Account(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: str
    balance: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=ACCOUNT_BALANCE_PRECISION, decimal_places=2
    )

    def credit(self, amount: Decimal) -> Self:
        amount = _credit_amount.validate_python(amount)
        with localcontext(prec=ACCOUNT_BALANCE_PRECISION + 1):
            balance = self.balance + amount
        return type(self)(user_id=self.user_id, balance=balance)

    def debit(self, amount: Decimal) -> Self:
        amount = _credit_amount.validate_python(amount)
        if self.balance < amount:
            raise InsufficientCredits("Insufficient credits")
        with localcontext(prec=ACCOUNT_BALANCE_PRECISION + 1):
            balance = self.balance - amount
        return type(self)(user_id=self.user_id, balance=balance)


class CreditOperation(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: str
    payment_id: str
    amount: CreditAmount
    type: Literal["topup"] = "topup"


class GenerationDebit(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: str
    generation_id: int
    amount: CreditAmount


class GenerationRefund(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: str
    generation_id: int
    amount: CreditAmount
