from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import CartItem, Product, User
from app.schemas import CartAdd, CartOut, CartUpdate
from app.services.serializers import cart_out

router = APIRouter(prefix="/api/cart", tags=["cart"])


def find_item(db: Session, user: User, product_id: int) -> CartItem | None:
    return db.scalar(
        select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id)
    )


@router.get("", response_model=CartOut)
def view_cart(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return cart_out(db, user)


@router.post("/items", response_model=CartOut)
def add_to_cart(payload: CartAdd, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    product = db.get(Product, payload.product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=404, detail="Product not found")

    item = find_item(db, user, product.id)
    new_quantity = payload.quantity + (item.quantity if item else 0)
    if new_quantity > product.stock:
        raise HTTPException(status_code=409, detail=f"Only {product.stock} in stock")

    if item:
        item.quantity = new_quantity
    else:
        db.add(CartItem(user_id=user.id, product_id=product.id, quantity=new_quantity))
    db.commit()
    return cart_out(db, user)


@router.patch("/items/{product_id}", response_model=CartOut)
def set_quantity(product_id: int, payload: CartUpdate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    item = find_item(db, user, product_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not in cart")
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=404, detail="Product not found")
    if payload.quantity > product.stock:
        raise HTTPException(status_code=409, detail=f"Only {product.stock} in stock")
    item.quantity = payload.quantity
    db.commit()
    return cart_out(db, user)


@router.delete("/items/{product_id}", response_model=CartOut)
def remove_from_cart(product_id: int, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    item = find_item(db, user, product_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not in cart")
    db.delete(item)
    db.commit()
    return cart_out(db, user)


@router.delete("", response_model=CartOut)
def clear_cart(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return cart_out(db, user)
