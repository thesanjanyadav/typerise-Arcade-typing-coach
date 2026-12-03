"""Pro subscription and manual UPI payment submission endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import Payment, User
from app.schemas import PaymentCreate, PaymentOut, ProInfoResponse
from app.services.coins import is_pro_active, remaining_pro_days

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.get("/config")
def get_pro_pricing() -> dict[str, int]:
    """Return public Pro subscription pricing and duration configuration."""
    return {
        "price_inr": settings.pro_price_inr,
        "duration_days": settings.pro_duration_days,
    }


@router.get("/my", response_model=ProInfoResponse)
def get_my_payments(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProInfoResponse:
    """Return the user's Pro status and submitted UPI payment history."""
    payments = (
        db.query(Payment)
        .filter(Payment.user_id == user.id)
        .order_by(Payment.submitted_at.desc(), Payment.id.desc())
        .all()
    )
    return ProInfoResponse(
        price_inr=settings.pro_price_inr,
        duration_days=settings.pro_duration_days,
        is_pro=is_pro_active(user.pro_expiry),
        pro_expiry=user.pro_expiry,
        pro_days_remaining=remaining_pro_days(user.pro_expiry),
        payments=[PaymentOut.model_validate(p) for p in payments],
    )


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def submit_payment(
    payload: PaymentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentOut:
    """Submit a manual UPI transaction ID for admin verification."""
    existing = (
        db.query(Payment)
        .filter(func.lower(Payment.transaction_id) == payload.transaction_id.lower())
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This UPI transaction ID has already been submitted. Please verify your UTR/reference ID.",
        )

    payment = Payment(
        user_id=user.id,
        transaction_id=payload.transaction_id,
        payer_name=payload.payer_name,
        phone=payload.phone,
        amount=settings.pro_price_inr,
        status="pending",
    )
    db.add(payment)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This UPI transaction ID has already been submitted. Please verify your UTR/reference ID.",
        ) from None

    db.refresh(payment)
    return PaymentOut.model_validate(payment)
