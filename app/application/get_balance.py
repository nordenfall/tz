from app.application.ports import BalanceCursor, BalancePage, BalanceReader


class GetBalance:
    def __init__(self, reader: BalanceReader) -> None:
        self._reader = reader

    async def execute(
        self, user_id: str, *, limit: int = 50, cursor: BalanceCursor | None = None
    ) -> BalancePage:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        return await self._reader.read(user_id, limit=limit, cursor=cursor)
