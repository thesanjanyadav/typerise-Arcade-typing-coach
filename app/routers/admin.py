"""Admin-only endpoints for reviewing manual UPI payments."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.auth import require_admin_user
from app.config import settings
from app.database import get_db
from app.models import Payment, User
from app.schemas import AdminPaymentOut, RejectPaymentRequest
from app.services.coins import calculate_new_pro_expiry, current_utc

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _serialize_admin_payment(payment: Payment) -> AdminPaymentOut:
    return AdminPaymentOut(
        id=payment.id,
        user_id=payment.user_id,
        user_name=payment.user.name,
        user_email=payment.user.email,
        transaction_id=payment.transaction_id,
        payer_name=payment.payer_name,
        phone=payment.phone,
        amount=payment.amount,
        status=payment.status,
        rejection_reason=payment.rejection_reason,
        submitted_at=payment.submitted_at,
        reviewed_at=payment.reviewed_at,
        reviewed_by=payment.reviewed_by,
    )


@router.get("/payments", response_model=list[AdminPaymentOut])
def list_payments(
    status_filter: Literal["all", "pending", "approved", "rejected"] = Query(default="all"),
    _admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> list[AdminPaymentOut]:
    """List UPI payments for admin review, optionally filtered by status."""
    query = db.query(Payment).options(joinedload(Payment.user))
    if status_filter != "all":
        query = query.filter(Payment.status == status_filter)
    payments = query.order_by(Payment.submitted_at.desc(), Payment.id.desc()).all()
    return [_serialize_admin_payment(p) for p in payments]


@router.post("/payments/{payment_id}/approve", response_model=AdminPaymentOut)
def approve_payment(
    payment_id: int,
    admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> AdminPaymentOut:
    """Atomically approve a pending payment and extend the user's Pro subscription by 30 days."""
    now = current_utc()
    stmt = (
        update(Payment)
        .where(Payment.id == payment_id, Payment.status == "pending")
        .values(status="approved", reviewed_at=now, reviewed_by=admin.id)
    )
    result = db.execute(stmt)
    if result.rowcount != 1:
        db.rollback()
        existing = db.query(Payment).filter(Payment.id == payment_id).first()
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Payment has already been {existing.status}.",
        )

    payment = (
        db.query(Payment)
        .options(joinedload(Payment.user))
        .filter(Payment.id == payment_id)
        .first()
    )
    assert payment is not None
    payment.user.pro_expiry = calculate_new_pro_expiry(
        payment.user.pro_expiry,
        days=settings.pro_duration_days,
        now=now,
    )
    db.commit()
    db.refresh(payment)
    db.refresh(payment.user)
    return _serialize_admin_payment(payment)


@router.post("/payments/{payment_id}/reject", response_model=AdminPaymentOut)
def reject_payment(
    payment_id: int,
    payload: RejectPaymentRequest | None = None,
    admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> AdminPaymentOut:
    """Atomically reject a pending payment with an optional reason."""
    now = current_utc()
    reason = payload.reason if payload else None
    stmt = (
        update(Payment)
        .where(Payment.id == payment_id, Payment.status == "pending")
        .values(
            status="rejected",
            rejection_reason=reason,
            reviewed_at=now,
            reviewed_by=admin.id,
        )
    )
    result = db.execute(stmt)
    if result.rowcount != 1:
        db.rollback()
        existing = db.query(Payment).filter(Payment.id == payment_id).first()
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Payment has already been {existing.status}.",
        )

    db.commit()
    payment = (
        db.query(Payment)
        .options(joinedload(Payment.user))
        .filter(Payment.id == payment_id)
        .first()
    )
    assert payment is not None
    return _serialize_admin_payment(payment)
