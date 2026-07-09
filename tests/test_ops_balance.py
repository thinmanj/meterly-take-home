"""
This test demonstrates the bug you're being asked to fix — see
TASK_ENGINEER_A.md, Part 1.

The ops dashboard's balance should always match what the account can
actually spend. Run this file on the unmodified starter code and it fails
once a bucket has expired.
"""
from datetime import datetime, timedelta, timezone

from app import ledger, ops
from tests.conftest import make_account


def iso_in(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


async def test_dashboard_balance_matches_spendable_balance(db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "promo", 40, iso_in(-1))  # expired
    await ledger.add_bucket(db, account_id, "plan", 60, iso_in(30))  # valid

    dashboard_balance = await ops.get_dashboard_balance(db, account_id)
    spendable_balance = await ledger.get_spendable_balance(db, account_id)

    assert dashboard_balance == spendable_balance, (
        f"Dashboard shows {dashboard_balance} but the account can only "
        f"actually spend {spendable_balance} — the dashboard is counting "
        f"an expired bucket as available."
    )
