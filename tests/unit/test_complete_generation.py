from decimal import Decimal

import pytest

from app.domain.generations import Generation, GenerationResultConflict


@pytest.mark.parametrize(
    ("status", "ok", "expected_status", "refund_due"),
    [
        ("pending", True, "done", False),
        ("pending", False, "failed", True),
        ("done", True, "done", False),
        ("failed", False, "failed", False),
    ],
)
def test_complete_generation(status, ok, expected_status, refund_due):
    cost = Decimal("12.50")
    generation = Generation(id=1, user_id="alice", cost=cost, status=status)

    completed, needs_refund = generation.complete(ok)

    assert completed == Generation(id=1, user_id="alice", cost=cost, status=expected_status)
    assert needs_refund is refund_due
    assert generation.status == status


@pytest.mark.parametrize(("status", "ok"), [("done", False), ("failed", True)])
def test_complete_generation_rejects_conflicting_result(status, ok):
    generation = Generation(id=1, user_id="alice", cost=Decimal("12.50"), status=status)

    with pytest.raises(GenerationResultConflict):
        generation.complete(ok)

    assert generation.status == status
