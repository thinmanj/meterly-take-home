"""Ops-console-facing views: balance display, ledger history, manual adjustments."""
import uuid
from datetime import datetime, timezone

import aiosqlite


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def get_dashboard_balance(db: aiosqlite.Connection, account_id: str) -> float:
    """
    Balance shown on the ops dashboard. Intended to always match what the
    account can actually spend right now.
    """
    cursor = await db.execute(
        "SELECT amount FROM credit_buckets WHERE account_id = ?",
        (account_id,),
    )
    rows = await cursor.fetchall()
    return sum(row["amount"] for row in rows)


async def get_ledger_history(db: aiosqlite.Connection, account_id: str) -> list[dict]:
    cursor = await db.execute(
        """
        SELECT id, bucket_id, delta, reason, created_at
        FROM ledger_entries
        WHERE account_id = ?
        ORDER BY created_at DESC
        """,
        (account_id,),
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def create_adjustment(
    db: aiosqlite.Connection, account_id: str, delta: float, reason: str | None
) -> dict:
    """
    Manual credit/debit adjustment issued by an ops admin.
    """
    adjustment_id = str(uuid.uuid4())
    await db.execute(
        """
        INSERT INTO adjustments (id, account_id, delta, reason, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (adjustment_id, account_id, delta, reason, _now_iso()),
    )
    await db.commit()
    return {
        "id": adjustment_id,
        "account_id": account_id,
        "delta": delta,
        "reason": reason,
    }
