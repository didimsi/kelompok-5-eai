
import os
import sys
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from kafka import KafkaConsumer

from sqlalchemy.exc import (
    IntegrityError,
    OperationalError
)

from database import SessionLocal, Base, engine
from kafka_dlq import publish_to_dlq

import models


sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1])
)

from contracts.event_validator import validate_contract


Base.metadata.create_all(bind=engine)


KAFKA_BOOTSTRAP_SERVERS = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "localhost:9092"
)

KAFKA_GROUP_ID = os.getenv(
    "KAFKA_GROUP_ID",
    "app-a-inventory-group"
)

MAX_RETRIES = 5
BASE_DELAY = 3


def process_event(event, topic):

    validate_contract(event, topic)

    db = SessionLocal()

    try:

        existing = db.query(models.InboxEvent).filter(
            models.InboxEvent.event_id == event["event_id"]
        ).first()

        if existing:

            print(
                f"Event {event['event_id']} "
                "sudah diproses."
            )

            return

        inbox_status = "processed"

        if topic == "loan.status.changed":

            loan_id = event["loan_id"]
            version = event["aggregate_version"]

            if event["transaction_id"] != str(loan_id):
                raise ValueError(
                    "transaction_id tidak sesuai loan_id"
                )

            projection = db.get(
                models.LoanStatusProjection,
                loan_id
            )

            if (
                projection
                and version <= projection.aggregate_version
            ):

                inbox_status = "ignored"

                print(
                    f"Event versi lama diabaikan: "
                    f"Loan ID {loan_id}, version {version}"
                )

            else:

                if projection:

                    if version > projection.aggregate_version + 1:
                        print("Terdapat loncatan versi event.")

                    projection.status = event["status"]
                    projection.aggregate_version = version
                    projection.updated_at = event["occurred_at"]
                    projection.correlation_id = event["correlation_id"]

                else:

                    db.add(
                        models.LoanStatusProjection(
                            loan_id=loan_id,
                            status=event["status"],
                            aggregate_version=version,
                            correlation_id=event["correlation_id"],
                            updated_at=event["occurred_at"]
                        )
                    )

                loan = db.get(models.Loan, loan_id)

                if loan:

                    loan.status = event["status"]

                    print(
                        f"Loan ID {loan_id} "
                        f"status menjadi {loan.status}"
                    )

        timestamp = datetime.now(
            timezone.utc
        ).isoformat()

        db.add(
            models.InboxEvent(
                event_id=event["event_id"],
                event_type=event["event_type"],
                payload=json.dumps(event),
                status=inbox_status,
                received_at=timestamp,
                processed_at=timestamp
            )
        )

        db.commit()

        print(
            f"Event {event['event_id']} "
            f"berhasil disimpan. Topic: {topic}"
        )

    except IntegrityError:

        db.rollback()

        existing = db.query(models.InboxEvent).filter(
            models.InboxEvent.event_id == event["event_id"]
        ).first()

        if not existing:
            raise

        print("Event duplikat terdeteksi.")

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()


def process_event_with_retry(event, topic):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            process_event(event, topic)
            return

        except OperationalError as error:

            print(
                f"Retry Kafka {attempt}/{MAX_RETRIES}: "
                f"{repr(error)}"
            )

            if attempt == MAX_RETRIES:
                raise

            time.sleep(
                BASE_DELAY * (2 ** (attempt - 1))
            )


def start_consumer():

    consumer = KafkaConsumer(
        "asset-events",
        "loan.status.changed",
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        group_id=KAFKA_GROUP_ID,
        auto_offset_reset="earliest",
        enable_auto_commit=False
    )

    print("Kafka Consumer App A berjalan.")
    print(f"Consumer Group: {KAFKA_GROUP_ID}")

    try:

        while True:

            records = consumer.poll(
                timeout_ms=1000,
                max_records=1
            )

            if not records:
                continue

            for messages in records.values():

                for message in messages:

                    try:

                        event = json.loads(
                            message.value.decode("utf-8")
                        )

                        process_event_with_retry(
                            event,
                            message.topic
                        )

                    except (
                        ValueError,
                        OperationalError
                    ) as error:

                        publish_to_dlq(
                            message,
                            error
                        )

            consumer.commit()

            print("Kafka offset berhasil di-commit.")

    except KeyboardInterrupt:

        print("Kafka Consumer dihentikan.")

    finally:

        consumer.close()


if __name__ == "__main__":

    start_consumer()
