import os
import httpx
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

# Addresses of the other services, set as environment variables
USER_URL = os.environ["USER_SERVICE_URL"]
PRODUCT_URL = os.environ["PRODUCT_SERVICE_URL"]
NOTIFY_URL = os.environ["NOTIFICATION_SERVICE_URL"]

engine = create_engine(os.environ["DATABASE_URL"])
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

class OrderRow(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    product_id: Mapped[int]
    quantity: Mapped[int]
    total_cents: Mapped[int]
    status: Mapped[str] = mapped_column(String(20))

Base.metadata.create_all(engine)
app = FastAPI(title="Order Service")

def get_db():
    with SessionLocal() as session:
        yield session

def get_http():
    with httpx.Client(timeout=5) as client:
        yield client

class OrderIn(BaseModel):
    user_id: int
    product_id: int
    quantity: int = 1

def to_dict(o: OrderRow):
    return {
        "id": o.id,
        "user_id": o.user_id,
        "product_id": o.product_id,
        "quantity": o.quantity,
        "total_cents": o.total_cents,
        "status": o.status,
    }

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/orders", status_code=201)
def place_order(
    body: OrderIn,
    db: Session = Depends(get_db),
    http: httpx.Client = Depends(get_http),
):
    if body.quantity <= 0:
        raise HTTPException(400, "quantity must be positive")

    # 1. Check the user exists
    user = http.get(f"{USER_URL}/users/{body.user_id}")
    if user.status_code == 404:
        raise HTTPException(404, "user not found")

    # 2. Check the product exists and get its price
    product = http.get(f"{PRODUCT_URL}/products/{body.product_id}")
    if product.status_code == 404:
        raise HTTPException(404, "product not found")
    product.raise_for_status()

    # 3. Reserve stock. The product service returns 409 if there isn't enough.
    reserve = http.post(
        f"{PRODUCT_URL}/products/{body.product_id}/reserve",
        json={"quantity": body.quantity},
    )
    if reserve.status_code == 409:
        raise HTTPException(409, "insufficient stock")
    reserve.raise_for_status()

    # 4. Save the order
    total = product.json()["price_cents"] * body.quantity
    order = OrderRow(
        user_id=body.user_id,
        product_id=body.product_id,
        quantity=body.quantity,
        total_cents=total,
        status="confirmed",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # 5. Send a confirmation. If this fails, the order still stands.
    try:
        http.post(
            f"{NOTIFY_URL}/notifications",
            json={"to": str(body.user_id), "message": f"Order {order.id} confirmed"},
        )
    except httpx.HTTPError:
        pass

    return to_dict(order)

@app.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(OrderRow, order_id)
    if not order:
        raise HTTPException(404, "order not found")
    return to_dict(order)