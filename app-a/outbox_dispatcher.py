
import pika
import time
from datetime import datetime
from database import SessionLocal, Base, engine
import models


Base.metadata.create_all(bind=engine)


def dispatch_outbox():
    db = SessionLocal()
    connection = None

    try:
        event = db.query(models.OutboxEvent).filter(
            models.OutboxEvent.status == "pending"
        ).order_by(models.OutboxEvent.id.asc()).first()

        if not event:
            return

        try:
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host="localhost",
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
            event.published_at = datetime.now().astimezone().isoformat()
            event.last_error = None

            db.commit()

            print(f"Event {event.id} berhasil dikirim ke RabbitMQ")

        except Exception as e:
            db.rollback()

            event.retry_count += 1
            event.last_error = str(e)

            if event.retry_count >= 5:
                event.status = "failed"

            db.commit()

            print(f"Gagal mengirim event {event.id}: {e}")

    finally:
        if connection and connection.is_open:
            connection.close()

        db.close()


print("Outbox Dispatcher App A sedang berjalan...")

while True:
    try:
        dispatch_outbox()
    except Exception as e:
        print("Dispatcher error:", e)

    time.sleep(3)
