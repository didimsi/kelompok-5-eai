from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from operator_api import router as operator_router
from operator_api import require_operator
from fastapi.middleware.cors import CORSMiddleware
from database import engine, Base, SessionLocal
import models

import json
import uuid
from datetime import datetime, timezone


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Inventaris Lab")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5501",
        "http://127.0.0.1:5501"
    ],
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(operator_router)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class AssetCreate(BaseModel):
    asset_code: str
    name: str
    category: str = ""
    total_stock: int = 0
    available_stock: int = 0
    condition: str = "Baik"
    location: str = ""


@app.get("/")
def home():
    return {"message": "Aplikasi Inventaris Lab berjalan"}


@app.get("/assets")
def get_assets(db: Session = Depends(get_db)):
    return db.query(models.Asset).all()




@app.post("/assets")
def create_asset(
    data: AssetCreate,
    db: Session = Depends(get_db),
    operator=Depends(require_operator)
):
    if data.total_stock < 0 or data.available_stock < 0:
        raise HTTPException(
            status_code=400,
            detail="Stok tidak boleh negatif"
        )

    if data.available_stock > data.total_stock:
        raise HTTPException(
            status_code=400,
            detail="Stok tersedia melebihi total stok"
        )

    existing = db.query(models.Asset).filter(
        models.Asset.asset_code == data.asset_code
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Kode alat sudah digunakan"
        )

    try:
        asset = models.Asset(**data.model_dump())

        db.add(asset)
        db.flush()

        event = {
            "event_id": str(uuid.uuid4()),
            "event_type": "asset_created",
            "asset_id": asset.id,
            "asset_code": asset.asset_code,
            "name": asset.name,
            "category": asset.category,
            "total_stock": asset.total_stock,
            "available_stock": asset.available_stock,
            "condition": asset.condition,
            "location": asset.location,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        outbox = models.AssetOutboxEvent(
            event_id=event["event_id"],
            event_type=event["event_type"],
            payload=json.dumps(event),
            status="pending",
            retry_count=0,
            created_at=datetime.now(timezone.utc).isoformat()
        )

        db.add(outbox)
        db.commit()
        db.refresh(asset)

        return {
            "message": "Inventaris berhasil ditambahkan",
            "asset": asset,
            "event_id": event["event_id"],
            "outbox_status": "pending"
        }

    except Exception:
        db.rollback()
        raise



@app.get("/assets/{asset_id}")
def get_asset(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id
    ).first()

    if not asset:
        raise HTTPException(status_code=404, detail="Alat tidak ditemukan")

    return asset
