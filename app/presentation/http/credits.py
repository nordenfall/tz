from collections.abc import AsyncIterator, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.application.get_balance import GetBalance
from app.application.ports import BalanceCursor
from app.application.topup import PaymentConflict, TopUp
from app.presentation.http.credit_schemas import (
    BalanceQuery,
    BalanceResponse,
    ErrorResponse,
    TopUpRequest,
    TopUpResponse,
)


def create_credits_router(
    provide_topup: Callable[[], TopUp],
    provide_balance: Callable[[], AsyncIterator[GetBalance]],
) -> APIRouter:
    router = APIRouter(
        tags=["credits"],
        responses={503: {"model": ErrorResponse, "description": "Database is not configured."}},
    )

    @router.post(
        "/topup",
        responses={
            200: {"description": "Payment credited or previously credited with the same details."},
            409: {
                "model": ErrorResponse,
                "description": "Payment ID used with a different user or amount.",
            },
        },
    )
    async def topup(
        body: TopUpRequest, use_case: Annotated[TopUp, Depends(provide_topup)]
    ) -> TopUpResponse:
        try:
            operation = await use_case.execute(body.user_id, body.payment_id, body.amount)
        except PaymentConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return TopUpResponse.model_validate(operation)

    @router.get(
        "/balance",
        description=(
            "Read the balance and a page of history from one database snapshot. "
            "An unknown user has a zero balance and empty history. "
            "Send both cursor parameters from next_cursor to continue."
        ),
    )
    async def balance(
        query: Annotated[BalanceQuery, Query()],
        use_case: Annotated[GetBalance, Depends(provide_balance)],
    ) -> BalanceResponse:
        cursor = None
        if query.cursor_created_at is not None and query.cursor_id is not None:
            cursor = BalanceCursor(query.cursor_created_at, query.cursor_id)
        page = await use_case.execute(query.user_id, limit=query.limit, cursor=cursor)
        return BalanceResponse.model_validate(page)

    return router
