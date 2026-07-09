"""
Feature to build — see TASK_ENGINEER_B.md, Part 2.

Usage events can be delivered more than once (at-least-once delivery from
whatever's upstream of this API). The same idempotency_key arriving twice
must not double-debit the account, even when the debit legitimately spans
two buckets.

These tests are skipped on the starter code. Un-skip them once you've
implemented idempotent ingestion, and they should pass.
"""
from datetime import datetime, timedelta, timezone

import pytest

from app import ledger
from tests.conftest import make_account


def iso_in(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


@pytest.mark.skip(reason="Not implemented yet — see TASK_ENGINEER_B.md Part 2")
async def test_duplicate_usage_event_is_only_debited_once(client, db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "topup", 100, iso_in(30))

    payload = {
        "account_id": account_id,
        "credits_requested": 30,
        "idempotency_key": "evt-abc-123",
    }

    r1 = await client.post("/usage-events", json=payload)
    r2 = await client.post("/usage-events", json=payload)

    assert r1.status_code == 200
    assert r2.status_code == 200

    remaining = await ledger.get_spendable_balance(db, account_id)
    assert remaining == 70, f"Expected 70 remaining after one 30-credit debit, got {remaining}"


@pytest.mark.skip(reason="Not implemented yet — see TASK_ENGINEER_B.md Part 2")
async def test_duplicate_event_that_spans_two_buckets_still_only_debited_once(client, db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "promo", 15, iso_in(5))
    await ledger.add_bucket(db, account_id, "plan", 100, iso_in(60))

    payload = {
        "account_id": account_id,
        "credits_requested": 25,  # spans both buckets
        "idempotency_key": "evt-spanning-456",
    }

    await client.post("/usage-events", json=payload)
    await client.post("/usage-events", json=payload)  # retry/redelivery

    remaining = await ledger.get_spendable_balance(db, account_id)
    assert remaining == 90, f"Expected 90 remaining after one 25-credit debit, got {remaining}"
