"""Meterly — a small B2B API usage-credits ledger. See ASSESSMENT.md."""
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db as db_module
from app import ledger, ops
from app.models import (
    AccountResponse,
    AdjustmentRequest,
    AdjustmentResponse,
    BalanceResponse,
    BucketResponse,
    CreateAccountRequest,
    CreateBucketRequest,
    InsufficientCreditsError,
    UsageEventRequest,
    UsageEventResponse,
)

app = FastAPI(title="Meterly")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.on_event("startup")
async def on_startup():
    await db_module.init_db()


@app.get("/")
async def index():
    return FileResponse("static/admin.html")


@app.post("/accounts", response_model=AccountResponse)
async def create_account(req: CreateAccountRequest):
    conn = await db_module.get_db()
    try:
        account_id = str(uuid.uuid4())
        await conn.execute("INSERT INTO accounts (id, name) VALUES (?, ?)", (account_id, req.name))
        await conn.commit()
        return AccountResponse(id=account_id, name=req.name)
    finally:
        await conn.close()


@app.post("/accounts/{account_id}/buckets", response_model=BucketResponse)
async def add_bucket(account_id: str, req: CreateBucketRequest):
    conn = await db_module.get_db()
    try:
        bucket = await ledger.add_bucket(conn, account_id, req.bucket_type, req.amount, req.expires_at)
        return BucketResponse(**bucket)
    finally:
        await conn.close()


@app.get("/accounts/{account_id}/balance", response_model=BalanceResponse)
async def get_balance(account_id: str):
    conn = await db_module.get_db()
    try:
        balance = await ops.get_dashboard_balance(conn, account_id)
        return BalanceResponse(account_id=account_id, balance=balance)
    finally:
        await conn.close()


@app.get("/accounts/{account_id}/ledger")
async def get_ledger(account_id: str):
    conn = await db_module.get_db()
    try:
        return await ops.get_ledger_history(conn, account_id)
    finally:
        await conn.close()


@app.post("/usage-events", response_model=UsageEventResponse)
async def ingest_usage_event(req: UsageEventRequest):
    """
    Ingest a usage event and debit the account for the requested credits.

    NOTE: callers may retry a usage event (at-least-once delivery), so the
    same idempotency_key can arrive more than once. See TASK_ENGINEER_B.md.
    """
    conn = await db_module.get_db()
    try:
        event_id = str(uuid.uuid4())
        await conn.execute(
            """
            INSERT INTO usage_events (id, account_id, credits_requested, idempotency_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            """,
            (event_id, req.account_id, req.credits_requested, req.idempotency_key),
        )
        await conn.commit()

        try:
            charged = await ledger.debit_credits(
                conn, req.account_id, req.credits_requested, reason=f"usage_event:{event_id}"
            )
        except InsufficientCreditsError as exc:
            raise HTTPException(status_code=402, detail=str(exc))

        return UsageEventResponse(
            account_id=req.account_id, credits_debited=req.credits_requested, buckets_charged=charged
        )
    finally:
        await conn.close()


@app.post("/accounts/{account_id}/adjustments", response_model=AdjustmentResponse)
async def create_adjustment(account_id: str, req: AdjustmentRequest):
    """
    Ops-issued manual credit/debit adjustment.

    NOTE: this currently has no audit requirement and no double-submission
    guard. See TASK_ENGINEER_A.md.
    """
    conn = await db_module.get_db()
    try:
        adjustment = await ops.create_adjustment(conn, account_id, req.delta, req.reason)
        return AdjustmentResponse(**adjustment)
    finally:
        await conn.close()
