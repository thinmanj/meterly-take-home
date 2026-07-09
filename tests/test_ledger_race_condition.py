"""
This test demonstrates the bug you're being asked to fix — see
TASK_ENGINEER_B.md, Part 1.

Two concurrent usage events debit the same bucket. Individually, each one
sees "enough" balance. Together, they should not both succeed if the bucket
can't cover both. Run this file on the unmodified starter code and it fails.
"""
import asyncio
from datetime import datetime, timedelta, timezone

from app import ledger
from app.models import InsufficientCreditsError
from tests.conftest import make_account


def iso_in(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


async def test_concurrent_debits_never_overdraw_a_bucket(db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "topup", 100, iso_in(30))

    # Two concurrent debits of 60 each. Only one can succeed — the bucket
    # only has 100. Each connection uses its own DB handle, the same way two
    # separate API requests would.
    from app import db as db_module

    async def debit_with_own_connection():
        conn = await db_module.get_db()
        try:
            return await ledger.debit_credits(conn, account_id, 60, reason="race-test")
        except InsufficientCreditsError:
            return None
        finally:
            await conn.close()

    results = await asyncio.gather(
        debit_with_own_connection(),
        debit_with_own_connection(),
    )

    succeeded = [r for r in results if r is not None]
    assert len(succeeded) == 1, (
        "Both concurrent debits succeeded — the bucket was over-drawn. "
        "The debit logic has a check-then-act race: it reads the bucket's "
        "amount once, then writes a new amount computed from that stale "
        "read, instead of re-checking atomically at write time."
    )

    remaining = await ledger.get_spendable_balance(db, account_id)
    assert remaining >= 0, f"Bucket went negative: {remaining}"
