
import pika
import json
from sqlalchemy.exc import IntegrityError
from database import SessionLocal, engine, Base
import models


Base.metadata.create_all(bind=engine)


def callback(ch, method, properties, body):
    db = SessionLocal()

    try:
        loan_data = json.loads(body)

        loan_id = loan_data["loan_id"]
        asset_id = loan_data["asset_id"]
        quantity = loan_data["quantity"]

        if quantity <= 0:
            print("Jumlah pembatalan tidak valid")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        # Periksa apakah peminjaman pernah disetujui
        approved_event = db.query(models.ProcessedLoanEvent).filter(
            models.ProcessedLoanEvent.loan_id == loan_id
        ).first()

        if not approved_event:
            print(f"Loan ID {loan_id} belum tercatat sebagai peminjaman yang disetujui")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        # Periksa apakah pembatalan sudah pernah diproses
        existing_event = db.query(
            models.ProcessedLoanCancellation
        ).filter(
            models.ProcessedLoanCancellation.loan_id == loan_id
        ).first()

        if existing_event:
            print(f"Loan ID {loan_id} sudah dibatalkan. Stok tidak ditambahkan lagi.")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        asset = db.query(models.Asset).filter(
            models.Asset.id == asset_id
        ).first()

        if not asset:
            print("Aset tidak ditemukan")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        if asset.available_stock + quantity > asset.total_stock:
            print("Pengembalian stok melebihi total stok")
            ch.basic_ack(delivery_tag=method.delivery_tag)
            return

        asset.available_stock += quantity

        db.add(
            models.ProcessedLoanCancellation(
                loan_id=loan_id
            )
        )

        db.commit()

        print(
            f"Loan ID {loan_id} berhasil dibatalkan. "
            f"Stok {asset.name} dikembalikan sebanyak {quantity}."
        )
    except json.JSONDecodeError:
        db.rollback()
        print("Pesan JSON tidak valid:", repr(body))

        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False
        )
        return
    except IntegrityError:
        db.rollback()
        print("Event pembatalan sudah pernah diproses.")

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
    queue="loan_cancelled_events",
    durable=True
)

channel.basic_qos(prefetch_count=1)

channel.basic_consume(
    queue="loan_cancelled_events",
    on_message_callback=callback
)

print("Cancellation Consumer App B sedang menunggu pesan...")

channel.start_consuming()
