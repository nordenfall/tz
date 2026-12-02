from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, PlainSerializer, model_validator

from app.domain.credits import CreditAmount


Identifier = Annotated[str, Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")]
OperationId = Annotated[int, Field(gt=0, le=2**63 - 1)]
DecimalCredits = Annotated[
    Decimal,
    PlainSerializer(lambda amount: format(amount, ".2f"), return_type=str),
    Field(description="Exact decimal credit amount as a string with two fractional digits."),
]


class TopUpRequest(BaseModel):
    user_id: Identifier
    payment_id: Identifier
    amount: Annotated[
        CreditAmount,
        Field(description="Positive credit amount in hundredths, with no rounding."),
    ]


class TopUpResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    payment_id: str
    amount: DecimalCredits
    type: Literal["topup"]


class ErrorResponse(BaseModel):
    detail: str


class BalanceQuery(BaseModel):
    user_id: Identifier
    limit: int = Field(default=50, ge=1, le=100, description="Maximum operations per page.")
    cursor_created_at: AwareDatetime | None = Field(
        default=None,
        description="RFC 3339 timestamp from next_cursor.created_at. Supply with cursor_id.",
    )
    cursor_id: OperationId | None = Field(
        default=None,
        description="Operation ID from next_cursor.id. Supply with cursor_created_at.",
    )

    @model_validator(mode="after")
    def require_cursor_pair(self) -> Self:
        if (self.cursor_created_at is None) != (self.cursor_id is None):
            raise ValueError("cursor_created_at and cursor_id must be supplied together")
        return self


class HistoryCursor(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    created_at: AwareDatetime
    id: OperationId


class OperationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: OperationId
    created_at: AwareDatetime
    type: str
    amount: DecimalCredits
    payment_id: str | None


class BalanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    balance: DecimalCredits
    operations: list[OperationResponse] = Field(
        description="Page ordered by created_at descending, then by id descending."
    )
    next_cursor: HistoryCursor | None = Field(
        description="Exclusive boundary for the next page. Null on the last page."
    )
