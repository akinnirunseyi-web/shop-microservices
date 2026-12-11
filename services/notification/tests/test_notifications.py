import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_notification_is_stored():
    r = client.post("/notifications", json={"to": "1", "message": "Order 5 confirmed"})
    assert r.status_code == 201
    assert r.json()["status"] == "sent"
    listed = client.get("/notifications").json()
    assert any(n["message"] == "Order 5 confirmed" for n in listed)