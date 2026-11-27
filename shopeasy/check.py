"""Self-check. Run:  python check.py

Tells you exactly what is wrong (Python version, missing packages, database
connection, or the app itself). If anything says FAIL, copy the whole output
and send it to Claude.
"""
import os
import shutil
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, version

all_ok = True


def step(name, fn):
    global all_ok
    try:
        detail = fn()
        print(f"[ OK ] {name}" + (f"  ({detail})" if detail else ""))
    except Exception as exc:  # noqa: BLE001
        all_ok = False
        print(f"[FAIL] {name}\n        {type(exc).__name__}: {exc}")


def check_python():
    if sys.version_info < (3, 10):
        raise RuntimeError(f"Python 3.10+ needed, you have {sys.version.split()[0]}")
    return sys.version.split()[0]


def check_packages():
    missing = []
    for pkg in ["fastapi", "uvicorn", "sqlalchemy", "pydantic", "pydantic-settings",
                "PyJWT", "bcrypt", "python-multipart", "httpx", "pytest", "psycopg2-binary"]:
        try:
            version(pkg)
        except PackageNotFoundError:
            missing.append(pkg)
    if missing:
        raise RuntimeError("missing: " + ", ".join(missing) + "  ->  run: pip install -r requirements.txt")
    return "all packages found"


def check_database():
    from sqlalchemy import text

    from app.database import engine

    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return str(engine.url.render_as_string(hide_password=True))


def check_app_flow():
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.database import Base, get_db
    from app.main import app
    from app.models import User
    from app.security import hash_password

    tmp = tempfile.mkdtemp()
    test_engine = create_engine(
        "sqlite:///" + os.path.join(tmp, "check.db").replace("\\", "/"),
        connect_args={"check_same_thread": False},
    )
    Session = sessionmaker(bind=test_engine, autoflush=False)
    Base.metadata.create_all(test_engine)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    try:
        db = Session()
        db.add(User(username="boss", password_hash=hash_password("password123"), is_admin=True))
        db.commit()
        db.close()

        client = TestClient(app)

        def login(username):
            r = client.post("/api/auth/login", data={"username": username, "password": "password123"})
            assert r.status_code == 200, f"login {username} -> {r.status_code} {r.text}"
            return {"Authorization": "Bearer " + r.json()["access_token"]}

        admin = login("boss")
        r = client.post("/api/auth/register", json={"username": "shopper", "password": "password123"})
        assert r.status_code == 201, f"register -> {r.status_code} {r.text}"
        shopper = login("shopper")

        r = client.post("/api/admin/products", headers=admin,
                        json={"name": "Lamp", "price": 19.99, "stock": 5})
        assert r.status_code == 201, f"create product -> {r.status_code} {r.text}"
        pid = r.json()["id"]

        r = client.post("/api/admin/products", headers=shopper,
                        json={"name": "Hack", "price": 1, "stock": 1})
        assert r.status_code == 403, f"customer should not create products -> {r.status_code}"

        r = client.post("/api/cart/items", headers=shopper, json={"product_id": pid, "quantity": 2})
        assert r.status_code == 200 and r.json()["total"] == 39.98, f"add to cart -> {r.status_code} {r.text}"

        r = client.post("/api/orders", headers=shopper)
        assert r.status_code == 201, f"checkout -> {r.status_code} {r.text}"
        order = r.json()
        assert order["status"] == "pending" and order["total"] == 39.98, order
        assert client.get(f"/api/products/{pid}").json()["stock"] == 3, "stock was not reduced"

        r = client.post("/api/cart/items", headers=shopper, json={"product_id": pid, "quantity": 4})
        assert r.status_code == 409, f"over-stock add should be 409 -> {r.status_code}"

        r = client.post(f"/api/orders/{order['id']}/pay", headers=shopper)
        assert r.status_code == 200 and r.json()["status"] == "paid", f"pay -> {r.status_code} {r.text}"
        r = client.patch(f"/api/admin/orders/{order['id']}/status", headers=admin, json={"status": "shipped"})
        assert r.status_code == 200 and r.json()["status"] == "shipped", f"ship -> {r.status_code} {r.text}"

        r = client.get("/api/admin/stats", headers=admin)
        assert r.status_code == 200 and r.json()["revenue"] == 39.98, f"stats -> {r.status_code} {r.text}"

        r = client.get("/")
        assert r.status_code == 200 and "ShopEasy" in r.text, f"web page -> {r.status_code}"
        return "login, products, cart, checkout, stock, payment, admin, web page"
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        shutil.rmtree(tmp, ignore_errors=True)


print("ShopEasy self-check\n")
step("Python version", check_python)
step("Required packages", check_packages)
if all_ok:
    step("Database connection", check_database)
    step("App end-to-end (temporary database)", check_app_flow)

print()
if all_ok:
    print("All checks passed. Start the app with:  python -m uvicorn app.main:app --reload")
else:
    print("Some checks FAILED. Copy everything above and send it to Claude.")
    sys.exit(1)
