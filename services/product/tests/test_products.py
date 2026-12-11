import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_create_and_get_product():
    r = client.post("/products", json={"name": "Mug", "price_cents": 1200, "stock": 5})
    assert r.status_code == 201
    pid = r.json()["id"]
    assert client.get(f"/products/{pid}").json()["name"] == "Mug"

def test_reserve_reduces_stock():
    pid = client.post("/products", json={"name": "Cap", "price_cents": 2000, "stock": 3}).json()["id"]
    r = client.post(f"/products/{pid}/reserve", json={"quantity": 2})
    assert r.status_code == 200
    assert r.json()["stock"] == 1

def test_reserve_too_many_returns_409():
    pid = client.post("/products", json={"name": "Hat", "price_cents": 1500, "stock": 1}).json()["id"]
    r = client.post(f"/products/{pid}/reserve", json={"quantity": 5})
    assert r.status_code == 409