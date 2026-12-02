from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.application.complete_generation import CompleteGeneration
from app.application.create_generation import CreateGeneration
from app.domain.credits import InsufficientCredits
from app.domain.generations import GenerationNotFound, GenerationResultConflict
from app.presentation.http.credit_schemas import ErrorResponse
from app.presentation.http.generation_schemas import (
    CompleteGenerationRequest,
    CompleteGenerationResponse,
    CreateGenerationRequest,
    CreateGenerationResponse,
)


def create_generations_router(
    provide_create_generation: Callable[[], CreateGeneration],
    provide_complete_generation: Callable[[], CompleteGeneration],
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
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=str(exc)
            ) from exc
        return CreateGenerationResponse.model_validate(generation)

    @router.post(
        "/generations/{id}/complete",
        responses={
            404: {"model": ErrorResponse, "description": "Generation not found."},
            409: {
                "model": ErrorResponse,
                "description": "Generation already completed with a different result.",
            },
        },
    )
    async def complete_generation(
        id: Annotated[int, Path(ge=-(2**63), le=2**63 - 1)],
        body: CompleteGenerationRequest,
        use_case: Annotated[CompleteGeneration, Depends(provide_complete_generation)],
    ) -> CompleteGenerationResponse:
        try:
            generation = await use_case.execute(id, body.ok)
        except GenerationNotFound as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except GenerationResultConflict as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
        return CompleteGenerationResponse.model_validate(generation)

    return router
