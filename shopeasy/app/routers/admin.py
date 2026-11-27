from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import require_admin
from app.models import Order, Product
from app.schemas import (
    AdminStats, OrderOut, OrderStatusUpdate, ProductCreate, ProductOut, ProductUpdate,
)
from app.services.serializers import order_out, product_out, to_cents

# Every route in this router requires an admin account.
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

REQUIRED_CURRENT_STATUS = {"shipped": "paid", "delivered": "shipped"}
ALL_STATUSES = ("pending", "paid", "shipped", "delivered", "cancelled")
LOW_STOCK_LIMIT = 5


def get_product_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


# ---------- products ----------
@router.get("/products", response_model=list[ProductOut])
def list_all_products(skip: int = Query(default=0, ge=0), limit: int = Query(default=100, ge=1, le=200),
                      db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).order_by(Product.id).offset(skip).limit(limit)).all()
    return [product_out(p) for p in rows]


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    product = Product(
        name=payload.name.strip(),
        description=payload.description,
        price_cents=to_cents(payload.price),
        stock=payload.stock,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    product = get_product_or_404(db, product_id)
    data = payload.model_dump(exclude_unset=True)
    for field in ("name", "price", "stock", "is_active"):
        if field in data and data[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null")
    if "price" in data:
        data["price_cents"] = to_cents(data.pop("price"))
    for field, value in data.items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product_out(product)


@router.delete("/products/{product_id}", status_code=204)
def hide_product(product_id: int, db: Session = Depends(get_db)):
    """Soft delete: the product is hidden but old orders keep working."""
    product = get_product_or_404(db, product_id)
    product.is_active = False
    db.commit()
    return Response(status_code=204)


# ---------- orders ----------
@router.get("/orders", response_model=list[OrderOut])
def list_all_orders(
    status: str | None = Query(default=None, pattern="^(pending|paid|shipped|delivered|cancelled)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    stmt = select(Order).options(selectinload(Order.items), selectinload(Order.user))
    if status:
        stmt = stmt.where(Order.status == status)
    rows = db.scalars(stmt.order_by(Order.id.desc()).offset(skip).limit(limit)).all()
    return [order_out(o) for o in rows]


@router.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_order_status(order_id: int, payload: OrderStatusUpdate, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    required = REQUIRED_CURRENT_STATUS[payload.status]
    if order.status != required:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot move an order from '{order.status}' to '{payload.status}'",
        )
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order_out(order)


# ---------- dashboard ----------
@router.get("/stats", response_model=AdminStats)
def stats(db: Session = Depends(get_db)):
    revenue_cents = db.scalar(
        select(func.coalesce(func.sum(Order.total_cents), 0)).where(
            Order.status.in_(("paid", "shipped", "delivered"))
        )
    )
    rows = db.execute(select(Order.status, func.count(Order.id)).group_by(Order.status)).all()
    by_status = {s: 0 for s in ALL_STATUSES}
    for order_status, count in rows:
        by_status[order_status] = count

    low_stock = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True), Product.stock <= LOW_STOCK_LIMIT)
        .order_by(Product.stock, Product.id)
        .limit(10)
    ).all()
    return AdminStats(
        revenue=int(revenue_cents) / 100,
        orders_by_status=by_status,
        low_stock=[product_out(p) for p in low_stock],
    )
