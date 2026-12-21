
import os
import secrets
import time

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException
)

from pydantic import BaseModel
from database import SessionLocal

from loan_workflow import change_loan_status
from rabbitmq_reliability import (
    RetryableEventError,
    get_worker_enabled,
    set_worker_enabled
)

import models


router = APIRouter(
    prefix="/operator",
    tags=["Operator"]
)

sessions = {}


class OperatorLogin(BaseModel):
    username: str
    password: str


class LoanAction(BaseModel):
    action: Literal[
        "approve",
        "reject",
        "handover",
        "cancel"
    ]


def get_db():

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


@router.post("/login")
def login(data: OperatorLogin):

    username = os.getenv(
        "LAB_OPERATOR_ID", "operator"
    )

    password = os.getenv("LAB_OPERATOR_PASSWORD")

    if not password:

        raise HTTPException(
            status_code=503,
            detail="Akun operator belum dikonfigurasi"
        )

    if not (
        secrets.compare_digest(
            data.username.encode(),
            username.encode()
        )
        and secrets.compare_digest(
            data.password.encode(),
            password.encode()
        )
    ):

        raise HTTPException(
            status_code=401,
            detail="Username atau password salah"
        )

    token = secrets.token_urlsafe(32)

    sessions[token] = time.monotonic() + 28800

    return {
        "access_token": token,
        "role": "operator",
        "username": username
    }


def require_operator(
    authorization: str = Header(default="")
):

    if not authorization.startswith("Bearer "):

        raise HTTPException(
            status_code=401,
            detail="Operator harus login"
        )

    token = authorization.split(" ", 1)[1]

    if sessions.get(token, 0) <= time.monotonic():

        sessions.pop(token, None)

        raise HTTPException(
            status_code=401,
            detail="Session operator tidak valid"
        )

    return token


@router.get("/me")
def me(token=Depends(require_operator)):

    return {
        "username": os.getenv(
            "LAB_OPERATOR_ID", "operator"
        ),
        "role": "operator"
    }


@router.post("/logout")
def logout(token=Depends(require_operator)):

    sessions.pop(token, None)

    return {"message": "Logout berhasil"}


@router.get("/loans")
def get_loan_requests(
    token=Depends(require_operator),
    db=Depends(get_db)
):

    return db.query(models.LoanRequest).order_by(
        models.LoanRequest.loan_id.desc()
    ).all()


@router.get("/assets")
def get_inventory(
    token=Depends(require_operator),
    db=Depends(get_db)
):

    return db.query(models.Asset).all()


@router.put("/loans/{loan_id}/action")
def process_loan(
    loan_id: int,
    data: LoanAction,
    token=Depends(require_operator),
    db=Depends(get_db)
):

    try:

        loan = change_loan_status(
            db,
            loan_id,
            data.action
        )

        return {
            "message": "Status peminjaman diperbarui",
            "loan_id": loan.loan_id,
            "status": loan.status,
            "aggregate_version": loan.aggregate_version
        }

    except (ValueError, RetryableEventError) as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    except Exception:

        db.rollback()
        raise
class WorkerUpdate(BaseModel):
    enabled: bool


@router.get("/worker")
def get_worker_status(token=Depends(require_operator)):

    enabled = get_worker_enabled()

    return {
        "enabled": enabled,
        "status": "on" if enabled else "off"
    }


@router.put("/worker")
def update_worker_status(
    data: WorkerUpdate,
    token=Depends(require_operator)
):

    enabled = set_worker_enabled(data.enabled)

    return {
        "message": "Status worker berhasil diperbarui",
        "enabled": enabled,
        "status": "on" if enabled else "off"
    }