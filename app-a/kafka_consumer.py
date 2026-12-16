
from kafka import KafkaConsumer
from kafka.errors import KafkaError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import SessionLocal, Base, engine
import models

import json
from datetime import datetime, timezone


Base.metadata.create_all(bind=engine)

KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
KAFKA_TOPIC = "asset-events"
KAFKA_GROUP_ID = "app-a-inventory-group"


def validate_event(event):
    required_fields = [
        "event_id",
        "event_type",
        "asset_id",
        "asset_code",
        "name",
        "available_stock"
    ]

    if not isinstance(event, dict):
        raise ValueError("Payload harus berupa JSON object")

    for field in required_fields:
        if field not in event:
            raise ValueError(f"Field {field} tidak ditemukan")

    if not isinstance(event["asset_id"], int):
        raise ValueError("asset_id harus berupa integer")

    if not isinstance(event["available_stock"], int):
        raise ValueError("available_stock harus berupa integer")

    if not isinstance(event["event_id"], str) or not event["event_id"]:
        raise ValueError("event_id tidak valid")

    if event["event_type"] != "asset_created":
        raise ValueError("Jenis event tidak didukung")


def process_event(event):
    db: Session = SessionLocal()

    try:
        validate_event(event)

        existing = db.query(models.InboxEvent).filter(
            models.InboxEvent.event_id == event["event_id"]
        ).first()

        if existing:
            print(
                f"Event {event['event_id']} sudah diproses. "
                "Tidak diproses ulang."
            )
            return

        inbox = models.InboxEvent(
            event_id=event["event_id"],
            event_type=event["event_type"],
            payload=json.dumps(event),
            status="processed",
            received_at=datetime.now(timezone.utc).isoformat(),
            processed_at=datetime.now(timezone.utc).isoformat()
        )

        db.add(inbox)
        db.commit()

        print(
            f"Event inventaris berhasil diterima dan disimpan. "
            f"Asset ID: {event['asset_id']}, "
            f"Nama: {event['name']}"
        )

    except IntegrityError:
        db.rollback()
        print("Event duplikat terdeteksi.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def start_consumer():

    consumer = KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        group_id=KAFKA_GROUP_ID,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=lambda value: json.loads(
            value.decode("utf-8")
        ),
        consumer_timeout_ms=1000
    )

    print("Kafka Consumer App A sedang menunggu event...")

    try:
        while True:
            records = consumer.poll(
                timeout_ms=1000,
                max_records=10
            )

            for messages in records.values():
                for message in messages:
                    try:
                        process_event(message.value)

                        consumer.commit()

                    except Exception as error:
                        print("Gagal memproses event:", error)

                        consumer.close()
                        raise

    except KeyboardInterrupt:
        print("Kafka Consumer dihentikan.")

    finally:
        consumer.close()


if __name__ == "__main__":
    start_consumer()
