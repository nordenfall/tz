import asyncio
from datetime import datetime

import httpx
import pytest
from sqlalchemy import text

from app.main import create_app

EMPTY_BALANCE = {"balance": "0.00", "operations": [], "next_cursor": None}


async def topup(client, user_id, payment_id, amount):
    return await client.post(
        "/topup", json={"user_id": user_id, "payment_id": payment_id, "amount": amount}
    )


async def balance(client, user_id, **params):
    response = await client.get("/balance", params={"user_id": user_id, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_topup_acceptance_table(credits_api):
    async def check():
        async with credits_api() as (client, _):
            alice = await balance(client, "alice")
            assert alice == EMPTY_BALANCE
            assert await balance(client, "bob") == EMPTY_BALANCE

            steps = [
                ("alice", "pay_101", 10.25, 200, "10.25", ["pay_101"]),
                ("alice", "pay_101", "10.250", 200, "10.25", ["pay_101"]),
                ("alice", "pay_101", "20.00", 409, "10.25", ["pay_101"]),
                ("bob", "pay_101", 10.25, 409, "10.25", ["pay_101"]),
                ("alice", "pay_102", 10.25, 200, "20.50", ["pay_102", "pay_101"]),
            ]
            for user, payment, amount, status, expected_balance, payments in steps:
                response = await topup(client, user, payment, amount)
                assert response.status_code == status, response.text
                if status == 200:
                    assert response.json() == {
                        "user_id": user,
                        "payment_id": payment,
                        "type": "topup",
                        "amount": "10.25",
                    }
                else:
                    assert response.json() == {
                        "detail": "Payment 'pay_101' has already been used with different details"
                    }

                previous = alice["operations"]
                alice = await balance(client, "alice")
                assert alice["balance"] == expected_balance
                assert alice["next_cursor"] is None
                operations = alice["operations"]
                assert [operation["payment_id"] for operation in operations] == payments
                for operation in operations:
                    assert operation["type"] == "topup"
                    assert operation["amount"] == "10.25"
                    assert operation["id"] > 0
                    assert datetime.fromisoformat(operation["created_at"]).utcoffset() is not None
                if previous:
                    assert operations[-len(previous) :] == previous
                assert await balance(client, "bob") == EMPTY_BALANCE

    asyncio.run(check())


@pytest.mark.parametrize("amount", [0, -1, 10.257])
def test_invalid_amount_leaves_history_unchanged(credits_api, amount):
    async def check():
        async with credits_api() as (client, _):
            assert (await topup(client, "alice", "pay_101", "10.25")).status_code == 200
            before = await balance(client, "alice")

            response = await topup(client, "alice", "pay_invalid", amount)

            assert response.status_code == 422, response.text
            assert response.json()["detail"][0]["loc"] == ["body", "amount"]
            assert await balance(client, "alice") == before

    asyncio.run(check())


def test_parallel_http_replay_credits_once(credits_api):
    async def check():
        async with credits_api() as (client, _):
            first, second = await asyncio.wait_for(
                asyncio.gather(
                    topup(client, "alice", "pay_101", 10.25),
                    topup(client, "alice", "pay_101", "10.250"),
                ),
                timeout=10,
            )
            assert first.status_code == second.status_code == 200
            assert first.json() == second.json()
            page = await balance(client, "alice")
            assert page["balance"] == "10.25"
            assert [operation["payment_id"] for operation in page["operations"]] == ["pay_101"]
            assert page["next_cursor"] is None

    asyncio.run(check())


def test_balance_pages_operations_with_the_same_timestamp(credits_api):
    async def check():
        async with credits_api() as (client, transaction):
            for payment in ("pay_101", "pay_102"):
                assert (await topup(client, "alice", payment, "10.25")).status_code == 200
            assert (await topup(client, "bob", "pay_103", "1.00")).status_code == 200
            async with transaction() as connection:
                await connection.execute(
                    text("UPDATE credit_operations SET created_at = '2026-12-01T10:00:00.123456Z'")
                )

            first = await balance(client, "alice", limit=1)
            cursor = first["next_cursor"]
            (newest,) = first["operations"]
            assert newest["payment_id"] == "pay_102"
            assert cursor == {"created_at": newest["created_at"], "id": newest["id"]}

            second = await balance(
                client,
                "alice",
                limit=1,
                cursor_created_at=cursor["created_at"],
                cursor_id=cursor["id"],
            )
            (oldest,) = second["operations"]
            assert oldest["payment_id"] == "pay_101"
            assert oldest["created_at"] == newest["created_at"]
            assert oldest["id"] < newest["id"]
            assert first["balance"] == second["balance"] == "20.50"
            assert second["next_cursor"] is None

    asyncio.run(check())


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"user_id": "alice", "limit": 0},
        {"user_id": "alice", "limit": 101},
        {"user_id": "alice", "cursor_id": 1},
        {"user_id": "alice", "cursor_created_at": "2026-12-01T00:00:00Z"},
        {"user_id": "alice", "cursor_created_at": "2026-12-01T00:00:00", "cursor_id": 1},
        {"user_id": "alice", "cursor_created_at": "bad-date", "cursor_id": 1},
        {"user_id": "alice", "cursor_created_at": "2026-12-01T00:00:00Z", "cursor_id": 2**63},
    ],
)
def test_invalid_balance_query_returns_422(credits_api, params):
    async def check():
        async with credits_api() as (client, _):
            response = await client.get("/balance", params=params)
            assert response.status_code == 422, response.text
            assert response.json()["detail"]

    asyncio.run(check())


def test_openapi_documents_credit_response_and_cursor_formats(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    async def check():
        app = create_app()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/openapi.json")
            assert response.status_code == 200
            schema = response.json()

        def response_schema(route, status):
            return route["responses"][status]["content"]["application/json"]["schema"]["$ref"]

        topup_route = schema["paths"]["/topup"]["post"]
        balance_route = schema["paths"]["/balance"]["get"]
        assert response_schema(topup_route, "200").endswith("/TopUpResponse")
        assert response_schema(topup_route, "409").endswith("/ErrorResponse")
        assert response_schema(topup_route, "422").endswith("/HTTPValidationError")
        assert response_schema(balance_route, "200").endswith("/BalanceResponse")
        assert response_schema(balance_route, "422").endswith("/HTTPValidationError")

        params = {param["name"]: param for param in balance_route["parameters"]}
        assert params["user_id"]["required"]
        limit = params["limit"]["schema"]
        assert (limit["minimum"], limit["maximum"], limit["default"]) == (1, 100, 50)
        cursor_timestamp_options = params["cursor_created_at"]["schema"]["anyOf"]
        cursor_id_options = params["cursor_id"]["schema"]["anyOf"]
        assert {"type": "string", "format": "date-time"} in cursor_timestamp_options
        assert any(option["type"] == "integer" for option in cursor_id_options)

        models = schema["components"]["schemas"]
        assert models["TopUpResponse"]["properties"]["amount"]["type"] == "string"
        assert models["OperationResponse"]["properties"]["amount"]["type"] == "string"
        page = models["BalanceResponse"]["properties"]
        assert page["balance"]["type"] == "string"
        assert {"$ref": "#/components/schemas/HistoryCursor"} in page["next_cursor"]["anyOf"]
        assert {"type": "null"} in page["next_cursor"]["anyOf"]
        cursor = models["HistoryCursor"]["properties"]
        assert cursor["created_at"]["format"] == "date-time"
        assert cursor["id"]["type"] == "integer"

    asyncio.run(check())


def test_numeric_topup_preserves_cents_and_replay(credits_api):
    async def check():
        async with credits_api() as (client, _):
            response = await client.post(
                "/topup",
                content='{"user_id":"alice","payment_id":"precise","amount":1000000000000000.01}',
                headers={"Content-Type": "application/json"},
            )
            amount = "1000000000000000.01"
            assert response.status_code == 200, response.text
            assert response.json()["amount"] == amount
            invalid = await client.post(
                "/topup",
                content='{"user_id":"alice","payment_id":"invalid","amount":1000000000000000.001}',
                headers={"Content-Type": "application/json"},
            )
            assert invalid.status_code == 422, invalid.text
            replay = await topup(client, "alice", "precise", amount)
            assert replay.status_code == 200
            page = await balance(client, "alice")
            assert page["balance"] == amount
            assert [operation["amount"] for operation in page["operations"]] == [amount]

    asyncio.run(check())


def test_identifier_length_at_unicode_boundary(credits_api):
    async def check():
        async with credits_api() as (client, _):
            allowed = "🌍" * 255
            too_long = allowed + "🌍"
            assert (await topup(client, allowed, allowed, 10)).status_code == 200
            assert (await topup(client, too_long, "new", 10)).status_code == 422
            assert (await topup(client, allowed, too_long, 10)).status_code == 422
            assert (
                await client.post("/generations", json={"user_id": too_long})
            ).status_code == 422
            assert (await client.get("/balance", params={"user_id": too_long})).status_code == 422
            assert (await balance(client, allowed))["balance"] == "10.00"

    asyncio.run(check())
