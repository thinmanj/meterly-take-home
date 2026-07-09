"""Pydantic request/response schemas for the Meterly API."""
from pydantic import BaseModel


class CreateAccountRequest(BaseModel):
    name: str


class AccountResponse(BaseModel):
    id: str
    name: str


class CreateBucketRequest(BaseModel):
    bucket_type: str
    amount: float
    expires_at: str  # ISO 8601


class BucketResponse(BaseModel):
    id: str
    account_id: str
    bucket_type: str
    amount: float
    expires_at: str


class UsageEventRequest(BaseModel):
    account_id: str
    credits_requested: float
    idempotency_key: str


class UsageEventResponse(BaseModel):
    account_id: str
    credits_debited: float
    buckets_charged: list[dict]


class AdjustmentRequest(BaseModel):
    delta: float
    reason: str | None = None


class AdjustmentResponse(BaseModel):
    id: str
    account_id: str
    delta: float
    reason: str | None


class BalanceResponse(BaseModel):
    account_id: str
    balance: float


class InsufficientCreditsError(Exception):
    pass
