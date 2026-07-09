"""Baseline behavior — these should all pass out of the box."""
from datetime import datetime, timedelta, timezone

import pytest

from app import ledger
from app.models import InsufficientCreditsError
from tests.conftest import make_account


def iso_in(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


async def test_debit_from_single_bucket(db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "topup", 100, iso_in(30))

    charged = await ledger.debit_credits(db, account_id, 40, reason="test")

    assert len(charged) == 1
    assert charged[0]["amount_debited"] == 40
    assert await ledger.get_spendable_balance(db, account_id) == 60


async def test_debit_draws_oldest_expiring_bucket_first(db):
    account_id = await make_account(db)
    older = await ledger.add_bucket(db, account_id, "promo", 20, iso_in(5))
    newer = await ledger.add_bucket(db, account_id, "plan", 100, iso_in(60))

    charged = await ledger.debit_credits(db, account_id, 10, reason="test")

    assert charged[0]["bucket_id"] == older["id"]


async def test_debit_splits_across_buckets_when_one_runs_out(db):
    account_id = await make_account(db)
    older = await ledger.add_bucket(db, account_id, "promo", 15, iso_in(5))
    newer = await ledger.add_bucket(db, account_id, "plan", 100, iso_in(60))

    charged = await ledger.debit_credits(db, account_id, 25, reason="test")

    assert len(charged) == 2
    assert charged[0]["bucket_id"] == older["id"]
    assert charged[0]["amount_debited"] == 15
    assert charged[1]["bucket_id"] == newer["id"]
    assert charged[1]["amount_debited"] == 10


async def test_debit_ignores_expired_buckets(db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "promo", 100, iso_in(-1))  # already expired
    valid = await ledger.add_bucket(db, account_id, "plan", 50, iso_in(30))

    charged = await ledger.debit_credits(db, account_id, 10, reason="test")

    assert charged[0]["bucket_id"] == valid["id"]


async def test_insufficient_credits_raises(db):
    account_id = await make_account(db)
    await ledger.add_bucket(db, account_id, "topup", 10, iso_in(30))

    with pytest.raises(InsufficientCreditsError):
        await ledger.debit_credits(db, account_id, 100, reason="test")
