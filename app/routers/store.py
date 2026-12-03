"""Merch store endpoints (Pro-only purchases and order history)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_current_user_optional, require_pro_user
from app.database import get_db
from app.models import Product, Purchase, User
from app.schemas import (
    ProductOut,
    PurchaseOut,
    PurchaseRequest,
    PurchaseResponse,
    StoreViewResponse,
)
from app.services.coins import is_pro_active

router = APIRouter(prefix="/api/store", tags=["store"])


@router.get("/products", response_model=StoreViewResponse)
def list_products(
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> StoreViewResponse:
    """List store products with the current user's Pro and coin status."""
    products = db.query(Product).order_by(Product.price_coins.asc(), Product.id.asc()).all()
    active_pro = is_pro_active(user.pro_expiry) if user else False
    return StoreViewResponse(
        is_pro=active_pro,
        coins=user.coins if user else 0,
        products=[ProductOut.model_validate(p) for p in products],
    )


@router.post("/purchase", response_model=PurchaseResponse, status_code=status.HTTP_201_CREATED)
def purchase_product(
    payload: PurchaseRequest,
    user: User = Depends(require_pro_user),
    db: Session = Depends(get_db),
) -> PurchaseResponse:
    """Atomically deduct coins, decrement stock, and record a merch purchase for a Pro user."""
    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )

    if product.stock <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{product.name} is currently out of stock.",
        )

    if user.coins < product.price_coins:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient coins. {product.name} costs {product.price_coins} coins, "
                f"but you have {user.coins}."
            ),
        )

    stock_stmt = (
        update(Product)
        .where(Product.id == product.id, Product.stock >= 1)
        .values(stock=Product.stock - 1)
    )
    stock_res = db.execute(stock_stmt)
    if stock_res.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{product.name} is currently out of stock.",
        )

    coin_stmt = (
        update(User)
        .where(User.id == user.id, User.coins >= product.price_coins)
        .values(coins=User.coins - product.price_coins)
    )
    coin_res = db.execute(coin_stmt)
    if coin_res.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Insufficient coins for this purchase.",
        )

    purchase = Purchase(
        user_id=user.id,
        product_id=product.id,
        product_name=product.name,
        product_icon=product.icon,
        coins_spent=product.price_coins,
    )
    db.add(purchase)
    db.commit()
    db.refresh(purchase)
    db.refresh(user)
    db.refresh(product)

    return PurchaseResponse(
        purchase=PurchaseOut.model_validate(purchase),
        remaining_coins=user.coins,
        updated_stock=product.stock,
        message=f"Ordered {product.name} for {product.price_coins} coins!",
    )


@router.get("/orders", response_model=list[PurchaseOut])
def list_my_orders(
    user: User = Depends(require_pro_user),
    db: Session = Depends(get_db),
) -> list[PurchaseOut]:
    """Return past merch orders for the logged-in Pro user."""
    orders = (
        db.query(Purchase)
        .filter(Purchase.user_id == user.id)
        .order_by(Purchase.created_at.desc(), Purchase.id.desc())
        .all()
    )
    return [PurchaseOut.model_validate(order) for order in orders]
