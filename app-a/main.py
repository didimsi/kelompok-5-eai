
from grpc_client import check_asset_availability
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from datetime import datetime
from database import engine, Base, SessionLocal
from fastapi.middleware.cors import CORSMiddleware
from auth import router as auth_router
import models
import httpx
import json
import uuid


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Peminjaman Alat Lab Komputer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(auth_router)


ASSET_SERVICE_URL = "http://127.0.0.1:8002"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class LoanCreate(BaseModel):
    student_id: str
    student_name: str
    asset_id: int
    quantity: int = Field(default=1, gt=0)
    purpose: str


def get_correlation_id(db, loan_id):

    events = db.query(models.OutboxEvent).filter(
        models.OutboxEvent.event_type == "loan_created"
    ).all()

    for event in events:
        if json.loads(event.payload).get("loan_id") == loan_id:
            return event.correlation_id

    return str(uuid.uuid4())


def create_outbox_event(
    db, event_type, routing_key, payload, correlation_id
):

    message_id = str(uuid.uuid4())

    payload["message_id"] = message_id
    payload["correlation_id"] = correlation_id

    outbox = models.OutboxEvent(
        message_id=message_id,
        correlation_id=correlation_id,
        event_type=event_type,
        routing_key=routing_key,
        payload=json.dumps(payload),
        status="pending",
        retry_count=0,
        created_at=datetime.now().astimezone().isoformat()
    )

    db.add(outbox)


@app.get("/")
def home():
    return {"message": "Aplikasi Peminjaman Alat Lab berjalan"}


@app.get("/assets")
def get_assets_from_inventory():

    try:
        response = httpx.get(
            f"{ASSET_SERVICE_URL}/assets",
            timeout=3.0
        )

        response.raise_for_status()
        return response.json()

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Layanan inventaris sedang tidak tersedia"
        )

    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=502,
            detail="Terjadi kesalahan pada layanan inventaris"
        )


@app.post("/loans", status_code=201)
def create_loan(data: LoanCreate, db: Session = Depends(get_db)):

    loan = models.Loan(
        student_id=data.student_id,
        student_name=data.student_name,
        asset_id=data.asset_id,
        quantity=data.quantity,
        purpose=data.purpose,
        status="pending",
        created_at=datetime.now().astimezone().isoformat()
    )

    db.add(loan)
    db.flush()

    correlation_id = str(uuid.uuid4())

    create_outbox_event(
        db=db,
        event_type="loan_created",
        routing_key="loan_events",
        correlation_id=correlation_id,
        payload={
            "loan_id": loan.id,
            "student_id": loan.student_id,
            "student_name": loan.student_name,
            "asset_id": loan.asset_id,
            "quantity": loan.quantity,
            "purpose": loan.purpose,
            "status": loan.status,
            "created_at": loan.created_at
        }
    )

    db.commit()
    db.refresh(loan)

    return loan


@app.get("/loans")
def get_loans(db: Session = Depends(get_db)):

    return db.query(models.Loan).order_by(
        models.Loan.id.desc()
    ).all()


@app.get("/loans/{loan_id}")
def get_loan(loan_id: int, db: Session = Depends(get_db)):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    return loan


@app.get("/check-asset/{asset_id}")
def check_asset(asset_id: int, quantity: int = 1):

    if quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Jumlah peminjaman harus lebih dari 0"
        )

    result = check_asset_availability(asset_id, quantity)

    return result


@app.put("/loans/{loan_id}/approve")
def approve_loan(loan_id: int, db: Session = Depends(get_db)):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    if loan.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Pengajuan ini bukan berstatus pending"
        )

    loan.status = "approved"

    correlation_id = get_correlation_id(db, loan.id)

    create_outbox_event(
        db=db,
        event_type="loan_approved",
        routing_key="loan_approved_events",
        correlation_id=correlation_id,
        payload={
            "loan_id": loan.id,
            "asset_id": loan.asset_id,
            "quantity": loan.quantity,
            "status": loan.status
        }
    )

    db.commit()
    db.refresh(loan)

    return {
        "message": "Peminjaman berhasil disetujui",
        "loan_id": loan.id,
        "status": loan.status
    }


@app.put("/loans/{loan_id}/reject")
def reject_loan(loan_id: int, db: Session = Depends(get_db)):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    if loan.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Hanya pengajuan berstatus pending yang dapat ditolak"
        )

    loan.status = "rejected"

    db.commit()
    db.refresh(loan)

    return {
        "message": "Pengajuan peminjaman berhasil ditolak",
        "loan_id": loan.id,
        "status": loan.status
    }


@app.put("/loans/{loan_id}/cancel")
def cancel_loan(loan_id: int, db: Session = Depends(get_db)):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:
        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    if loan.status not in ["pending", "approved"]:
        raise HTTPException(
            status_code=400,
            detail="Peminjaman tidak dapat dibatalkan"
        )

    previous_status = loan.status

    loan.status = "cancelled"

    if previous_status == "approved":

        correlation_id = get_correlation_id(db, loan.id)

        create_outbox_event(
            db=db,
            event_type="loan_cancelled",
            routing_key="loan_cancelled_events",
            correlation_id=correlation_id,
            payload={
                "loan_id": loan.id,
                "asset_id": loan.asset_id,
                "quantity": loan.quantity,
                "previous_status": previous_status,
                "status": loan.status
            }
        )

    db.commit()
    db.refresh(loan)

    return {
        "message": "Peminjaman berhasil dibatalkan",
        "loan_id": loan.id,
        "previous_status": previous_status,
        "status": loan.status
    }
