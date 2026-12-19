import os

from kafka import KafkaProducer
from datetime import datetime, timezone

import json
import base64


KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
DLQ_TOPIC = "asset-events-dlq"


def publish_to_dlq(message, error):

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        acks="all",
        retries=5
    )

    try:

        message_key = (
            f"{message.topic}-"
            f"{message.partition}-"
            f"{message.offset}"
        )

        dlq_event = {
            "source_topic": message.topic,
            "source_partition": message.partition,
            "source_offset": message.offset,
            "error": repr(error),

            "original_payload": message.value.decode(
                "utf-8",
                errors="replace"
            ),

            "original_payload_base64": (
                base64.b64encode(message.value)
                .decode("ascii")
            ),

            "failed_at": datetime.now(
                timezone.utc
            ).isoformat()
        }

        future = producer.send(
            DLQ_TOPIC,
            key=message_key.encode("utf-8"),
            value=json.dumps(dlq_event).encode("utf-8")
        )

        metadata = future.get(timeout=10)

        print(
            f"Pesan berhasil dikirim ke DLQ. "
            f"Topic: {metadata.topic}, "
            f"Partition: {metadata.partition}, "
            f"Offset: {metadata.offset}"
        )

    finally:

        try:
            producer.close(timeout=5)

        except Exception as error:
            print("Gagal menutup DLQ producer:", error)
