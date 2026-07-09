# Task — Engineer A (Operator & Review Experience)

## Part 1 — Fix: the dashboard balance drift

`tests/test_ops_balance.py::test_dashboard_balance_matches_spendable_balance`
currently fails. Run it:

```bash
pytest tests/test_ops_balance.py -v
```

The ops console shows an account's balance via `app/ops.py::get_dashboard_balance`.
It's supposed to always match what the account can actually spend right
now, and most of the time it does — but sometimes it disagrees with
`ledger.get_spendable_balance`, showing more than the account could
actually draw on. Figure out why the two diverge.

**Your job:** fix `get_dashboard_balance` so it always matches
`ledger.get_spendable_balance`, and update the ops console
(`static/admin.html`) if it needs any changes to reflect this correctly.

**Acceptance criteria:**
- `test_dashboard_balance_matches_spendable_balance` passes.
- All of `tests/test_ledger_basics.py` still passes.
- The ops console UI still loads and displays a balance correctly.

## Part 2 — Build: audited manual adjustments

`tests/test_adjustments.py` has three skipped tests. Ops staff need to be
able to manually credit or debit an account (goodwill credits, correcting a
mistake, etc.) via `POST /accounts/{id}/adjustments` — but right now that
endpoint has no guardrails at all.

**Your job:** add to the adjustment flow:
1. A **mandatory reason** — reject the request if none is given.
2. A durable **audit trail** — who/when/why for every adjustment, readable
   via a new `GET /accounts/{id}/audit-log` endpoint.
3. Protection against the **same adjustment being double-submitted** and
   applied twice (e.g. a UI double-click, or a retried network request).

**Acceptance criteria:**
- Un-skip all three tests in `tests/test_adjustments.py` — they pass.
- A rejected adjustment (missing reason) returns a clear error, not a
  silent failure.
- The ops console (`static/admin.html`) gets a simple form to issue an
  adjustment with a reason field — doesn't need to be polished, just
  functional.

## Things we're deliberately not telling you

Exactly what "double-submitted" protection looks like (an idempotency key
on the request? a short dedup window? something else) is your call — we
want to see the reasoning, not just a specific mechanism.
