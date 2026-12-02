from typing import Literal, Self

from pydantic import BaseModel, ConfigDict

from app.domain.credits import CreditAmount


class GenerationNotFound(Exception):
    pass


class GenerationResultConflict(Exception):
    pass


class Generation(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    user_id: str
    cost: CreditAmount
    status: Literal["pending", "done", "failed"] = "pending"

    def complete(self, ok: bool) -> tuple[Self, bool]:
        """Return the resulting generation and whether a refund is due."""
        result = "done" if ok else "failed"
        if self.status == "pending":
            return self.model_copy(update={"status": result}), result == "failed"
        if self.status == result:
            return self, False
        raise GenerationResultConflict("Generation already completed with a different result")
