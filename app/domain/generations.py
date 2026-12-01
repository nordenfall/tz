from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domain.credits import CreditAmount


class Generation(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    user_id: str
    cost: CreditAmount
    status: Literal["pending", "done", "failed"] = "pending"
