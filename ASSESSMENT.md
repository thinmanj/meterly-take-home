# Meterly — Technical Assessment

Welcome. Meterly is a small B2B API usage-credits ledger — customers prepay
for API usage via credits, which are consumed as they use the platform.
It's fictional; nothing here reflects our actual production system.

## The domain, briefly

- An **account** holds credits in one or more **buckets** (`promo`, `plan`,
  `topup`), each with its own expiration date.
- A **usage event** debits credits from an account. Credits are drawn
  **oldest-expiring bucket first**, splitting across buckets when one runs
  out mid-debit.
- Expired buckets are worthless — they must never be counted as spendable.
- An **ops console** lets internal staff see account balances, ledger
  history, and issue manual adjustments.

## Getting your own copy

This repo is a GitHub template. On the repo page, click **Use this
template → Create a new repository**. Make yours private — everything
else about it is up to you. Clone your new repo and work from there.

## Setup

If you don't already have Claude Code installed:

```bash
curl -fsSL https://claude.ai/install.sh | bash    # Mac/Linux/WSL
irm https://claude.ai/install.ps1 | iex           # Windows PowerShell
```

We're sending you an API key to use for this — set it in your shell before
you run `claude` for the first time, not after:

```bash
export ANTHROPIC_API_KEY=<the key we sent you>       # Mac/Linux
$env:ANTHROPIC_API_KEY = "<the key we sent you>"      # Windows PowerShell
```

You'll get a one-time prompt inside Claude Code asking you to approve using
that key — that's expected, just accept it.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest tests/ -v                # see current state: some pass, some fail, some skipped
uvicorn app.main:app --reload   # http://localhost:8000
```

## What you're doing

You'll find your specific assignment in **`TASK_ENGINEER_A.md`** or
**`TASK_ENGINEER_B.md`** — whichever matches the role you're interviewing
for. Each has two parts:

1. **Fix a real bug** in the existing code. There's a test that currently
   fails demonstrating it — your fix should make it pass without breaking
   anything else.
2. **Build a small feature** on top of the existing system. There are
   tests for it already, currently skipped — un-skip them as you implement,
   and they should pass when you're done.

This is designed to take **2–3 hours working with Claude Code** — we expect
it would take substantially longer without an AI coding assistant. Use
Claude Code specifically, not some other AI tool — the review process below
depends on it — the way you'd use it on real work. We're specifically
interested in how you direct and review it, not just the end result.

Please don't switch Claude Code to the **Claude Fable** model for this —
use the default model. If you're not sure what model you're on, run
`/model` inside Claude Code to check.

Beyond that requirement, approach the problem however you'd like — docs,
prior projects, whatever you'd normally reach for on real work is fair
game. Just describe what you used and how in your reflection and PR
description. We're weighing your judgment as much as the result, and we
can only read that correctly if we know the full picture of how you got
there.

## A note on how we'll review this

This repo has a Claude Code hook configured (`.claude/settings.json`) that
automatically saves your session transcript into `.assessment/` as you
work. We're not hiding this — we want to see how you actually collaborate
with an AI coding assistant (how you scope tasks, review its output, catch
mistakes) as much as we care about the final diff. Please don't remove or
disable this hook; doing so will be treated as a red flag in review, not
just a missed technical requirement.

One more thing worth knowing going in: don't open your session by pasting
the task file at Claude Code and asking it to handle Part 1. Run the
failing test, read the code around it, and land on your own idea of what's
actually wrong first — bring the AI in once you have a hypothesis, not
before. We read the transcript from the first message, not just the final
diff, and a session that opens with the bug already fully diagnosed tells
us a lot less about how you think than one that shows you getting there.

## Submitting

1. Do your work in your own copy, on a branch (e.g. `submission`), not
   directly on `main`.
2. Fill in **`REFLECTION.md`** — seven short questions about your bug fix,
   your feature, and how you worked with Claude Code. Budget ~15-20
   minutes; this is part of the assessment, not optional extra credit.
3. Push your branch and open a PR against `main` **within your own repo**.
4. Add **`adammanji`** as a collaborator on your repo so we can review it,
   and let us know the PR is up.
5. Confirm `.assessment/` contains at least one session transcript — if for
   any reason the automatic capture didn't work, run `/export` in Claude
   Code and include that file manually before opening the PR.
6. In the PR description, briefly note anything you'd do differently with
   more time, anything you weren't sure about, and any resources beyond
   Claude Code you drew on and how.

## How we'll evaluate

- Does the bug fix actually fix the underlying problem (not just make the
  specific test pass)?
- Does the new feature meet the acceptance criteria in your task doc?
- Do the existing tests still pass?
- Code clarity and judgment — would we be comfortable merging this?
- How you worked with Claude Code — did you understand what it produced,
  catch anything it got wrong, and make deliberate calls rather than
  accepting output uncritically?

Questions during the assessment window are welcome — reach out rather than
guessing at something ambiguous.

## Troubleshooting

- **Claude Code keeps asking you to log in, or doesn't seem to see the API
  key:** `ANTHROPIC_API_KEY` has to be set in the same shell session before
  you launch `claude`, not after — if you set it in a different terminal
  or after `claude` is already running, it won't pick it up.
- **`pip install -r requirements.txt` fails on a specific package:** make
  sure you're on Python 3.11+ (`python --version`). All dependencies are
  pure-Python or ship prebuilt wheels for Mac/Linux/Windows, so a version
  mismatch is the most likely cause of a build error.
- **`uvicorn app.main:app --reload` says the port is already in use:** something
  else on your machine is using port 8000 — run
  `uvicorn app.main:app --reload --port 8001` instead.
- **Tests fail before you've changed anything:** two tests are *supposed*
  to fail on the unmodified code — that's the bug you're fixing (see your
  task doc). Everything else should pass. If something else is also
  failing, that's a real setup problem — reach out.
- **The `.claude/settings.json` hook doesn't seem to be capturing anything
  on Windows:** the capture script is plain Python (not bash) specifically
  so it runs the same way everywhere, but if you hit an issue, running
  `/export` manually and adding the file to `.assessment/` yourself is a
  completely acceptable fallback — just don't skip it.
