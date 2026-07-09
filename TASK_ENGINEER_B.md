# Task — Engineer B (Platform & Data Pipeline)

## Part 1 — Fix: the concurrent-debit race condition

`tests/test_ledger_race_condition.py::test_concurrent_debits_never_overdraw_a_bucket`
currently fails. Run it:

```bash
pytest tests/test_ledger_race_condition.py -v
```

Two concurrent usage events debit the same bucket. Individually, each one
sees enough balance to proceed. Together, they shouldn't both succeed if
the bucket can't cover both — but right now, they do.

**Your job:** find the actual race in `app/ledger.py::debit_credits` and fix
it so the bucket is never over-drawn under concurrency, without serializing
all debits globally (i.e., don't just wrap the whole thing in one big lock
that defeats the purpose of having multiple buckets/accounts operate
independently).

**Acceptance criteria:**
- `test_concurrent_debits_never_overdraw_a_bucket` passes.
- All of `tests/test_ledger_basics.py` still passes.
- Two debits against *different* accounts should still be able to run
  concurrently without blocking on each other.

## Part 2 — Build: idempotent usage-event ingestion

`tests/test_ingestion_idempotency.py` has two skipped tests. Usage events
can be delivered more than once by whatever's upstream of this API
(at-least-once delivery is normal for event pipelines) — the same
`idempotency_key` arriving twice must not double-debit the account, even
when the debit legitimately spans two buckets.

**Your job:** make `POST /usage-events` idempotent on `idempotency_key`. A
retried event with a key you've already processed should return the
original result without debiting anything a second time.

**Acceptance criteria:**
- Un-skip both tests in `tests/test_ingestion_idempotency.py` — they pass.
- A duplicate request returns the same result as the original (don't just
  silently no-op — the caller still needs a response).
- Your solution should work correctly if two copies of the *same* event
  arrive at nearly the same instant (not just sequentially).

## Things we're deliberately not telling you

Whether to use a DB constraint, an application-level lock, a different
concurrency-control strategy entirely, or something else — that's your
call. We're interested in what you choose and why, not whether you land on
the one "correct" answer.
