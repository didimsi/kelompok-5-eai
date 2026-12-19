import os

import pika
import json
import base64

from datetime import datetime, timezone
from sqlalchemy.exc import OperationalError


MAX_RETRIES = 5
BASE_DELAY = 3


class RetryableEventError(Exception):
    pass


def validate_event(event, queue_name):

    if not isinstance(event, dict):
        raise ValueError("Payload harus berupa JSON object")

    required_fields = [
        "loan_id",
        "asset_id",
        "quantity",
        "status"
    ]

    for field in required_fields:

        if field not in event:

            raise ValueError(
                f"Field {field} tidak ditemukan"
            )

    for field in ["loan_id", "asset_id", "quantity"]:

        if type(event[field]) is not int:

            raise ValueError(
                f"Field {field} harus berupa integer"
            )

        if event[field] <= 0:

            raise ValueError(
                f"Field {field} harus lebih dari 0"
            )

    expected_status = {
        "loan_events": "pending",
        "loan_approved_events": "approved",
        "loan_cancelled_events": "cancelled"
    }

    if event["status"] != expected_status[queue_name]:

        raise ValueError(
            "Status event tidak sesuai dengan queue"
        )

    if queue_name == "loan_cancelled_events":

        if event.get("previous_status") != "approved":

            raise ValueError(
                "Pembatalan stok harus berasal "
                "dari peminjaman approved"
            )


def publish_to_dlq(
    channel,
    queue_name,
    properties,
    body,
    error,
    attempts
):

    dlq_name = f"{queue_name}_dlq"

    dlq_event = {
        "source_queue": queue_name,
        "message_id": properties.message_id,
        "correlation_id": properties.correlation_id,
        "error": repr(error),
        "attempts": attempts,

        "original_payload": body.decode(
            "utf-8",
            errors="replace"
        ),

        "original_payload_base64": (
            base64.b64encode(body).decode("ascii")
        ),

        "failed_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    channel.queue_declare(
        queue=dlq_name,
        durable=True
    )

    channel.basic_publish(
        exchange="",
        routing_key=dlq_name,
        body=json.dumps(dlq_event),
        mandatory=True,
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            message_id=properties.message_id,
            correlation_id=properties.correlation_id
        )
    )

    print(
        f"Pesan berhasil dikirim ke DLQ: {dlq_name}"
    )


def start_reliable_consumer(queue_name, handler):

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            heartbeat=60,
            blocked_connection_timeout=30
        )
    )

    channel = connection.channel()

    channel.queue_declare(
        queue=queue_name,
        durable=True
    )

    channel.queue_declare(
        queue=f"{queue_name}_dlq",
        durable=True
    )

    channel.confirm_delivery()

    channel.basic_qos(prefetch_count=1)

    def callback(ch, method, properties, body):

        # Validasi JSON dan kontrak pesan
        try:

            event = json.loads(body)

            validate_event(event, queue_name)

        except ValueError as error:

            print(
                "Pesan tidak valid:",
                repr(error)
            )

            publish_to_dlq(
                ch,
                queue_name,
                properties,
                body,
                error,
                1
            )

            ch.basic_ack(
                delivery_tag=method.delivery_tag
            )

            return

        # Pemrosesan dan retry
        for attempt in range(1, MAX_RETRIES + 1):

            try:

                handler(event)

                ch.basic_ack(
                    delivery_tag=method.delivery_tag
                )

                return

            except (
                OperationalError,
                RetryableEventError
            ) as error:

                print(
                    f"Percobaan "
                    f"{attempt}/{MAX_RETRIES} gagal:",
                    repr(error)
                )

                if attempt == MAX_RETRIES:

                    publish_to_dlq(
                        ch,
                        queue_name,
                        properties,
                        body,
                        error,
                        attempt
                    )

                    ch.basic_ack(
                        delivery_tag=method.delivery_tag
                    )

                    return

                delay = BASE_DELAY * (2 ** (attempt - 1))

                print(
                    f"Retry dalam {delay} detik..."
                )

                connection.sleep(delay)

            except ValueError as error:

                publish_to_dlq(
                    ch,
                    queue_name,
                    properties,
                    body,
                    error,
                    attempt
                )

                ch.basic_ack(
                    delivery_tag=method.delivery_tag
                )

                return

    channel.basic_consume(
        queue=queue_name,
        on_message_callback=callback
    )

    print(f"Consumer {queue_name} sedang berjalan...")
    print(f"DLQ: {queue_name}_dlq")
    print("Exponential Backoff aktif.")

    try:

        channel.start_consuming()

    except KeyboardInterrupt:

        print("RabbitMQ Consumer dihentikan.")

    finally:

        if connection.is_open:
            connection.close()
