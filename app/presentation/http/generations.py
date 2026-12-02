from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.create_generation import CreateGeneration
from app.domain.credits import InsufficientCredits
from app.presentation.http.credit_schemas import ErrorResponse
from app.presentation.http.generation_schemas import (
    CreateGenerationRequest,
    CreateGenerationResponse,
)


def create_generations_router(
    provide_create_generation: Callable[[], CreateGeneration],
) -> APIRouter:
    router = APIRouter(
        tags=["generations"],
        responses={503: {"model": ErrorResponse, "description": "Database is not configured."}},
    )

    @router.post(
        "/generations",
        status_code=status.HTTP_201_CREATED,
        responses={402: {"model": ErrorResponse, "description": "Insufficient credits."}},
    )
    async def create_generation(
        body: CreateGenerationRequest,
        use_case: Annotated[CreateGeneration, Depends(provide_create_generation)],
    ) -> CreateGenerationResponse:
        try:
            generation = await use_case.execute(body.user_id)
        except InsufficientCredits as exc:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=str(exc)) from exc
        return CreateGenerationResponse.model_validate(generation)

    return router
