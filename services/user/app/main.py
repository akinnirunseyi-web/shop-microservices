import hashlib, os
from prometheus_fastapi_instrumentator import Instrumentator
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

engine = create_engine(os.environ["DATABASE_URL"])
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

class UserRow(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))

Base.metadata.create_all(engine)
app = FastAPI(title="User Service")
Instrumentator().instrument(app).expose(app)

def get_db():
    with SessionLocal() as session:
        yield session

def hash_password(pw: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), b"static-salt-for-demo", 100_000).hex()

class UserIn(BaseModel):
    email: str
    name: str
    password: str

class LoginIn(BaseModel):
    email: str
    password: str

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/users", status_code=201)
def register(body: UserIn, db: Session = Depends(get_db)):
    user = UserRow(email=body.email, name=body.name, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email, "name": user.name}

@app.get("/users/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(UserRow, user_id)
    if not user:
        raise HTTPException(404, "user not found")
    return {"id": user.id, "email": user.email, "name": user.name}

@app.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(UserRow).filter_by(email=body.email).first()
    if not user or user.password_hash != hash_password(body.password):
        raise HTTPException(401, "invalid credentials")
    return {"id": user.id, "name": user.name}