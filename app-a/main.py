import os
import json
import uuid
import httpx
import models

from datetime import datetime

from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from database import engine, Base, SessionLocal
from grpc_client import check_asset_availability
from auth import router as auth_router, get_session


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Peminjaman Alat Lab Komputer"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


app.include_router(auth_router)


ASSET_SERVICE_URL = os.getenv(
    "ASSET_SERVICE_URL",
    "http://127.0.0.1:8002"
)


# DATABASE SESSION

def get_db():

    db = SessionLocal()

    try:

        yield db

    finally:

        db.close()


# VALIDASI ROLE MAHASISWA

def require_student(
    authorization: str = Header(default=None)
):

    token, session = get_session(authorization)

    if session.get("role") != "student":

        raise HTTPException(
            status_code=403,
            detail="Akses hanya untuk mahasiswa"
        )

    return session


# REQUEST MODEL

class LoanCreate(BaseModel):

    student_id: str
    student_name: str
    asset_id: int

    quantity: int = Field(
        default=1,
        gt=0
    )

    purpose: str


# TRANSACTIONAL OUTBOX

def create_outbox_event(
    db,
    event_type,
    routing_key,
    payload,
    correlation_id
):

    message_id = str(uuid.uuid4())

    payload = payload.copy()

    payload["message_id"] = message_id
    payload["correlation_id"] = correlation_id
    payload["schema_version"] = 1
    payload["event_type"] = event_type

    payload["transaction_id"] = str(
        payload["loan_id"]
    )

    payload["occurred_at"] = (
        datetime.now().astimezone().isoformat()
    )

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

    return outbox


# MENCARI CORRELATION ID

def get_correlation_id(db, loan_id):

    events = db.query(models.OutboxEvent).filter(
        models.OutboxEvent.event_type == "loan_created"
    ).all()

    for event in events:

        try:

            payload = json.loads(event.payload)

            if payload.get("loan_id") == loan_id:

                return event.correlation_id

        except (json.JSONDecodeError, TypeError):

            continue

    return str(uuid.uuid4())


# HOME

@app.get("/")
def home():

    return {
        "message": "Aplikasi Peminjaman Alat Lab berjalan"
    }


# REST INTEGRATION APP A -> APP B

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


# GRPC CHECK ASSET

@app.get("/check-asset/{asset_id}")
def check_asset(
    asset_id: int,
    quantity: int = 1
):

    if quantity <= 0:

        raise HTTPException(
            status_code=400,
            detail="Jumlah peminjaman harus lebih dari 0"
        )

    result = check_asset_availability(
        asset_id,
        quantity
    )

    return result


# MEMBUAT PENGAJUAN PEMINJAMAN

@app.post("/loans", status_code=201)
def create_loan(
    data: LoanCreate,
    db: Session = Depends(get_db)
):

    try:

        correlation_id = str(uuid.uuid4())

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

    except Exception:

        db.rollback()

        raise


# MENAMPILKAN SELURUH PEMINJAMAN

@app.get("/loans")
def get_loans(
    db: Session = Depends(get_db)
):

    return db.query(
        models.Loan
    ).order_by(
        models.Loan.id.desc()
    ).all()


# DETAIL PEMINJAMAN

@app.get("/loans/{loan_id}")
def get_loan(
    loan_id: int,
    db: Session = Depends(get_db)
):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:

        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    return loan


# APPROVE DIPINDAHKAN KE APP B

@app.put("/loans/{loan_id}/approve")
def approve_loan(loan_id: int):

    raise HTTPException(
        status_code=403,
        detail="Persetujuan hanya dapat dilakukan operator melalui App B"
    )


# REJECT DIPINDAHKAN KE APP B

@app.put("/loans/{loan_id}/reject")
def reject_loan(loan_id: int):

    raise HTTPException(
        status_code=403,
        detail="Penolakan hanya dapat dilakukan operator melalui App B"
    )


# PEMBATALAN PEMINJAMAN

@app.put("/loans/{loan_id}/cancel")
def cancel_loan(

    loan_id: int,

    db: Session = Depends(get_db),

    student=Depends(require_student)

):

    loan = db.query(models.Loan).filter(
        models.Loan.id == loan_id
    ).first()

    if not loan:

        raise HTTPException(
            status_code=404,
            detail="Pengajuan peminjaman tidak ditemukan"
        )

    # Mahasiswa hanya dapat membatalkan
    # peminjaman miliknya sendiri

    if loan.student_id != student["student_id"]:

        raise HTTPException(
            status_code=403,
            detail="Anda tidak memiliki akses terhadap peminjaman ini"
        )

    if loan.status not in ["pending", "approved"]:

        raise HTTPException(
            status_code=400,
            detail="Peminjaman tidak dapat dibatalkan"
        )

    try:

        previous_status = loan.status

        correlation_id = get_correlation_id(
            db,
            loan.id
        )

        create_outbox_event(

            db=db,

            event_type="loan_cancelled",

            routing_key="loan_cancelled_events",

            correlation_id=correlation_id,

            payload={

                "loan_id": loan.id,

                "student_id": loan.student_id,

                "asset_id": loan.asset_id,

                "quantity": loan.quantity,

                "previous_status": previous_status,

                "status": "cancelled",

                "cancelled_at": (
                    datetime.now().astimezone().isoformat()
                )

            }

        )

        db.commit()

        # Status tidak langsung diubah.
        # Menunggu konfirmasi Kafka dari App B.

        return {

            "message": (
                "Permintaan pembatalan berhasil dikirim. "
                "Menunggu konfirmasi App B."
            ),

            "loan_id": loan.id,

            "status": loan.status,

            "requested_status": "cancelled"

        }

    except Exception:

        db.rollback()

        raise