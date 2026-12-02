from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool

from app.presentation.http.credit_schemas import DecimalCredits, Identifier


class CreateGenerationRequest(BaseModel):
    user_id: Identifier


class CreateGenerationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str
    cost: DecimalCredits
    status: Literal["pending"]


class CompleteGenerationRequest(BaseModel):
    ok: StrictBool


class CompleteGenerationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str
    cost: DecimalCredits
    status: Literal["done", "failed"]
