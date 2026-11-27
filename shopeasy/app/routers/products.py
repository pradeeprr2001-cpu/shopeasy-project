from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import ProductOut
from app.services.serializers import product_out

router = APIRouter(prefix="/api/products", tags=["products"])

Sort = Literal["newest", "price_asc", "price_desc", "name"]


@router.get("", response_model=list[ProductOut])
def list_products(
    search: str | None = Query(default=None, max_length=100),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    in_stock: bool = False,
    sort: Sort = "newest",
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Public catalog: only active products are shown."""
    stmt = select(Product).where(Product.is_active.is_(True))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(or_(Product.name.ilike(pattern), Product.description.ilike(pattern)))
    if min_price is not None:
        stmt = stmt.where(Product.price_cents >= round(min_price * 100))
    if max_price is not None:
        stmt = stmt.where(Product.price_cents <= round(max_price * 100))
    if in_stock:
        stmt = stmt.where(Product.stock > 0)

    order_by = {
        "newest": Product.id.desc(),
        "price_asc": Product.price_cents.asc(),
        "price_desc": Product.price_cents.desc(),
        "name": Product.name.asc(),
    }[sort]
    rows = db.scalars(stmt.order_by(order_by, Product.id).offset(skip).limit(limit)).all()
    return [product_out(p) for p in rows]


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=404, detail="Product not found")
    return product_out(product)
