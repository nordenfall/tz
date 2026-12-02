from uuid import uuid4

import httpx
import pytest


@pytest.fixture
def client():
    with httpx.Client(base_url="http://localhost", timeout=5, trust_env=False) as client:
        yield client


@pytest.fixture
def user_id():
    return f"acceptance-user-{uuid4().hex}"


def payment(user_id, amount):
    return {
        "user_id": user_id,
        "payment_id": f"acceptance-payment-{uuid4().hex}",
        "amount": amount,
    }


def topup(client, payload):
    response = client.post("/topup", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def balance(client, user_id):
    response = client.get("/balance", params={"user_id": user_id})
    assert response.status_code == 200, response.text
    return response.json()


def create_generation(client, user_id):
    response = client.post("/generations", json={"user_id": user_id})
    assert response.status_code == 201, response.text
    generation = response.json()
    assert generation["status"] == "pending"
    return generation


def fail_generation(client, generation):
    response = client.post(f"/generations/{generation['id']}/complete", json={"ok": False})
    assert response.status_code == 200, response.text
    return response.json()


def test_proxy_root_opens_swagger_ui(client):
    response = client.get("/", follow_redirects=True)
    assert response.status_code == 200, response.text
    assert response.url == "http://localhost/docs"
    assert "swagger-ui" in response.text.lower()
    assert "/openapi.json" in response.text


def test_proxy_serves_openapi(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200, response.text
    schema = response.json()

    assert schema["openapi"]
    for path, method in (
        ("/topup", "post"),
        ("/generations", "post"),
        ("/generations/{id}/complete", "post"),
        ("/balance", "get"),
    ):
        assert method in schema["paths"].get(path, {}), f"Missing {method.upper()} {path}"


def test_generation_rejects_insufficient_credits(client, user_id):
    topup(client, payment(user_id, "9.99"))
    before = balance(client, user_id)
    assert before["balance"] == "9.99"

    response = client.post("/generations", json={"user_id": user_id})

    assert response.status_code == 402, response.text
    assert balance(client, user_id) == before


def test_repeated_payment_is_credited_once(client, user_id):
    payload = payment(user_id, "10.25")
    first = topup(client, payload)

    assert topup(client, payload) == first
    snapshot = balance(client, user_id)
    assert snapshot["balance"] == "10.25"
    (operation,) = snapshot["operations"]
    assert operation["type"] == "topup"
    assert operation["amount"] == "10.25"
    assert operation["payment_id"] == payload["payment_id"]


def test_failed_generation_refunds_credits(client, user_id):
    topup(client, payment(user_id, "10.25"))
    generation = create_generation(client, user_id)
    assert balance(client, user_id)["balance"] == "0.25"

    completed = fail_generation(client, generation)
    assert completed == {**generation, "status": "failed"}

    snapshot = balance(client, user_id)
    assert snapshot["balance"] == "10.25"
    operations = [(operation["type"], operation["amount"]) for operation in snapshot["operations"]]
    assert operations == [
        ("refund", "10.00"),
        ("debit", "-10.00"),
        ("topup", "10.25"),
    ]


def test_repeated_completion_preserves_balance_and_history(client, user_id):
    topup(client, payment(user_id, "10.00"))
    generation = create_generation(client, user_id)
    first = fail_generation(client, generation)
    assert first == {**generation, "status": "failed"}
    before = balance(client, user_id)
    assert before["balance"] == "10.00"

    assert fail_generation(client, generation) == first
    assert balance(client, user_id) == before
