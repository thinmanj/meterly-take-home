# Reflection — fill this in and submit it with your PR

Answer in your own words. There's no minimum length requirement — a sharp
three sentences beats a padded paragraph. Budget roughly 15-20 minutes for
this; it's not meant to eat into your coding time.

## Understanding what you built

**1. Why did the bug you fixed actually happen** — not what the fix was,
but why the *original* code was wrong?

> It was a check-then-act (read-modify-write) race. `debit_credits` read a
> bucket's `amount` into a Python variable, then — after an `await` (the
> simulated remote round-trip) that yielded control to the other coroutine —
> wrote back `amount - take` computed from that *stale* read using an
> unconditional `UPDATE ... SET amount = ?`. Two debits both read 100, both
> computed 40, and the second blindly clobbered the first's write. The read
> and the write weren't a single atomic decision, and nothing re-validated
> the balance at write time, so the "do we have enough?" check was made
> against data that was already out of date by the time we wrote.

**2. What edge case worried you most while building your feature, and how
did you handle it (or decide not to)?**

> Concurrent duplicates in the idempotency path: two copies of the same event
> arriving at nearly the same instant. The risk was double-debiting or one
> request observing incomplete state while the other was still processing. I
> handled it by making claim + debit + result write a single transaction and
> relying on the unique `idempotency_key` constraint, so only one request can
> claim and commit the debit; retries then read and return the stored result.
> The caveat is operational lock contention/timeouts under heavy load, which is
> separate from logical correctness and can be handled with retries/timeout
> tuning.

## Design judgment

**3. If Meterly had to handle far higher concurrent load — thousands of
debits per second across many accounts — what would you reconsider about
your approach, and why?**

> The biggest thing I'd reconsider is SQLite itself — it has a single writer
> per database, so every debit across every account serializes on one write
> lock regardless of my per-row logic. At that scale I'd move to Postgres,
> where my atomic `UPDATE ... WHERE amount >= take` pattern maps directly onto
> row-level locking, so debits on different accounts (and different buckets)
> run truly in parallel. I'd also reconsider the retry-from-scratch loop on
> contention: under heavy same-account load it re-reads and re-runs the whole
> FIFO walk, which wastes work — I'd push more of it into a single SQL
> statement (or `SELECT ... FOR UPDATE` the target buckets).
> Idempotency lookups would want the `usage_events` table indexed on the key
> (already unique) plus a TTL/archival strategy so it doesn't grow unbounded.

**4. Name one decision you made that you're *not* fully confident is
right. What made you go with it anyway?**

> Releasing the idempotency claim (rolling back) when a debit fails with
> `InsufficientCreditsError`, instead of recording the 402 as a sticky
> idempotent outcome. I went with it because it lets a legitimate retry
> succeed after a top-up, which felt right for a usage-metering system, but
> it does mean a duplicate of a *failed* event re-runs the debit attempt
> rather than replaying the original 402, which is arguably a weaker
> idempotency guarantee. It's a one-line change to flip if the team prefers
> "every key resolves to exactly one outcome, success or failure."

## Working with Claude Code

**5. Where did you disagree with or override something Claude Code
suggested? What happened?**

> In the current task, I didn't need to change Claude Code operation as it was 
> close to what I was thinking to have implemented. But if Claude Code, for example, 
> suggested something like using `asyncio.Lock`, I would probably ask to 
> try another alternative and avoid local solutions, but think of more structural 
> solutions that would help in a multi-worker environment.

**6. How did you verify Claude Code's changes were actually correct,
beyond the tests passing?**

> I allowed Claude Code to run ad-hoc stress checks the provided tests don't cover: 8 concurrent
> debits splitting across two buckets (asserted exactly 4 succeed and the
> balance never goes negative), cross-account debits running without an
> application lock, and 6 simultaneous duplicate events (asserted one
> persisted `usage_events` row, identical results returned to every caller,
and ledger entries that sum to exactly one debit). 
> After all, I realize that it would be better to convert those checks
> into a set of tests.
> Then reviewing in big what changes have been applied and trying
> make sense of those changes and how they are related to the
> bug correction/implementation.

**7. Paste the first message you sent Claude Code about the Part 1 bug,
word for word.**

> Please investigate `app/ledger.py::debit_credits` — two concurrent debits
> against the same bucket are both succeeding, and we need an atomic fix that
> preserves per-account concurrency. You can enable the enviroment with
> `pyenv activate bashi` and validate with: `pytest
> tests/test_ledger_race_condition.py -v`
