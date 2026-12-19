import os

import pika
import time
from datetime import datetime
from database import SessionLocal, Base, engine

import models


Base.metadata.create_all(bind=engine)


MAX_RETRIES = 5
POLL_INTERVAL = 3
MAX_BACKOFF = 60


def calculate_backoff(retry_count):

    delay = POLL_INTERVAL * (2 ** (retry_count - 1))

    return min(delay, MAX_BACKOFF)


def dispatch_outbox():

    db = SessionLocal()
    connection = None

    try:

        event = db.query(models.OutboxEvent).filter(
            models.OutboxEvent.status == "pending"
        ).order_by(
            models.OutboxEvent.id.asc()
        ).first()

        if not event:
            return POLL_INTERVAL

        try:

            connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host=os.getenv("RABBITMQ_HOST", "localhost"),
                    socket_timeout=5,
                    blocked_connection_timeout=5
                )
            )

            channel = connection.channel()

            channel.queue_declare(
                queue=event.routing_key,
                durable=True
            )

            channel.confirm_delivery()

            channel.basic_publish(
                exchange="",
                routing_key=event.routing_key,
                body=event.payload,
                mandatory=True,
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    message_id=event.message_id,
                    correlation_id=event.correlation_id
                )
            )

            event.status = "published"

            event.published_at = (
                datetime.now().astimezone().isoformat()
            )

            event.last_error = None

            db.commit()

            print(
                f"Event {event.id} berhasil dikirim "
                "ke RabbitMQ"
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
                    f"Event {event.id} gagal dikirim "
                    f"setelah {MAX_RETRIES} percobaan."
                )

                return POLL_INTERVAL

            delay = calculate_backoff(
                event.retry_count
            )

            db.commit()

            print(
                f"Gagal mengirim event {event.id}. "
                f"Percobaan: "
                f"{event.retry_count}/{MAX_RETRIES}. "
                f"Error: {repr(error)}"
            )

            print(
                f"Retry berikutnya dalam {delay} detik."
            )

            return delay

    finally:

        if connection and connection.is_open:

            try:
                connection.close()

            except Exception as error:
                print(
                    "Gagal menutup koneksi:",
                    repr(error)
                )

        db.close()


if __name__ == "__main__":

    print("Outbox Dispatcher App A sedang berjalan...")
    print("Exponential Backoff aktif.")
    print(f"Maksimal percobaan: {MAX_RETRIES}")

    try:

        while True:

            delay = POLL_INTERVAL

            try:

                delay = dispatch_outbox()

            except Exception as error:

                print(
                    "Dispatcher error:",
                    repr(error)
                )

            time.sleep(delay)

    except KeyboardInterrupt:

        print("Outbox Dispatcher App A dihentikan.")
