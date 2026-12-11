import os
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

engine = create_engine(os.environ["DATABASE_URL"])
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

class ProductRow(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    price_cents: Mapped[int]
    stock: Mapped[int]

Base.metadata.create_all(engine)
app = FastAPI(title="Product Service")

def get_db():
    with SessionLocal() as session:
        yield session

class ProductIn(BaseModel):
    name: str
    price_cents: int
    stock: int

class ReserveIn(BaseModel):
    quantity: int

def to_dict(p: ProductRow):
    return {"id": p.id, "name": p.name, "price_cents": p.price_cents, "stock": p.stock}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/products", status_code=201)
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    product = ProductRow(name=body.name, price_cents=body.price_cents, stock=body.stock)
    db.add(product)
    db.commit()
    db.refresh(product)
    return to_dict(product)

@app.get("/products/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(ProductRow, product_id)
    if not product:
        raise HTTPException(404, "product not found")
    return to_dict(product)

@app.post("/products/{product_id}/reserve")
def reserve_stock(product_id: int, body: ReserveIn, db: Session = Depends(get_db)):
    if body.quantity <= 0:
        raise HTTPException(400, "quantity must be positive")
    # with_for_update locks the row so two orders can't reserve the same last item
    product = db.get(ProductRow, product_id, with_for_update=True)
    if not product:
        raise HTTPException(404, "product not found")
    if product.stock < body.quantity:
        raise HTTPException(409, "insufficient stock")
    product.stock -= body.quantity
    db.commit()
    return to_dict(product)