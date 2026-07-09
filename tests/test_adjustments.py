"""
Feature to build — see TASK_ENGINEER_A.md, Part 2.

Manual adjustments need: a mandatory reason, a durable audit trail (who did
it, when, why), and protection against the same adjustment being applied
twice if double-submitted.

These tests are skipped on the starter code. Un-skip them once you've
implemented the feature, and they should pass.
"""
import pytest

from tests.conftest import make_account


@pytest.mark.skip(reason="Not implemented yet — see TASK_ENGINEER_A.md Part 2")
async def test_adjustment_without_reason_is_rejected(client, db):
    account_id = await make_account(db)

    r = await client.post(f"/accounts/{account_id}/adjustments", json={"delta": 50})

    assert r.status_code == 422


@pytest.mark.skip(reason="Not implemented yet — see TASK_ENGINEER_A.md Part 2")
async def test_adjustment_creates_audit_log_entry(client, db):
    account_id = await make_account(db)

    r = await client.post(
        f"/accounts/{account_id}/adjustments",
        json={"delta": 50, "reason": "Manual goodwill credit for outage"},
    )
    assert r.status_code == 200

    audit = await client.get(f"/accounts/{account_id}/audit-log")
    assert audit.status_code == 200
    entries = audit.json()
    assert len(entries) == 1
    assert entries[0]["reason"] == "Manual goodwill credit for outage"


@pytest.mark.skip(reason="Not implemented yet — see TASK_ENGINEER_A.md Part 2")
async def test_double_submitted_adjustment_is_only_applied_once(client, db):
    account_id = await make_account(db)
    payload = {
        "delta": 50,
        "reason": "Manual goodwill credit",
        "idempotency_key": "adj-key-1",
    }

    await client.post(f"/accounts/{account_id}/adjustments", json=payload)
    await client.post(f"/accounts/{account_id}/adjustments", json=payload)  # double-submit

    balance = await client.get(f"/accounts/{account_id}/balance")
    assert balance.json()["balance"] == 50
