
from database import SessionLocal, Base, engine

from rabbitmq_reliability import (
    start_reliable_consumer,
    RetryableEventError
)

from loan_workflow import change_loan_status

import models


Base.metadata.create_all(bind=engine)


def process_cancellation_event(event):

    db = SessionLocal()

    try:

        loan = db.get(
            models.LoanRequest,
            event["loan_id"]
        )

        if not loan:
            raise RetryableEventError(
                "Peminjaman belum diterima App B"
            )

        if (
            loan.asset_id != event["asset_id"]
            or loan.quantity != event["quantity"]
        ):
            raise ValueError(
                "Data pembatalan tidak sesuai transaksi"
            )

        loan = change_loan_status(
            db,
            event["loan_id"],
            "cancel"
        )

        print(
            f"Loan ID {loan.loan_id}: {loan.status}"
        )

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


if __name__ == "__main__":

    start_reliable_consumer(
        queue_name="loan_cancelled_events",
        handler=process_cancellation_event
    )
