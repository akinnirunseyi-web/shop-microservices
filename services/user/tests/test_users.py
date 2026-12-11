import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"  # set before importing the app
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_register_and_fetch():
    r = client.post("/users", json={"email": "a@x.com", "name": "Ann", "password": "pw"})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert client.get(f"/users/{uid}").json()["email"] == "a@x.com"

def test_login_wrong_password():
    client.post("/users", json={"email": "b@x.com", "name": "Bo", "password": "pw"})
    assert client.post("/auth/login", json={"email": "b@x.com", "password": "bad"}).status_code == 401