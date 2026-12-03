"""Unit tests for coin reward rules and Pro expiry calculations."""

from datetime import datetime, timedelta

from app.services.coins import (
    calculate_coin_reward,
    calculate_new_pro_expiry,
    is_pro_active,
    remaining_pro_days,
)


def test_coin_reward_requires_active_pro():
    assert calculate_coin_reward(is_pro=False, accuracy=100.0, current_wpm=75.0, previous_wpm=None) == 0
    assert calculate_coin_reward(is_pro=False, accuracy=100.0, current_wpm=80.0, previous_wpm=60.0) == 0


def test_coin_reward_requires_100_accuracy():
    assert calculate_coin_reward(is_pro=True, accuracy=99.9, current_wpm=80.0, previous_wpm=None) == 0
    assert calculate_coin_reward(is_pro=True, accuracy=95.0, current_wpm=90.0, previous_wpm=60.0) == 0


def test_coin_reward_first_100_attempt_awards_10():
    assert calculate_coin_reward(is_pro=True, accuracy=100.0, current_wpm=42.5, previous_wpm=None) == 10


def test_coin_reward_subsequent_higher_wpm():
    # Delta = 10 -> 10 * 2 = 20
    assert calculate_coin_reward(is_pro=True, accuracy=100.0, current_wpm=60.0, previous_wpm=50.0) == 20
    # Small improvement Delta = 1 -> max(5, round(2)) = 5
    assert calculate_coin_reward(is_pro=True, accuracy=100.0, current_wpm=51.0, previous_wpm=50.0) == 5
    # Equal or lower WPM -> 0 coins
    assert calculate_coin_reward(is_pro=True, accuracy=100.0, current_wpm=50.0, previous_wpm=50.0) == 0
    assert calculate_coin_reward(is_pro=True, accuracy=100.0, current_wpm=45.0, previous_wpm=50.0) == 0


def test_pro_expiry_active_and_extension():
    now = datetime(2026, 6, 1, 12, 0, 0)
    assert is_pro_active(None, now=now) is False
    assert is_pro_active(now - timedelta(seconds=1), now=now) is False
    assert is_pro_active(now, now=now) is False
    assert is_pro_active(now + timedelta(days=5), now=now) is True
    assert remaining_pro_days(now + timedelta(days=5), now=now) == 5

    # Fresh Pro activation from expired/None starts from now + 30 days
    fresh_expiry = calculate_new_pro_expiry(None, days=30, now=now)
    assert fresh_expiry == now + timedelta(days=30)

    expired = now - timedelta(days=3)
    renewed_from_expired = calculate_new_pro_expiry(expired, days=30, now=now)
    assert renewed_from_expired == now + timedelta(days=30)

    # Extending an already-active Pro adds 30 days onto current pro_expiry
    existing_active = now + timedelta(days=10)
    extended = calculate_new_pro_expiry(existing_active, days=30, now=now)
    assert extended == existing_active + timedelta(days=30)
