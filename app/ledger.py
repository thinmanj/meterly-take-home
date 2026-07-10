"""
Core credit-ledger logic for Meterly.

Credits live in named "buckets" (promo / plan / topup), each with its own
expiration date. When a usage event debits credits, they must be drawn from
the oldest-expiring, non-expired bucket first (FIFO by expires_at), splitting
across buckets when one runs out mid-debit.
"""
import asyncio
import uuid
from datetime import datetime, timezone

import aiosqlite

from app.models import InsufficientCreditsError


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def get_non_expired_buckets_fifo(db: aiosqlite.Connection, account_id: str) -> list[dict]:
    """Non-expired buckets for an account, oldest-expiring first."""
    now = _now_iso()
    cursor = await db.execute(
        """
        SELECT id, account_id, bucket_type, amount, expires_at
        FROM credit_buckets
        WHERE account_id = ? AND expires_at > ? AND amount > 0
        ORDER BY expires_at ASC
        """,
        (account_id, now),
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_spendable_balance(db: aiosqlite.Connection, account_id: str) -> float:
    """The TRUE amount of credit available to spend right now (non-expired only)."""
    buckets = await get_non_expired_buckets_fifo(db, account_id)
    return sum(b["amount"] for b in buckets)


# How many times to re-read and retry a debit when a concurrent debit
# mutates a bucket out from under us mid-transaction. Each retry re-reads
# fresh state and either succeeds, raises InsufficientCreditsError, or loses
# the race again against another writer — so a small bound is plenty; a real
# collision resolves in one or two rounds.
_MAX_DEBIT_ATTEMPTS = 25


async def debit_credits(db: aiosqlite.Connection, account_id: str, amount: float, reason: str) -> list[dict]:
    """
    Debit `amount` credits from `account_id`, drawing FIFO from the
    oldest-expiring non-expired buckets, splitting across buckets as needed.

    Returns a list of {bucket_id, amount_debited} for each bucket touched.
    Raises InsufficientCreditsError if the account doesn't have enough
    non-expired credit.

    Concurrency-safe: each bucket is decremented with a conditional UPDATE
    (``SET amount = amount - :take WHERE amount >= :take``) that re-checks the
    bucket's *current* balance at write time, so two debits racing for the
    same bucket can never over-draw it. If a concurrent debit changes a bucket
    between our read and our write, our conditional UPDATE affects zero rows;
    we roll back and retry from a fresh read. Debits on different accounts
    (and different buckets) touch disjoint rows and never block each other on
    an application-level lock.
    """
    for _ in range(_MAX_DEBIT_ATTEMPTS):
        buckets = await get_non_expired_buckets_fifo(db, account_id)
        total_available = sum(b["amount"] for b in buckets)
        if total_available < amount:
            raise InsufficientCreditsError(
                f"account {account_id} has {total_available} available, needs {amount}"
            )

        remaining = amount
        charged: list[dict] = []
        lost_race = False

        for bucket in buckets:
            if remaining <= 0:
                break
            take = min(bucket["amount"], remaining)

            # Simulates a real round-trip to a remote credit-ledger service (in
            # a production deployment this bucket store would be a separate,
            # network-attached datastore, not an embedded file).
            await asyncio.sleep(0.01)

            # Atomic compare-and-decrement: the DB, not the value we read
            # above, decides whether the bucket can still cover `take`. If a
            # concurrent debit already drew it below `take`, this matches zero
            # rows and we bail out to retry with fresh state.
            cursor = await db.execute(
                "UPDATE credit_buckets SET amount = amount - ? WHERE id = ? AND amount >= ?",
                (take, bucket["id"], take),
            )
            if cursor.rowcount == 0:
                lost_race = True
                break

            entry_id = str(uuid.uuid4())
            await db.execute(
                """
                INSERT INTO ledger_entries (id, account_id, bucket_id, delta, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (entry_id, account_id, bucket["id"], -take, reason, _now_iso()),
            )
            charged.append({"bucket_id": bucket["id"], "amount_debited": take})
            remaining -= take

        if lost_race:
            # Undo any partial debits from this attempt and re-read fresh state.
            await db.rollback()
            continue

        await db.commit()
        return charged

    # Exhausted retries under sustained contention — surface it rather than
    # silently over- or under-charging.
    raise RuntimeError(
        f"debit for account {account_id} could not complete after "
        f"{_MAX_DEBIT_ATTEMPTS} attempts due to concurrent contention"
    )


async def add_bucket(
    db: aiosqlite.Connection,
    account_id: str,
    bucket_type: str,
    amount: float,
    expires_at: str,
) -> dict:
    bucket_id = str(uuid.uuid4())
    await db.execute(
        """
        INSERT INTO credit_buckets (id, account_id, bucket_type, amount, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (bucket_id, account_id, bucket_type, amount, expires_at, _now_iso()),
    )
    await db.commit()
    return {
        "id": bucket_id,
        "account_id": account_id,
        "bucket_type": bucket_type,
        "amount": amount,
        "expires_at": expires_at,
    }
