"""Pydantic schemas for request validation and safe response serialization."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Auth ---

class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    coins: int
    pro_expiry: datetime | None
    is_pro: bool
    pro_days_remaining: int
    is_admin: bool
    created_at: datetime


# --- Typing ---

class PassageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    text: str


class KeystrokeEvent(BaseModel):
    expected: str = Field(min_length=1, max_length=1)
    actual: str = Field(min_length=1, max_length=1)


class AttemptCreate(BaseModel):
    passage_id: int = Field(gt=0)
    duration_seconds: float = Field(gt=0, le=3600)
    typed_text: str = Field(min_length=1, max_length=5000)
    keystrokes: list[KeystrokeEvent] | None = None


class AttemptOut(BaseModel):
    id: int
    passage_id: int
    passage_title: str
    wpm: float
    accuracy: float
    longest_streak: int
    duration_seconds: float
    mistakes: dict[str, int]
    coins_earned: int
    created_at: datetime


class AttemptSubmitResponse(BaseModel):
    attempt: AttemptOut
    coins_earned: int
    total_coins: int
    is_pro: bool


class MistakeSummaryItem(BaseModel):
    letter: str
    raw_char: str
    count: int


class HistoryResponse(BaseModel):
    attempts: list[AttemptOut]
    top_mistakes: list[MistakeSummaryItem]
    best_wpm: float
    avg_wpm: float
    avg_accuracy: float
    total_attempts: int


# --- Store ---

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    icon: str
    price_coins: int
    stock: int


class StoreViewResponse(BaseModel):
    is_pro: bool
    coins: int
    products: list[ProductOut]


class PurchaseRequest(BaseModel):
    product_id: int = Field(gt=0)


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    product_icon: str
    coins_spent: int
    created_at: datetime


class PurchaseResponse(BaseModel):
    purchase: PurchaseOut
    remaining_coins: int
    updated_stock: int
    message: str


# --- Payments & Pro ---

class PaymentCreate(BaseModel):
    transaction_id: str = Field(min_length=4, max_length=120)
    payer_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=20)

    @field_validator("transaction_id")
    @classmethod
    def normalize_txn_id(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 4:
            raise ValueError("Transaction ID must be at least 4 characters.")
        if " " in cleaned:
            raise ValueError("Transaction ID cannot contain spaces.")
        return cleaned

    @field_validator("payer_name")
    @classmethod
    def clean_payer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Payer name must be at least 2 characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        cleaned = value.strip()
        digits = [ch for ch in cleaned if ch.isdigit()]
        if len(digits) < 10 or len(digits) > 15:
            raise ValueError("Please enter a valid 10-15 digit phone number.")
        return cleaned


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transaction_id: str
    payer_name: str
    phone: str
    amount: int
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None
    submitted_at: datetime
    reviewed_at: datetime | None


class ProInfoResponse(BaseModel):
    price_inr: int
    duration_days: int
    is_pro: bool
    pro_expiry: datetime | None
    pro_days_remaining: int
    payments: list[PaymentOut]


# --- Admin ---

class AdminPaymentOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    user_email: EmailStr
    transaction_id: str
    payer_name: str
    phone: str
    amount: int
    status: Literal["pending", "approved", "rejected"]
    rejection_reason: str | None
    submitted_at: datetime
    reviewed_at: datetime | None
    reviewed_by: int | None


class RejectPaymentRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
