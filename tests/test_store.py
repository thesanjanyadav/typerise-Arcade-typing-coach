"""Integration tests for Pro-only Merch Store purchase rules."""

from datetime import timedelta

from app.models import Product, User
from app.services.coins import current_utc


def test_store_blocks_non_pro_users(client):
    client.post(
        "/api/auth/signup",
        json={"name": "FreeUser", "email": "free@example.com", "password": "password123"},
    )
    catalog = client.get("/api/store/products").json()
    assert catalog["is_pro"] is False
    assert len(catalog["products"]) == 6

    first_product_id = catalog["products"][0]["id"]
    buy = client.post("/api/store/purchase", json={"product_id": first_product_id})
    assert buy.status_code == 403


def test_store_purchase_insufficient_coins_out_of_stock_and_success(client, db_session):
    signup = client.post(
        "/api/auth/signup",
        json={"name": "ProBuyer", "email": "probuyer@example.com", "password": "password123"},
    )
    user_id = signup.json()["id"]

    # Activate Pro with 25 coins
    user = db_session.query(User).filter(User.id == user_id).first()
    user.pro_expiry = current_utc() + timedelta(days=30)
    user.coins = 25
    db_session.commit()

    hoodie = db_session.query(Product).filter(Product.name == "Hoodie").first()
    pen = db_session.query(Product).filter(Product.name == "Pen").first()
    pencil = db_session.query(Product).filter(Product.name == "Pencil").first()

    # Insufficient coins for Hoodie (300 coins)
    too_poor = client.post("/api/store/purchase", json={"product_id": hoodie.id})
    assert too_poor.status_code == 400
    assert "Insufficient coins" in too_poor.json()["detail"]

    # Out of stock check on Pencil
    pencil.stock = 0
    db_session.commit()
    no_stock = client.post("/api/store/purchase", json={"product_id": pencil.id})
    assert no_stock.status_code == 400
    assert "out of stock" in no_stock.json()["detail"]

    # Successful purchase of Pen (20 coins)
    initial_pen_stock = pen.stock
    ok = client.post("/api/store/purchase", json={"product_id": pen.id})
    assert ok.status_code == 201
    data = ok.json()
    assert data["remaining_coins"] == 5
    assert data["updated_stock"] == initial_pen_stock - 1

    orders = client.get("/api/store/orders").json()
    assert len(orders) == 1
    assert orders[0]["product_name"] == "Pen"
    assert orders[0]["coins_spent"] == 20
