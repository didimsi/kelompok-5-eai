
import pika
import json
from sqlalchemy.exc import IntegrityError
from database import SessionLocal
import models


def callback(ch, method, properties, body):
    loan_data = json.loads(body)
    db = SessionLocal()

    try:
        loan_id = loan_data["loan_id"]

        # Periksa apakah pengajuan sudah pernah diproses
        existing_event = db.query(models.ProcessedLoanEvent).filter(
            models.ProcessedLoanEvent.loan_id == loan_id
        ).first()

        if existing_event:
            print(f"Loan ID {loan_id} sudah diproses. Stok tidak dikurangi lagi.")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        asset = db.query(models.Asset).filter(
            models.Asset.id == loan_data["asset_id"]
        ).with_for_update().first()

        if not asset:
            print("Aset tidak ditemukan")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        if asset.available_stock < loan_data["quantity"]:
            print("Stok tidak mencukupi")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        asset.available_stock -= loan_data["quantity"]

        db.add(models.ProcessedLoanEvent(loan_id=loan_id))
        db.commit()

        print(f"Loan ID {loan_id} berhasil diproses. Stok dikurangi.")

    except IntegrityError:
        db.rollback()
        print("Event sudah pernah diproses. Tidak mengurangi stok.")

    except Exception as e:
        db.rollback()
        print("Terjadi kesalahan:", e)
        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True
        )
        return

    finally:
        db.close()

    ch.basic_ack(delivery_tag=method.delivery_tag)


connection = pika.BlockingConnection(
    pika.ConnectionParameters(host="localhost")
)

channel = connection.channel()

channel.queue_declare(
    queue="loan_approved_events",
    durable=True
)

channel.basic_qos(prefetch_count=1)

channel.basic_consume(
    queue="loan_approved_events",
    on_message_callback=callback
)

print("Approval Consumer App B sedang menunggu pesan...")

channel.start_consuming()
