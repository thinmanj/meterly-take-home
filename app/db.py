"""SQLite-backed storage for Meterly. Async throughout via aiosqlite."""
import os
import aiosqlite

DB_PATH = os.environ.get("METERLY_DB_PATH", "meterly.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS credit_buckets (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    bucket_type TEXT NOT NULL,
    amount REAL NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    bucket_id TEXT NOT NULL REFERENCES credit_buckets(id),
    delta REAL NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usage_events (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    credits_requested REAL NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    result TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS adjustments (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    delta REAL NOT NULL,
    reason TEXT,
    created_at TEXT NOT NULL
);
"""


async def get_db() -> aiosqlite.Connection:
    conn = await aiosqlite.connect(DB_PATH)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON")
    return conn


async def init_db():
    conn = await get_db()
    try:
        await conn.executescript(SCHEMA)
        await conn.commit()
    finally:
        await conn.close()


async def reset_db():
    """Test helper: drop and recreate all tables."""
    conn = await get_db()
    try:
        await conn.executescript(
            """
            DROP TABLE IF EXISTS ledger_entries;
            DROP TABLE IF EXISTS usage_events;
            DROP TABLE IF EXISTS adjustments;
            DROP TABLE IF EXISTS credit_buckets;
            DROP TABLE IF EXISTS accounts;
            """
        )
        await conn.executescript(SCHEMA)
        await conn.commit()
    finally:
        await conn.close()
