
import json
import uuid

from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from rabbitmq_reliability import RetryableEventError

import models


def now():
    return datetime.now(timezone.utc).isoformat()


def save_status_event(db, loan):

    event = {
        "event_id": str(uuid.uuid4()),
        "event_type": "loan.status.changed",
        "schema_version": 1,

        "correlation_id": loan.correlation_id,
        "transaction_id": str(loan.loan_id),

        "loan_id": loan.loan_id,
        "asset_id": loan.asset_id,
        "quantity": loan.quantity,

        "status": loan.status,
        "aggregate_version": loan.aggregate_version,
        "occurred_at": now()
    }

    db.add(
        models.AssetOutboxEvent(
            event_id=event["event_id"],
            event_type=event["event_type"],
            payload=json.dumps(event),
            status="pending",
            retry_count=0,
            created_at=now()
        )
    )


def process_loan_request(event):

    db = SessionLocal()
    loan_id = event["loan_id"]

    message_id = event.get(
        "message_id", f"legacy-loan-{loan_id}"
    )

    try:

        existing = db.get(models.LoanRequest, loan_id)

        if existing:

            if existing.message_id != message_id:
                raise ValueError(
                    "Loan ID sudah digunakan oleh command lain"
                )

            print(f"Loan ID {loan_id} sudah diterima.")
            return

        asset = db.get(models.Asset, event["asset_id"])

        status = "pending"

        if (
            not asset
            or asset.available_stock < event["quantity"]
        ):
            status = "rejected"

        loan = models.LoanRequest(
            loan_id=loan_id,
            message_id=message_id,
            correlation_id=event.get(
                "correlation_id", str(loan_id)
            ),
            student_id=event["student_id"],
            student_name=event["student_name"],
            asset_id=event["asset_id"],
            quantity=event["quantity"],
            purpose=event["purpose"],
            status=status,
            aggregate_version=1,
            created_at=event["created_at"],
            updated_at=now()
        )

        db.add(loan)
        save_status_event(db, loan)

        db.commit()

        print(
            f"Loan ID {loan_id} diterima App B. "
            f"Status: {status}"
        )

    except IntegrityError:

        db.rollback()

        existing = db.get(models.LoanRequest, loan_id)

        if existing and existing.message_id == message_id:
            print(f"Command Loan ID {loan_id} duplikat.")
        else:
            raise

    except Exception:

        db.rollback()
        raise

    finally:
        db.close()


def change_loan_status(db, loan_id, action):

    loan = db.get(models.LoanRequest, loan_id)

    if not loan:
        raise RetryableEventError(
            "Peminjaman belum diterima App B"
        )

    transitions = {
        "approve": ("pending", "approved"),
        "reject": ("pending", "rejected"),
        "handover": ("approved", "handed_over")
    }

    previous_status = loan.status

    if action == "cancel":

        if previous_status == "cancelled":
            return loan

        if previous_status not in ["pending", "approved"]:
            raise ValueError(
                "Peminjaman tidak dapat dibatalkan"
            )

        target_status = "cancelled"

    else:

        if action not in transitions:
            raise ValueError("Tindakan tidak valid")

        required_status, target_status = transitions[action]

        if previous_status != required_status:
            raise ValueError(
                "Tindakan tidak sesuai status peminjaman"
            )

    # Cegah dua tindakan bersamaan pada satu peminjaman

    updated = db.query(models.LoanRequest).filter(
        models.LoanRequest.loan_id == loan_id,
        models.LoanRequest.aggregate_version
        == loan.aggregate_version,
        models.LoanRequest.status == previous_status
    ).update(
        {
            models.LoanRequest.status: target_status,

            models.LoanRequest.aggregate_version:
                models.LoanRequest.aggregate_version + 1,

            models.LoanRequest.updated_at: now()
        },
        synchronize_session=False
    )

    if updated != 1:
        raise RetryableEventError(
            "Status peminjaman baru saja berubah"
        )

    if action == "approve":

        updated_stock = db.query(models.Asset).filter(
            models.Asset.id == loan.asset_id,
            models.Asset.available_stock >= loan.quantity
        ).update(
            {
                models.Asset.available_stock:
                    models.Asset.available_stock - loan.quantity
            },
            synchronize_session=False
        )

        if updated_stock != 1:
            raise ValueError("Stok tidak mencukupi")

        db.add(
            models.ProcessedLoanEvent(
                loan_id=loan_id
            )
        )

    if action == "cancel" and previous_status == "approved":

        updated_stock = db.query(models.Asset).filter(
            models.Asset.id == loan.asset_id,

            models.Asset.available_stock + loan.quantity
            <= models.Asset.total_stock
        ).update(
            {
                models.Asset.available_stock:
                    models.Asset.available_stock + loan.quantity
            },
            synchronize_session=False
        )

        if updated_stock != 1:
            raise ValueError(
                "Pengembalian stok tidak valid"
            )

        db.add(
            models.ProcessedLoanCancellation(
                loan_id=loan_id
            )
        )

    db.refresh(loan)

    save_status_event(db, loan)

    db.commit()
    db.refresh(loan)

    return loan
