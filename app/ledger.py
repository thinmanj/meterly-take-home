"""
Core credit-ledger logic for Meterly.

Credits live in named "buckets" (promo / plan / topup), each with its own
expiration date. When a usage event debits credits, they must be drawn from
the oldest-expiring, non-expired bucket first (FIFO by expires_at), splitting
across buckets when one runs out mid-debit.
"""
import asyncio
import json
import sqlite3
import uuid
from datetime import datetime, timezone

import aiosqlite

from app.models import InsufficientCreditsError


class _BucketContended(Exception):
    """Internal signal: a concurrent debit changed a bucket we targeted between
    our read and our conditional write. The caller re-reads and retries."""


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
        try:
            charged = await _attempt_debit(db, account_id, amount, reason)
        except _BucketContended:
            # A concurrent debit changed a bucket we targeted. Undo any partial
            # work from this attempt and re-read fresh state.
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


async def _attempt_debit(
    db: aiosqlite.Connection, account_id: str, amount: float, reason: str
) -> list[dict]:
    """
    One debit attempt inside the caller's open transaction. Does NOT commit or
    roll back — that's the caller's job, so this can compose with other writes
    (e.g. idempotent event ingestion) in a single atomic transaction.

    Raises InsufficientCreditsError if the account lacks non-expired credit, or
    _BucketContended if a concurrent writer changed a targeted bucket.
    """
    buckets = await get_non_expired_buckets_fifo(db, account_id)
    total_available = sum(b["amount"] for b in buckets)
    if total_available < amount:
        raise InsufficientCreditsError(
            f"account {account_id} has {total_available} available, needs {amount}"
        )

    remaining = amount
    charged: list[dict] = []

    for bucket in buckets:
        if remaining <= 0:
            break
        take = min(bucket["amount"], remaining)

        # Simulates a real round-trip to a remote credit-ledger service (in a
        # production deployment this bucket store would be a separate,
        # network-attached datastore, not an embedded file).
        await asyncio.sleep(0.01)

        # Atomic compare-and-decrement: the DB, not the value we read above,
        # decides whether the bucket can still cover `take`. If a concurrent
        # debit already drew it below `take`, this matches zero rows and we
        # bail out to retry with fresh state.
        cursor = await db.execute(
            "UPDATE credit_buckets SET amount = amount - ? WHERE id = ? AND amount >= ?",
            (take, bucket["id"], take),
        )
        if cursor.rowcount == 0:
            raise _BucketContended()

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

    return charged


async def _load_recorded_event(db: aiosqlite.Connection, idempotency_key: str) -> dict | None:
    """Return the stored result for an already-processed event, or None if this
    key has never been fully processed."""
    cursor = await db.execute(
        "SELECT result FROM usage_events WHERE idempotency_key = ?",
        (idempotency_key,),
    )
    row = await cursor.fetchone()
    if row is None or row["result"] is None:
        return None
    return json.loads(row["result"])


async def ingest_usage_event(
    db: aiosqlite.Connection,
    account_id: str,
    credits_requested: float,
    idempotency_key: str,
) -> dict:
    """
    Debit an account for a usage event, exactly once per `idempotency_key`.

    At-least-once delivery means the same event can arrive more than once,
    including two copies at nearly the same instant. We make ingestion
    idempotent by claiming the key, debiting, and recording the result all in
    ONE transaction:

    - The first arrival inserts the `usage_events` row (claiming the key via
      the UNIQUE constraint), debits, stores the result JSON, then commits.
    - A duplicate finds the recorded result and returns it verbatim without
      debiting again. If it races the original and gets there first, its
      INSERT blocks on the writer lock until the original commits, then trips
      the UNIQUE constraint — and because claim + debit + result commit
      atomically, the result is guaranteed visible by the time the key is.

    Returns {"credits_debited", "buckets_charged"}. Raises
    InsufficientCreditsError if the account can't cover the debit.
    """
    for _ in range(_MAX_DEBIT_ATTEMPTS):
        recorded = await _load_recorded_event(db, idempotency_key)
        if recorded is not None:
            return recorded

        event_id = str(uuid.uuid4())
        try:
            await db.execute(
                """
                INSERT INTO usage_events (id, account_id, credits_requested, idempotency_key, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event_id, account_id, credits_requested, idempotency_key, _now_iso()),
            )
        except sqlite3.IntegrityError:
            # A concurrent duplicate already claimed this key. Roll back and
            # loop: _load_recorded_event will now see its committed result.
            await db.rollback()
            continue

        try:
            charged = await _attempt_debit(
                db, account_id, credits_requested, reason=f"usage_event:{event_id}"
            )
        except _BucketContended:
            # Bucket changed under us — drop the claim too and retry cleanly.
            await db.rollback()
            continue
        except InsufficientCreditsError:
            # Release the claim so a later retry (e.g. after a top-up) can
            # legitimately reprocess this key; nothing was debited.
            await db.rollback()
            raise

        result = {"credits_debited": credits_requested, "buckets_charged": charged}
        await db.execute(
            "UPDATE usage_events SET result = ? WHERE id = ?",
            (json.dumps(result), event_id),
        )
        await db.commit()
        return result

    raise RuntimeError(
        f"usage event for account {account_id} could not complete after "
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
