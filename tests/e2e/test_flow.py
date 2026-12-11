import os
import uuid
import httpx

# Addresses of the running services. These default to the Compose ports.
USER = os.environ.get("USER_URL", "http://localhost:8001")
PRODUCT = os.environ.get("PRODUCT_URL", "http://localhost:8002")
NOTIFY = os.environ.get("NOTIFY_URL", "http://localhost:8003")
ORDER = os.environ.get("ORDER_URL", "http://localhost:8004")

def create_user_and_product(stock=5):
    # A new email each run, so the tests can be repeated against the same databases
    email = f"e2e-{uuid.uuid4().hex[:8]}@example.com"
    user = httpx.post(f"{USER}/users",
                      json={"email": email, "name": "E2E", "password": "pw"}, timeout=5).json()
    product = httpx.post(f"{PRODUCT}/products",
                         json={"name": "Mug", "price_cents": 1200, "stock": stock}, timeout=5).json()
    return user, product

def test_full_order_flow():
    user, product = create_user_and_product(stock=5)

    r = httpx.post(f"{ORDER}/orders",
                   json={"user_id": user["id"], "product_id": product["id"], "quantity": 2},
                   timeout=5)
    assert r.status_code == 201
    order = r.json()
    assert order["total_cents"] == 2400
    assert order["status"] == "confirmed"

    # Stock should have dropped from 5 to 3
    current = httpx.get(f"{PRODUCT}/products/{product['id']}", timeout=5).json()
    assert current["stock"] == 3

    # A confirmation should have been sent
    notes = httpx.get(f"{NOTIFY}/notifications", timeout=5).json()
    assert any(n["message"] == f"Order {order['id']} confirmed" for n in notes)

def test_order_rejected_when_out_of_stock():
    user, product = create_user_and_product(stock=1)

    r = httpx.post(f"{ORDER}/orders",
                   json={"user_id": user["id"], "product_id": product["id"], "quantity": 2},
                   timeout=5)
    assert r.status_code == 409

    # Stock must not change when the order fails
    current = httpx.get(f"{PRODUCT}/products/{product['id']}", timeout=5).json()
    assert current["stock"] == 1

def test_unknown_user_is_rejected():
    _, product = create_user_and_product()

    r = httpx.post(f"{ORDER}/orders",
                   json={"user_id": 999999, "product_id": product["id"], "quantity": 1},
                   timeout=5)
    assert r.status_code == 404