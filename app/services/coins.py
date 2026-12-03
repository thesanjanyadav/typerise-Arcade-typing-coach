"""Coin reward and Pro subscription expiry logic."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone


def _to_naive_utc(dt: datetime | None) -> datetime | None:
    """Normalize datetimes to naive UTC for consistent comparison with SQLite values."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def current_utc() -> datetime:
    """Return current UTC time as a naive datetime."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def is_pro_active(pro_expiry: datetime | None, now: datetime | None = None) -> bool:
    """Return True when the user's Pro expiry timestamp is strictly in the future."""
    expiry = _to_naive_utc(pro_expiry)
    if expiry is None:
        return False
    ref_now = _to_naive_utc(now) or current_utc()
    return expiry > ref_now


def remaining_pro_days(pro_expiry: datetime | None, now: datetime | None = None) -> int:
    """Return remaining whole days (rounded up) if Pro is active, else 0."""
    expiry = _to_naive_utc(pro_expiry)
    ref_now = _to_naive_utc(now) or current_utc()
    if expiry is None or expiry <= ref_now:
        return 0
    seconds = (expiry - ref_now).total_seconds()
    return max(1, math.ceil(seconds / 86400))


def calculate_new_pro_expiry(
    current_expiry: datetime | None,
    days: int = 30,
    now: datetime | None = None,
) -> datetime:
    """Compute new Pro expiry as max(now, current_expiry) + days."""
    ref_now = _to_naive_utc(now) or current_utc()
    expiry = _to_naive_utc(current_expiry)
    base = max(ref_now, expiry) if expiry is not None else ref_now
    return base + timedelta(days=days)


def calculate_coin_reward(
    is_pro: bool,
    accuracy: float,
    current_wpm: float,
    previous_wpm: float | None,
) -> int:
    """Compute coins earned for a typing attempt.

    Rules:
    - Coins are earned only with an active Pro subscription.
    - Requires accuracy == 100%.
    - First attempt with 100% accuracy (no previous attempt) awards 10 coins.
    - Subsequent attempts with 100% accuracy and current_wpm > previous_wpm award
      max(5, round((current_wpm - previous_wpm) * 2)).
    """
    if not is_pro:
        return 0
    if round(accuracy, 2) < 100.0:
        return 0
    if previous_wpm is None:
        return 10
    if current_wpm > previous_wpm:
        return max(5, round((current_wpm - previous_wpm) * 2))
    return 0
