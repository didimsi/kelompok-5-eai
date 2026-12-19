import os

import pika
import json

def publish_loan_event(loan_data):
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=os.getenv("RABBITMQ_HOST", "localhost"))
    )

    channel = connection.channel()

    channel.queue_declare(
        queue="loan_events",
        durable=True
    )

    message = json.dumps(loan_data)

    channel.basic_publish(
        exchange="",
        routing_key="loan_events",
        body=message,
        properties=pika.BasicProperties(
            delivery_mode=2
        )
    )

    connection.close()

    print("Pesan peminjaman berhasil dikirim ke RabbitMQ")



def publish_loan_approved_event(loan_data):
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=os.getenv("RABBITMQ_HOST", "localhost"))
    )

    channel = connection.channel()

    channel.queue_declare(
        queue="loan_approved_events",
        durable=True
    )

    message = json.dumps(loan_data)

    channel.basic_publish(
        exchange="",
        routing_key="loan_approved_events",
        body=message,
        properties=pika.BasicProperties(
            delivery_mode=2
        )
    )

    connection.close()

    print("Pesan persetujuan peminjaman berhasil dikirim")

def publish_loan_cancelled_event(loan_data):
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(host=os.getenv("RABBITMQ_HOST", "localhost"))
    )

    channel = connection.channel()

    channel.queue_declare(
        queue="loan_cancelled_events",
        durable=True
    )

    message = json.dumps(loan_data)

    channel.basic_publish(
        exchange="",
        routing_key="loan_cancelled_events",
        body=message,
        properties=pika.BasicProperties(
            delivery_mode=2
        )
    )

    connection.close()

    print("Event pembatalan peminjaman berhasil dikirim ke RabbitMQ")
