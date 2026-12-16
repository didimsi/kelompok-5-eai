
import pika
import json

def callback(ch, method, properties, body):
    loan_data = json.loads(body)

    print("Pesan peminjaman diterima:")
    print(json.dumps(loan_data, indent=4))

    ch.basic_ack(delivery_tag=method.delivery_tag)


connection = pika.BlockingConnection(
    pika.ConnectionParameters(host="localhost")
)

channel = connection.channel()

channel.queue_declare(
    queue="loan_events",
    durable=True
)

channel.basic_qos(prefetch_count=1)

channel.basic_consume(
    queue="loan_events",
    on_message_callback=callback
)

print("Consumer App B sedang menunggu pesan...")

channel.start_consuming()
