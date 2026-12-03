"""Integration tests for authentication, password protection, and admin-only guards."""


def test_signup_login_logout_and_no_password_hash_leak(client):
    signup_res = client.post(
        "/api/auth/signup",
        json={"name": "Alice", "email": "alice@example.com", "password": "secret123"},
    )
    assert signup_res.status_code == 201
    user_data = signup_res.json()
    assert user_data["email"] == "alice@example.com"
    assert user_data["is_admin"] is False
    assert "password_hash" not in user_data

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "alice@example.com"

    logout_res = client.post("/api/auth/logout")
    assert logout_res.status_code == 200

    assert client.get("/api/auth/me").status_code == 401

    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "secret123"},
    )
    assert login_res.status_code == 200
    assert "password_hash" not in login_res.json()


def test_admin_routes_return_403_for_normal_users(client, admin_user):
    # Unauthenticated blocked with 401
    assert client.get("/api/admin/payments").status_code == 401
    assert client.get("/admin").status_code == 401

    # Sign up normal user
    res = client.post(
        "/api/auth/signup",
        json={"name": "Normal User", "email": "user@example.com", "password": "password123"},
    )
    assert res.status_code == 201

    # Normal user receives 403 on all admin routes
    assert client.get("/admin").status_code == 403
    assert client.get("/api/admin/payments").status_code == 403
    assert client.post("/api/admin/payments/1/approve").status_code == 403
    assert client.post("/api/admin/payments/1/reject", json={"reason": "test"}).status_code == 403

    # Admin user can access admin routes
    admin_login = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    assert client.get("/admin").status_code == 200
    assert client.get("/api/admin/payments").status_code == 200
