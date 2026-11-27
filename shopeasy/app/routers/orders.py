from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.models import CartItem, Order, OrderItem, Product, User
from app.schemas import OrderOut
from app.services.serializers import order_out

router = APIRouter(prefix="/api/orders", tags=["orders"])


def get_own_order(db: Session, order_id: int, user: User) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("", response_model=OrderOut, status_code=201)
def checkout(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Turn the cart into an order.

    Everything happens in ONE database transaction. Stock is reduced with a single
    conditional UPDATE ("only if stock >= quantity"), so two customers can never buy
    the last item at the same time. If any item fails, the whole checkout is rolled back.
    """
    rows = db.execute(
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    ).all()
    if not rows:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    order = Order(user_id=user.id, status="pending", total_cents=0)
    db.add(order)
    total_cents = 0

    for cart_item, product in rows:
        if not product.is_active:
            db.rollback()
            raise HTTPException(status_code=409, detail=f"'{product.name}' is no longer available")

        result = db.execute(
            update(Product)
            .where(Product.id == product.id, Product.stock >= cart_item.quantity)
            .values(stock=Product.stock - cart_item.quantity)
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail=f"Not enough stock for '{product.name}'")

        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                unit_price_cents=product.price_cents,
                quantity=cart_item.quantity,
            )
        )
        total_cents += product.price_cents * cart_item.quantity

    order.total_cents = total_cents
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.get("", response_model=list[OrderOut])
def list_my_orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = (
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items), selectinload(Order.user))
        .order_by(Order.id.desc())
    )
    return [order_out(o) for o in db.scalars(stmt).all()]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return order_out(get_own_order(db, order_id, user))


@router.post("/{order_id}/pay", response_model=OrderOut)
def pay_order(order_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Simulated payment (no real payment provider)."""
    order = get_own_order(db, order_id, user)
    if order.status != "pending":
        raise HTTPException(status_code=409, detail=f"Order is {order.status}, it cannot be paid")
    order.status = "paid"
    db.commit()
    db.refresh(order)
    return order_out(order)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    order = get_own_order(db, order_id, user)
    if order.status not in ("pending", "paid"):
        raise HTTPException(status_code=409, detail=f"Order is {order.status}, it cannot be cancelled")
    for item in order.items:  # put the stock back
        db.execute(
            update(Product)
            .where(Product.id == item.product_id)
            .values(stock=Product.stock + item.quantity)
        )
    order.status = "cancelled"
    db.commit()
    db.refresh(order)
    return order_out(order)
