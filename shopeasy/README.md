# ShopEasy

An e-commerce backend with a small web storefront. Built with **FastAPI**, **SQLAlchemy 2.0** and
**PostgreSQL** (SQLite works too, for zero-setup local runs). Includes JWT auth, a product catalog,
shopping cart, orders with safe stock handling, an admin area, and automated tests.

## Features
- Register / login (JWT, bcrypt); two roles: **customer** and **admin**
- Product catalog: search, price filter, in-stock filter, sorting, pagination (public, no login needed)
- Shopping cart per user, with stock checks
- **Checkout in one database transaction**: creates the order, reduces stock, empties the cart,
  or rolls everything back if anything fails
- **No overselling**: stock is reduced with a single conditional `UPDATE ... WHERE stock >= quantity`,
  so two customers can never buy the last item
- Order lifecycle: `pending -> paid -> shipped -> delivered` (or `cancelled`, which restores stock)
- Simulated payment (no real payment provider)
- Admin: manage products (create, edit, hide), see all orders, update order status, dashboard
  (revenue, orders per status, low-stock list)
- Orders keep the product name and price from purchase time
- Money stored as integer cents (no floating-point errors)
- Web storefront at `/`, plus 36 automated tests and a `check.py` self-diagnosis script

## Quick start (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python check.py                              # checks your setup and the whole app
python -m pytest -v                          # run the tests
python seed.py                               # add sample products, an admin and a customer
python -m uvicorn app.main:app --reload      # start the app
```
Open **http://127.0.0.1:8000** (storefront) or **http://127.0.0.1:8000/docs** (API docs).
If activation is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

Demo logins created by `seed.py` (local use only):
- `admin` / `admin12345` (manages products and orders)
- `customer` / `password123` (normal shopper)

## Try this story
1. Log in as `customer`, add a few products to the cart, and click **Place order**.
2. Open **My orders**, click **Pay now (demo)**.
3. Log out, log in as `admin`, open **Admin**, and click **Mark shipped**. Watch the dashboard change.
4. Try ordering more than the stock available. The shop refuses.

## Using PostgreSQL
1. Create an empty database named `shopeasy`.
2. Copy `.env.example` to `.env`, uncomment the PostgreSQL `DATABASE_URL` line and set your password.
3. Run `python check.py` to confirm the connection, then start the app. Tables are created automatically.

## API
| Method | Path | Who | Description |
|---|---|---|---|
| POST | `/api/auth/register` | anyone | Create customer account |
| POST | `/api/auth/login` | anyone | Get JWT (form data) |
| GET | `/api/auth/me` | user | Current user |
| GET | `/api/products` | anyone | Catalog (`search`, `min_price`, `max_price`, `in_stock`, `sort`, `skip`, `limit`) |
| GET | `/api/products/{id}` | anyone | Product details |
| GET / DELETE | `/api/cart` | user | View / clear cart |
| POST | `/api/cart/items` | user | Add product (`product_id`, `quantity`) |
| PATCH / DELETE | `/api/cart/items/{product_id}` | user | Set quantity / remove |
| POST | `/api/orders` | user | Checkout (cart becomes an order) |
| GET | `/api/orders`, `/api/orders/{id}` | user | My orders |
| POST | `/api/orders/{id}/pay` | user | Simulated payment |
| POST | `/api/orders/{id}/cancel` | user | Cancel (restores stock) |
| GET / POST | `/api/admin/products` | admin | List all / create product |
| PATCH / DELETE | `/api/admin/products/{id}` | admin | Edit / hide product |
| GET | `/api/admin/orders` | admin | All orders (`status` filter) |
| PATCH | `/api/admin/orders/{id}/status` | admin | Mark `shipped` or `delivered` |
| GET | `/api/admin/stats` | admin | Revenue, orders by status, low stock |

## Project layout
```
app/
  main.py              app setup, serves the storefront
  config.py            settings from environment / .env
  database.py          engine and session
  models.py            User, Product, CartItem, Order, OrderItem
  schemas.py           request/response validation
  security.py          password hashing, JWT
  deps.py              current user and admin-only dependencies
  services/serializers.py   converts rows to responses (cents to money)
  routers/             auth, products, cart, orders, admin
  static/index.html    storefront (plain HTML + JavaScript)
tests/                 pytest suite (in-memory SQLite)
seed.py                sample data
check.py               self-diagnosis script
```

## Design notes (good interview talking points)
- **Atomic stock update**: `UPDATE products SET stock = stock - :qty WHERE id = :id AND stock >= :qty`
  and checking the number of rows changed. No race condition, no explicit locks needed.
- **One transaction for checkout**: if any item fails, `rollback()` leaves stock, cart and orders untouched.
- **Database safety net**: `CHECK (stock >= 0)` on the products table.
- **Price snapshot**: `OrderItem` stores name and unit price at purchase time.
- **Soft delete**: hidden products stay in the database so old orders still make sense.
- **Admin router protected once**: `dependencies=[Depends(require_admin)]` on the whole router.
- Admins cannot be created through the public register endpoint.

## Ideas to extend
- Alembic migrations, real payments (Stripe test mode), product images, reviews, coupons,
  Redis caching, Docker, deployment
