"""Integration tests for manual UPI payment submission and atomic admin approval/rejection."""

from app.models import User


def test_duplicate_transaction_id_rejected(client):
    client.post(
        "/api/auth/signup",
        json={"name": "Bob", "email": "bob@example.com", "password": "password123"},
    )

    first = client.post(
        "/api/payments",
        json={
            "transaction_id": "UPI123456789",
            "payer_name": "Bob Builder",
            "phone": "9876543210",
        },
    )
    assert first.status_code == 201
    assert first.json()["status"] == "pending"

    dup = client.post(
        "/api/payments",
        json={
            "transaction_id": "upi123456789",
            "payer_name": "Bob Builder",
            "phone": "9876543210",
        },
    )
    assert dup.status_code == 409
    assert "already been submitted" in dup.json()["detail"]


def test_admin_approve_grants_30_days_pro_and_prevents_double_review(client, db_session, admin_user):
    signup = client.post(
        "/api/auth/signup",
        json={"name": "Charlie", "email": "charlie@example.com", "password": "password123"},
    )
    user_id = signup.json()["id"]

    pay_res = client.post(
        "/api/payments",
        json={
            "transaction_id": "TXN99887766",
            "payer_name": "Charlie",
            "phone": "9988776655",
        },
    )
    assert pay_res.status_code == 201
    payment_id = pay_res.json()["id"]

    # Log in as admin
    admin_login = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200

    approve_res = client.post(f"/api/admin/payments/{payment_id}/approve")
    assert approve_res.status_code == 200
    body = approve_res.json()
    assert body["status"] == "approved"
    assert body["reviewed_by"] == admin_user.id

    # Second approve or reject on same payment must fail cleanly (409)
    second_approve = client.post(f"/api/admin/payments/{payment_id}/approve")
    assert second_approve.status_code == 409
    reject_after_approve = client.post(
        f"/api/admin/payments/{payment_id}/reject", json={"reason": "late"}
    )
    assert reject_after_approve.status_code == 409

    # Verify user now has active Pro
    db_user = db_session.query(User).filter(User.id == user_id).first()
    db_session.refresh(db_user)
    assert db_user.pro_expiry is not None


def test_admin_reject_records_reason(client, admin_user):
    client.post(
        "/api/auth/signup",
        json={"name": "Dana", "email": "dana@example.com", "password": "password123"},
    )
    pay_res = client.post(
        "/api/payments",
        json={
            "transaction_id": "TXN_BAD_001",
            "payer_name": "Dana",
            "phone": "9123456789",
        },
    )
    payment_id = pay_res.json()["id"]

    admin_login = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    rej = client.post(
        f"/api/admin/payments/{payment_id}/reject",
        json={"reason": "UTR not matched"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"
    assert rej.json()["rejection_reason"] == "UTR not matched"
