
from sqlalchemy.exc import IntegrityError
from database import SessionLocal, Base, engine

from rabbitmq_reliability import start_reliable_consumer

import models


Base.metadata.create_all(bind=engine)


def process_approval_event(loan_data):

    db = SessionLocal()

    try:

        loan_id = loan_data["loan_id"]
        asset_id = loan_data["asset_id"]
        quantity = loan_data["quantity"]

        # Pencegahan duplikasi event
        existing_event = db.query(
            models.ProcessedLoanEvent
        ).filter(
            models.ProcessedLoanEvent.loan_id == loan_id
        ).first()

        if existing_event:

            print(
                f"Loan ID {loan_id} sudah diproses. "
                "Stok tidak dikurangi lagi."
            )

            return

        # Periksa apakah aset tersedia
        asset = db.query(models.Asset).filter(
            models.Asset.id == asset_id
        ).first()

        if not asset:

            raise ValueError("Aset tidak ditemukan")

        # Kurangi stok secara atomik
        updated = db.query(models.Asset).filter(
            models.Asset.id == asset_id,
            models.Asset.available_stock >= quantity
        ).update(
            {
                models.Asset.available_stock:
                    models.Asset.available_stock - quantity
            },
            synchronize_session=False
        )

        if updated == 0:

            raise ValueError("Stok tidak mencukupi")

        # Catat event yang sudah diproses
        db.add(
            models.ProcessedLoanEvent(
                loan_id=loan_id
            )
        )

        db.commit()

        print(
            f"Loan ID {loan_id} berhasil diproses. "
            f"Stok dikurangi sebanyak {quantity}."
        )

    except IntegrityError:

        db.rollback()

        existing_event = db.query(
            models.ProcessedLoanEvent
        ).filter(
            models.ProcessedLoanEvent.loan_id == loan_id
        ).first()

        if existing_event:

            print(
                f"Event approval Loan ID {loan_id} "
                "sudah pernah diproses."
            )

        else:

            raise

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":

    start_reliable_consumer(
        queue_name="loan_approved_events",
        handler=process_approval_event
    )
