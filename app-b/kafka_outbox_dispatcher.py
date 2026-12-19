import json
import time
from datetime import datetime, timezone

from database import SessionLocal, Base, engine
from kafka_producer import create_producer, KAFKA_TOPIC

import models


Base.metadata.create_all(bind=engine)


MAX_RETRIES = 5
POLL_INTERVAL = 3
MAX_BACKOFF = 60

LOAN_STATUS_TOPIC = "loan.status.changed"


def calculate_backoff(retry_count):

    delay = POLL_INTERVAL * (2 ** (retry_count - 1))

    return min(delay, MAX_BACKOFF)


def dispatch_outbox():

    db = SessionLocal()
    producer = None

    try:

        event = db.query(models.AssetOutboxEvent).filter(
            models.AssetOutboxEvent.status == "pending"
        ).order_by(
            models.AssetOutboxEvent.id.asc()
        ).first()

        if not event:
            return POLL_INTERVAL

        try:

            payload = json.loads(event.payload)

            # Menentukan topic dan key berdasarkan jenis event
            if event.event_type == "loan.status.changed":

                topic = LOAN_STATUS_TOPIC
                key = payload["transaction_id"]

            else:

                topic = KAFKA_TOPIC
                key = payload["asset_id"]

            producer = create_producer()

            future = producer.send(
                topic,
                key=key,
                value=payload
            )

            metadata = future.get(timeout=10)

            event.status = "published"

            event.published_at = datetime.now(
                timezone.utc
            ).isoformat()

            event.last_error = None

            db.commit()

            print(
                f"Outbox Kafka {event.id} berhasil dikirim. "
                f"Event Type: {event.event_type}, "
                f"Key: {key}, "
                f"Topic: {metadata.topic}, "
                f"Partition: {metadata.partition}, "
                f"Offset: {metadata.offset}",
                flush=True
            )

            return POLL_INTERVAL

        except Exception as error:

            db.rollback()

            event.retry_count += 1
            event.last_error = repr(error)

            if event.retry_count >= MAX_RETRIES:

                event.status = "failed"

                db.commit()

                print(
                    f"Outbox Kafka {event.id} gagal permanen "
                    f"setelah {MAX_RETRIES} percobaan.",
                    flush=True
                )

                return POLL_INTERVAL

            delay = calculate_backoff(
                event.retry_count
            )

            db.commit()

            print(
                f"Gagal mengirim Outbox Kafka {event.id}. "
                f"Percobaan: "
                f"{event.retry_count}/{MAX_RETRIES}. "
                f"Error: {repr(error)}",
                flush=True
            )

            print(
                f"Retry berikutnya dalam {delay} detik.",
                flush=True
            )

            return delay

    finally:

        if producer is not None:

            try:

                producer.close(timeout=5)

            except Exception as error:

                print(
                    "Gagal menutup producer:",
                    error,
                    flush=True
                )

        db.close()


if __name__ == "__main__":

    print(
        "Kafka Outbox Dispatcher App B sedang berjalan...",
        flush=True
    )

    print("Exponential Backoff aktif.", flush=True)
    print(f"Maksimal percobaan: {MAX_RETRIES}", flush=True)

    print(f"Topic inventaris: {KAFKA_TOPIC}", flush=True)
    print(f"Topic peminjaman: {LOAN_STATUS_TOPIC}", flush=True)

    try:

        while True:

            delay = POLL_INTERVAL

            try:

                delay = dispatch_outbox()

            except Exception as error:

                print(
                    "Dispatcher error:",
                    repr(error),
                    flush=True
                )

            time.sleep(delay)

    except KeyboardInterrupt:

        print("Kafka Outbox Dispatcher dihentikan.")