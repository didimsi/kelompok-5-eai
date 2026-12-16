
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
import secrets
import os
import time


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

sessions = {}

SESSION_DURATION = 8 * 60 * 60


class LoginRequest(BaseModel):
    student_id: str
    password: str


@router.post("/login")
def login(data: LoginRequest):

    student_id = os.getenv("LAB_STUDENT_ID", "12345")
    student_name = os.getenv("LAB_STUDENT_NAME", "Budi")
    password = os.getenv("LAB_DEMO_PASSWORD")

    if not password:
        raise HTTPException(
            status_code=503,
            detail="Akun pengujian belum dikonfigurasi"
        )

    valid_id = secrets.compare_digest(
        data.student_id.encode(),
        student_id.encode()
    )

    valid_password = secrets.compare_digest(
        data.password.encode(),
        password.encode()
    )

    if not valid_id or not valid_password:
        raise HTTPException(
            status_code=401,
            detail="NIM atau password salah"
        )

    token = secrets.token_urlsafe(32)

    sessions[token] = {
        "student_id": student_id,
        "student_name": student_name,
        "role": "student",
        "expires_at": time.monotonic() + SESSION_DURATION
    }

    return {
        "message": "Login berhasil",
        "access_token": token,
        "token_type": "bearer",
        "student_id": student_id,
        "student_name": student_name,
        "role": "student"
    }


def get_session(authorization):

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Silakan login terlebih dahulu"
        )

    token = authorization.split(" ", 1)[1]

    session = sessions.get(token)

    if not session:
        raise HTTPException(
            status_code=401,
            detail="Session tidak valid"
        )

    if time.monotonic() >= session["expires_at"]:
        sessions.pop(token, None)

        raise HTTPException(
            status_code=401,
            detail="Session telah berakhir"
        )

    return token, session


@router.get("/me")
def get_current_user(
    authorization: str = Header(default="")
):

    token, session = get_session(authorization)

    return {
        "student_id": session["student_id"],
        "student_name": session["student_name"],
        "role": session["role"]
    }


@router.post("/logout")
def logout(
    authorization: str = Header(default="")
):

    token, session = get_session(authorization)

    sessions.pop(token, None)

    return {
        "message": "Logout berhasil"
    }
