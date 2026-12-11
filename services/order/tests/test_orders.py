import json, os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["USER_SERVICE_URL"] = "http://user"
os.environ["PRODUCT_SERVICE_URL"] = "http://product"
os.environ["NOTIFICATION_SERVICE_URL"] = "http://notification"

import httpx
from fastapi.testclient import TestClient
from app.main import app, get_http

def fake_services(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    body = json.loads(request.content) if request.content else {}
    if url == "http://user/users/1":
        return httpx.Response(200, json={"id": 1})
    if url == "http://product/products/1" and request.method == "GET":
        return httpx.Response(200, json={"id": 1, "price_cents": 1200, "stock": 5})
    if url == "http://product/products/1/reserve":
        if body["quantity"] > 5:
            return httpx.Response(409, json={"detail": "insufficient stock"})
        return httpx.Response(200, json={"id": 1, "stock": 5 - body["quantity"]})
    if url.startswith("http://notification/"):
        return httpx.Response(201, json={"status": "sent"})
    return httpx.Response(404)

app.dependency_overrides[get_http] = lambda: httpx.Client(transport=httpx.MockTransport(fake_services))
client = TestClient(app)

def test_place_order_calculates_total():
    r = client.post("/orders", json={"user_id": 1, "product_id": 1, "quantity": 2})
    assert r.status_code == 201
    assert r.json()["total_cents"] == 2400
    assert r.json()["status"] == "confirmed"

def test_unknown_user_returns_404():
    r = client.post("/orders", json={"user_id": 999, "product_id": 1, "quantity": 1})
    assert r.status_code == 404

def test_too_many_items_returns_409():
    r = client.post("/orders", json={"user_id": 1, "product_id": 1, "quantity": 10})
    assert r.status_code == 409