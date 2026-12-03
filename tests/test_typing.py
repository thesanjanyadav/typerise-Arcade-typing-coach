"""Integration tests for typing attempts, Pro coin rewards, and mistake history."""

from datetime import timedelta

from app.models import Passage, User
from app.services.coins import current_utc


def test_typing_attempt_history_and_pro_coins(client, db_session):
    signup = client.post(
        "/api/auth/signup",
        json={"name": "Typist", "email": "typist@example.com", "password": "password123"},
    )
    user_id = signup.json()["id"]

    # Activate Pro so spotless runs earn coins
    user = db_session.query(User).filter(User.id == user_id).first()
    user.pro_expiry = current_utc() + timedelta(days=30)
    db_session.commit()

    passage = db_session.query(Passage).first()

    # First 100% accuracy attempt -> 10 coins
    first = client.post(
        "/api/typing/attempts",
        json={
            "passage_id": passage.id,
            "duration_seconds": 60.0,
            "typed_text": passage.text,
        },
    )
    assert first.status_code == 201
    assert first.json()["coins_earned"] == 10
    assert first.json()["total_coins"] == 10

    # Second 100% accuracy attempt with faster time (30s -> double WPM) -> earns bonus coins
    second = client.post(
        "/api/typing/attempts",
        json={
            "passage_id": passage.id,
            "duration_seconds": 30.0,
            "typed_text": passage.text,
        },
    )
    assert second.status_code == 201
    assert second.json()["coins_earned"] >= 5
    assert second.json()["total_coins"] == 10 + second.json()["coins_earned"]

    # Third attempt with a mistake -> 0 coins, mistake recorded in history
    wrong_text = "X" + passage.text[1:]
    third = client.post(
        "/api/typing/attempts",
        json={
            "passage_id": passage.id,
            "duration_seconds": 40.0,
            "typed_text": wrong_text,
        },
    )
    assert third.status_code == 201
    assert third.json()["coins_earned"] == 0

    history = client.get("/api/typing/history").json()
    assert history["total_attempts"] == 3
    assert len(history["top_mistakes"]) == 1
    assert history["top_mistakes"][0]["count"] == 1
