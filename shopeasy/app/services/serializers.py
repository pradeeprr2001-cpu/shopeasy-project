"""Turn database rows into API responses (money is converted from cents here)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CartItem, Order, Product, User
from app.schemas import CartItemOut, CartOut, OrderItemOut, OrderOut, ProductOut


def to_cents(amount) -> int:
    return int(amount * 100)


def product_out(p: Product) -> ProductOut:
    return ProductOut(
        id=p.id, name=p.name, description=p.description,
        price=p.price_cents / 100, stock=p.stock, is_active=p.is_active,
    )


def order_out(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        username=order.user.username,
        status=order.status,
        total=order.total_cents / 100,
        created_at=order.created_at,
        items=[
            OrderItemOut(
                product_id=i.product_id,
                product_name=i.product_name,
                unit_price=i.unit_price_cents / 100,
                quantity=i.quantity,
                line_total=i.unit_price_cents * i.quantity / 100,
            )
            for i in order.items
        ],
    )


def cart_out(db: Session, user: User) -> CartOut:
    rows = db.execute(
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    ).all()
    items = [
        CartItemOut(
            product_id=p.id,
            name=p.name,
            unit_price=p.price_cents / 100,
            quantity=c.quantity,
            line_total=p.price_cents * c.quantity / 100,
            available=bool(p.is_active and p.stock >= c.quantity),
        )
        for c, p in rows
    ]
    total_cents = sum(p.price_cents * c.quantity for c, p in rows)
    return CartOut(items=items, total=total_cents / 100, item_count=sum(c.quantity for c, _ in rows))
