import asyncio
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.infrastructure.postgres.credit_writer import SqlAlchemyCreditWriter


async def fund_account(client, amount, *, payment_id="seed"):
    response = await client.post(
        "/topup", json={"user_id": "alice", "payment_id": payment_id, "amount": amount}
    )
    assert response.status_code == 200, response.text


def assert_pending(response):
    assert response.status_code == 201, response.text
    generation = response.json()
    assert type(generation["id"]) is int
    assert generation["id"] > 0
    assert generation == {
        "id": generation["id"],
        "user_id": "alice",
        "cost": "10.00",
        "status": "pending",
    }
    return generation["id"]


def assert_insufficient_credits(response):
    assert response.status_code == 402, response.text
    assert response.json() == {"detail": "Insufficient credits"}


def test_create_generation_returns_pending_then_402(credits_api):
    async def check():
        async with credits_api() as (client, _):
            await fund_account(client, "10.25")

            created = await client.post("/generations", json={"user_id": "alice"})
            assert_pending(created)

            rejected = await client.post("/generations", json={"user_id": "alice"})
            assert_insufficient_credits(rejected)

    asyncio.run(check())


def test_parallel_generations_spend_last_credits_once(credits_api, monkeypatch):
    async def check():
        async with credits_api() as (client, transaction):
            await fund_account(client, "10.00")
            barrier = asyncio.Barrier(2)
            backend_pids = []
            lock_account = SqlAlchemyCreditWriter.lock_or_create_account

            async def lock_after_both_requests_connect(writer, user_id):
                # Both transactions must hold their connections before either can lock the account.
                backend_pids.append(await writer._session.scalar(text("SELECT pg_backend_pid()")))
                await barrier.wait()
                return await lock_account(writer, user_id)

            with monkeypatch.context() as patch:
                patch.setattr(
                    SqlAlchemyCreditWriter,
                    "lock_or_create_account",
                    lock_after_both_requests_connect,
                )
                async with asyncio.timeout(10):
                    async with asyncio.TaskGroup() as requests:
                        first = requests.create_task(
                            client.post("/generations", json={"user_id": "alice"})
                        )
                        second = requests.create_task(
                            client.post("/generations", json={"user_id": "alice"})
                        )

            assert len(set(backend_pids)) == 2, backend_pids
            created, rejected = sorted(
                (first.result(), second.result()), key=lambda response: response.status_code
            )
            generation_id = assert_pending(created)
            assert_insufficient_credits(rejected)

            async with transaction() as connection:
                balance = await connection.scalar(
                    text("SELECT balance FROM accounts WHERE user_id = 'alice'")
                )
                generations = await connection.execute(
                    text("SELECT id, user_id, cost, status FROM generations")
                )
                debits = await connection.execute(
                    text(
                        "SELECT user_id, generation_id, amount "
                        "FROM credit_operations WHERE type = 'debit'"
                    )
                )

                assert balance == Decimal("0.00")
                assert generations.all() == [(generation_id, "alice", Decimal("10.00"), "pending")]
                assert debits.all() == [("alice", generation_id, Decimal("-10.00"))]

    asyncio.run(check())


@pytest.mark.parametrize(
    ("ok", "final_status", "balance", "refunds"),
    [
        (True, "done", "0.25", []),
        (False, "failed", "10.25", [("refund", "10.00")]),
    ],
)
def test_complete_generation_preserves_first_result(
    credits_api, ok, final_status, balance, refunds
):
    async def check():
        async with credits_api() as (client, _):
            await fund_account(client, "10.25")
            created = await client.post("/generations", json={"user_id": "alice"})
            generation_id = assert_pending(created)
            path = f"/generations/{generation_id}/complete"

            completed = await client.post(path, json={"ok": ok})
            assert completed.status_code == 200, completed.text
            assert completed.json() == {**created.json(), "status": final_status}

            after_completion = await client.get("/balance", params={"user_id": "alice"})
            assert after_completion.status_code == 200, after_completion.text
            snapshot = after_completion.json()
            assert snapshot["balance"] == balance
            assert [(op["type"], op["amount"]) for op in snapshot["operations"]] == [
                *refunds,
                ("debit", "-10.00"),
                ("topup", "10.25"),
            ]

            repeated = await client.post(path, json={"ok": ok})
            assert repeated.status_code == 200, repeated.text
            assert repeated.json() == completed.json()

            conflict = await client.post(path, json={"ok": not ok})
            assert conflict.status_code == 409, conflict.text

            after_conflict = await client.get("/balance", params={"user_id": "alice"})
            assert after_conflict.status_code == 200, after_conflict.text
            assert after_conflict.json() == snapshot

    asyncio.run(check())


def test_complete_unknown_generation_returns_404(credits_api):
    async def check():
        async with credits_api() as (client, _):
            response = await client.post("/generations/1/complete", json={"ok": False})

            assert response.status_code == 404, response.text

    asyncio.run(check())


def test_refund_can_exceed_single_payment_limit(credits_api):
    async def check():
        async with credits_api() as (client, _):
            await fund_account(client, "10.00")
            created = await client.post("/generations", json={"user_id": "alice"})
            generation_id = assert_pending(created)
            await fund_account(client, "9999999999999999.99", payment_id="limit")

            completed = await client.post(
                f"/generations/{generation_id}/complete", json={"ok": False}
            )
            assert completed.status_code == 200, completed.text
            assert completed.json()["status"] == "failed"

            balance = await client.get("/balance", params={"user_id": "alice"})
            assert balance.status_code == 200, balance.text
            assert balance.json()["balance"] == "10000000000000009.99"

    asyncio.run(check())


@pytest.mark.parametrize("body", [{}, {"ok": "false"}])
def test_complete_generation_requires_json_boolean(credits_api, body):
    async def check():
        async with credits_api() as (client, _):
            response = await client.post("/generations/1/complete", json=body)

            assert response.status_code == 422, response.text

    asyncio.run(check())
