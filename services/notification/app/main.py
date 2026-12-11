import os
import logging
from fastapi import Depends, FastAPI
from pydantic import BaseModel
from sqlalchemy import String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("notification")

engine = create_engine(os.environ["DATABASE_URL"])
SessionLocal = sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

class NotificationRow(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))

Base.metadata.create_all(engine)
app = FastAPI(title="Notification Service")

def get_db():
    with SessionLocal() as session:
        yield session

class NotificationIn(BaseModel):
    to: str
    message: str

def to_dict(n: NotificationRow):
    return {"id": n.id, "to": n.recipient, "message": n.message, "status": n.status}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/notifications", status_code=201)
def send_notification(body: NotificationIn, db: Session = Depends(get_db)):
    row = NotificationRow(recipient=body.to, message=body.message, status="sent")
    db.add(row)
    db.commit()
    db.refresh(row)
    # A real system would send an email or SMS here. For this project we log it and store it.
    log.info("Notification to %s: %s", body.to, body.message)
    return to_dict(row)

@app.get("/notifications")
def list_notifications(db: Session = Depends(get_db)):
    rows = db.query(NotificationRow).order_by(NotificationRow.id).all()
    return [to_dict(r) for r in rows]