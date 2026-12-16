from grpc_client import check_asset_availability
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from datetime import datetime
from rabbitmq_producer import publish_loan_event
from database import engine, Base, SessionLocal
from rabbitmq_producer import publish_loan_approved_event
import models
import httpx

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Peminjaman Alat Lab Komputer")

ASSET_SERVICE_URL = "http://127.0.0.1:8002"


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


@app.get("/")
def home():
    return {"message": "Aplikasi Peminjaman Alat Lab berjalan"}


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
    db.commit()
    db.refresh(loan)

    publish_loan_event({
        "loan_id": loan.id,
        "student_id": loan.student_id,
        "student_name": loan.student_name,
        "asset_id": loan.asset_id,
        "quantity": loan.quantity,
        "purpose": loan.purpose,
        "status": loan.status,
        "created_at": loan.created_at
    })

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

    db.commit()
    db.refresh(loan)

    publish_loan_approved_event({
        "loan_id": loan.id,
        "asset_id": loan.asset_id,
        "quantity": loan.quantity,
        "status": loan.status
    })

    return {
        "message": "Peminjaman berhasil disetujui",
        "loan_id": loan.id,
        "status": loan.status
    }
