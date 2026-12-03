"""Typing coach endpoints: passages, attempts, history, and mistake aggregation."""

from __future__ import annotations

import json
import random

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Attempt, Passage, User
from app.schemas import (
    AttemptCreate,
    AttemptOut,
    AttemptSubmitResponse,
    HistoryResponse,
    MistakeSummaryItem,
    PassageOut,
)
from app.services.coins import calculate_coin_reward, is_pro_active
from app.services.metrics import aggregate_top_mistakes, evaluate_attempt

router = APIRouter(prefix="/api/typing", tags=["typing"])


def _serialize_attempt(attempt: Attempt, passage_title: str) -> AttemptOut:
    try:
        mistakes = json.loads(attempt.mistakes_json or "{}")
    except json.JSONDecodeError:
        mistakes = {}
    return AttemptOut(
        id=attempt.id,
        passage_id=attempt.passage_id,
        passage_title=passage_title,
        wpm=attempt.wpm,
        accuracy=attempt.accuracy,
        longest_streak=attempt.longest_streak,
        duration_seconds=attempt.duration_seconds,
        mistakes=mistakes,
        coins_earned=attempt.coins_earned,
        created_at=attempt.created_at,
    )


@router.get("/passages", response_model=list[PassageOut])
def list_passages(db: Session = Depends(get_db)) -> list[PassageOut]:
    """Return all available typing passages."""
    return db.query(Passage).order_by(Passage.id.asc()).all()


@router.get("/passages/random", response_model=PassageOut)
def get_random_passage(
    exclude_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> PassageOut:
    """Return a random passage, avoiding exclude_id when alternatives exist."""
    passages = db.query(Passage).all()
    if not passages:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No typing passages available.",
        )
    candidates = [p for p in passages if p.id != exclude_id] or passages
    return random.choice(candidates)


@router.post("/attempts", response_model=AttemptSubmitResponse, status_code=status.HTTP_201_CREATED)
def submit_attempt(
    payload: AttemptCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttemptSubmitResponse:
    """Evaluate and save a completed typing attempt, awarding Pro coins when eligible."""
    passage = db.query(Passage).filter(Passage.id == payload.passage_id).first()
    if passage is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Typing passage not found.",
        )

    keystroke_dicts = (
        [{"expected": k.expected, "actual": k.actual} for k in payload.keystrokes]
        if payload.keystrokes
        else None
    )
    metrics = evaluate_attempt(
        expected_text=passage.text,
        typed_text=payload.typed_text,
        duration_seconds=payload.duration_seconds,
        keystrokes=keystroke_dicts,
    )

    previous_attempt = (
        db.query(Attempt)
        .filter(Attempt.user_id == user.id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .first()
    )
    previous_wpm = previous_attempt.wpm if previous_attempt else None
    active_pro = is_pro_active(user.pro_expiry)

    coins_earned = calculate_coin_reward(
        is_pro=active_pro,
        accuracy=metrics["accuracy"],
        current_wpm=metrics["wpm"],
        previous_wpm=previous_wpm,
    )

    attempt = Attempt(
        user_id=user.id,
        passage_id=passage.id,
        wpm=metrics["wpm"],
        accuracy=metrics["accuracy"],
        longest_streak=metrics["longest_streak"],
        duration_seconds=round(payload.duration_seconds, 2),
        mistakes_json=json.dumps(metrics["mistakes"]),
        coins_earned=coins_earned,
    )
    db.add(attempt)
    if coins_earned > 0:
        user.coins += coins_earned
    db.commit()
    db.refresh(attempt)
    db.refresh(user)

    return AttemptSubmitResponse(
        attempt=_serialize_attempt(attempt, passage.title),
        coins_earned=coins_earned,
        total_coins=user.coins,
        is_pro=active_pro,
    )


@router.get("/history", response_model=HistoryResponse)
def get_history(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HistoryResponse:
    """Return past typing attempts and top aggregated mistyped letters for the logged-in user."""
    rows = (
        db.query(Attempt, Passage.title)
        .join(Passage, Attempt.passage_id == Passage.id)
        .filter(Attempt.user_id == user.id)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .all()
    )

    attempts_out = [_serialize_attempt(attempt, title) for attempt, title in rows]
    raw_mistakes = [attempt.mistakes_json for attempt, _ in rows]
    top_mistakes = [
        MistakeSummaryItem(**item)
        for item in aggregate_top_mistakes(raw_mistakes, limit=5)
    ]

    total_attempts = len(attempts_out)
    best_wpm = max((a.wpm for a in attempts_out), default=0.0)
    avg_wpm = round(sum(a.wpm for a in attempts_out) / total_attempts, 2) if total_attempts else 0.0
    avg_accuracy = (
        round(sum(a.accuracy for a in attempts_out) / total_attempts, 2)
        if total_attempts
        else 0.0
    )

    return HistoryResponse(
        attempts=attempts_out,
        top_mistakes=top_mistakes,
        best_wpm=best_wpm,
        avg_wpm=avg_wpm,
        avg_accuracy=avg_accuracy,
        total_attempts=total_attempts,
    )
