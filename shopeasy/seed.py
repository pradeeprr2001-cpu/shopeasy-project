"""Add an admin, a demo customer and sample products.

Run:  python seed.py
Logins afterwards (for LOCAL demo only):
    admin    / admin12345    (can manage products and orders)
    customer / password123   (normal shopper)
"""
from app.database import Base, SessionLocal, engine
from app.models import Product, User
from app.security import hash_password

PRODUCTS = [
    ("Wireless Mouse", "Compact 2.4 GHz mouse with silent clicks", 12.99, 50),
    ("Mechanical Keyboard", "Tactile switches, USB-C, full size", 59.00, 25),
    ("USB-C Cable (1m)", "Fast charging and data cable", 5.49, 200),
    ("Laptop Stand", "Aluminium stand, adjustable height", 24.99, 40),
    ("Bluetooth Headphones", "Over-ear, 30 hour battery", 39.99, 30),
    ("HD Webcam", "1080p webcam with built-in microphone", 34.50, 15),
    ("Notebook (A5)", "Dotted pages, 120 sheets", 3.99, 300),
    ("Steel Water Bottle", "750 ml, keeps drinks cold for 24 hours", 9.99, 80),
    ("Travel Backpack", "25 litre, water resistant", 44.00, 4),
    ("LED Desk Lamp", "Dimmable, three colour modes", 19.99, 35),
    ("Phone Case", "Shock-proof clear case", 7.99, 0),
    ("27-inch Monitor", "IPS panel, 75 Hz", 149.00, 3),
]


def main() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(User).filter_by(username="admin").first():
            print("Demo data already exists.")
        else:
            db.add(User(username="admin", password_hash=hash_password("admin12345"), is_admin=True))
            db.add(User(username="customer", password_hash=hash_password("password123")))
            for name, description, price, stock in PRODUCTS:
                db.add(Product(name=name, description=description,
                               price_cents=round(price * 100), stock=stock))
            db.commit()
            print("Demo data added.")
        print("Admin login:    admin / admin12345")
        print("Customer login: customer / password123")
    finally:
        db.close()


if __name__ == "__main__":
    main()
