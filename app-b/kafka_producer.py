import os

from kafka import KafkaProducer
from kafka.errors import KafkaError
import json
import uuid
from datetime import datetime, timezone


KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = "asset-events"


def create_producer():
    return KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        value_serializer=lambda value: json.dumps(
            value
        ).encode("utf-8"),
        key_serializer=lambda key: str(key).encode("utf-8"),
        acks="all",
        retries=5
    )


def publish_asset_event(asset, event_type="asset_created"):

    producer = None

    try:
        producer = create_producer()

        event = {
            "event_id": str(uuid.uuid4()),
            "event_type": event_type,
            "asset_id": asset.id,
            "asset_code": asset.asset_code,
            "name": asset.name,
            "category": asset.category,
            "total_stock": asset.total_stock,
            "available_stock": asset.available_stock,
            "condition": asset.condition,
            "location": asset.location,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat()
        }

        future = producer.send(
            KAFKA_TOPIC,
            key=asset.id,
            value=event
        )

        metadata = future.get(timeout=10)

        print(
            f"Event inventaris berhasil dikirim: "
            f"asset_id={asset.id}, "
            f"topic={metadata.topic}, "
            f"partition={metadata.partition}, "
            f"offset={metadata.offset}"
        )

        return event

    except KafkaError as error:
        print("Gagal mengirim event Kafka:", error)
        raise

    finally:
        if producer is not None:
            producer.close()
