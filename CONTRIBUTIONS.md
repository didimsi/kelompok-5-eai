# Contributions — Final Project EAI Kelompok 5

**Tema:** Peminjaman Alat Laboratorium Komputer (App A) dan Inventaris Lab (App B)

**Repository:** [https://github.com/didimsi/kelompok-5-eai](https://github.com/didimsi/kelompok-5-eai)

## Anggota kelompok

| Nama | NIM | Author Git |
| --- | --- | --- |
| Dimas Wahyu Saputra | 2413000012 | didimsi |
| Anisa Nur Rahma | 2413000008 | annisa |

## 1. Kontribusi Dimas Wahyu Saputra (2413000012)

### Tugas dan file/fitur

| Tugas | File/fitur terkait |
| --- | --- |
| Pengembangan transaksi peminjaman, penolakan, pembatalan, dan integrasi status | `app-a/main.py`, `app-a/models.py` |
| Transactional Outbox dan pengiriman command melalui RabbitMQ | `app-a/outbox_dispatcher.py`, `app-a/rabbitmq_producer.py` |
| Pemrosesan persetujuan dan pembatalan serta pengelolaan perubahan stok | `app-b/rabbitmq_approval_consumer.py`, `app-b/rabbitmq_cancel_consumer.py` |
| Frontend mahasiswa dan login | `web-a/`, `app-a/auth.py` |
| Melanjutkan Outbox Kafka App B dan Inbox Kafka App A, termasuk sinkronisasi perubahan status peminjaman | `app-b/kafka_outbox_dispatcher.py`, `app-a/kafka_consumer.py`, `app-a/models.py`, `app-b/models.py` |
| Melengkapi retry, DLQ, dan validasi kontrak pesan RabbitMQ/Kafka | `app-b/rabbitmq_reliability.py`, `app-a/kafka_dlq.py`, `contracts/event_contracts.json` dan worker terkait |
| Melanjutkan integrasi operator, Docker Compose, dan dokumentasi | `app-b/operator_api.py`, `web-b/`, `docker-compose.yml`, `README.md` |

### Test

- Penolakan pengajuan peminjaman.
- Persetujuan, pengurangan stok, pembatalan, dan pengembalian stok.
- Pengiriman ulang pesan pembatalan tanpa menggandakan pengembalian stok.
- Pemulihan pengiriman Outbox ketika RabbitMQ sempat tidak tersedia.
- Pengujian pesan invalid pada Kafka/RabbitMQ dan retry pembatalan.
- Pengujian pembacaan ulang Kafka dengan consumer group baru dan pengecekan deduplikasi Inbox. Pengujian read model terpisah pada versi final perlu dicocokkan dengan bukti yang tersedia.
- Pengujian alur login, pengajuan, persetujuan, dan pembatalan melalui frontend.

### Commit/PR

| Commit SHA | Pesan commit |
| --- | --- |
| [`1301a234949bc114b4dd035220bc0a21660b5bed`](https://github.com/didimsi/kelompok-5-eai/commit/1301a234949bc114b4dd035220bc0a21660b5bed) | Complete loan workflow, Kafka integration, reliability, operator frontend and Docker deployment |
| [`e4c8124c7c4ce10daa8143f277aa3101f656a2b0`](https://github.com/didimsi/kelompok-5-eai/commit/e4c8124c7c4ce10daa8143f277aa3101f656a2b0) | Implement loan transactions and frontend |
| [`fad99630105ba3805d627eab98ca63933bf6e54c`](https://github.com/didimsi/kelompok-5-eai/commit/fad99630105ba3805d627eab98ca63933bf6e54c) | Track project directories |
| [`2f57b8271f83c1bc159dda5e30d8f7f27e3f5979`](https://github.com/didimsi/kelompok-5-eai/commit/2f57b8271f83c1bc159dda5e30d8f7f27e3f5979) | Initial commit - EAI Kelompok 5 |

Commit terbaru mencatat pekerjaan lanjutan Dimas pada alur peminjaman, integrasi Kafka, reliability, frontend operator, dan Docker deployment.

### API, pesan, dan test yang dapat dijelaskan

- **API:** API pengajuan peminjaman App A.
- **Pesan:** Command pengajuan RabbitMQ.
- **Test:** Worker berhenti/pulih atau idempotency pembatalan (sesuaikan dengan test aktual).

## 2. Kontribusi Anisa Nur Rahma (2413000008)

### Tugas dan file/fitur

| Tugas | File/fitur terkait |
| --- | --- |
| Implementasi dasar Kafka Producer pada App B | `app-b/kafka_producer.py` |
| Implementasi dasar Kafka Consumer pada App A | `app-a/kafka_consumer.py` |
| Implementasi awal Inbox Kafka untuk mencatat dan mendeteksi event yang telah diterima | `app-a/models.py`, `app-a/kafka_consumer.py` |
| Konfigurasi awal Kafka lokal | `docker-compose.kafka.yml` |

Implementasi dasar ini menjadi landasan pekerjaan integrasi lanjutan yang dikerjakan oleh Dimas. Anisa berkontribusi pada tahap awal paket integrasi Kafka; pekerjaan lanjutan seperti Outbox Kafka, penyempurnaan Inbox, retry, DLQ, validasi kontrak, dan integrasi alur status peminjaman dilanjutkan oleh Dimas.

### Test

- Pengiriman/penerimaan event Kafka dan pencatatan Inbox (jenis test yang dapat dijelaskan; hasil pengujian oleh Anisa belum dikonfirmasi).

### Commit/PR

| Commit SHA | Pesan commit |
| --- | --- |
| [`e80937478d37e616d9cf7246489335cbf2ed339b`](https://github.com/didimsi/kelompok-5-eai/commit/e80937478d37e616d9cf7246489335cbf2ed339b) | nambah kafka |

### API, pesan, dan test yang dapat dijelaskan

- **API:** `POST /assets` pada App B untuk menambahkan data inventaris alat.
- **Pesan:** Event Kafka `asset_created` pada topic `asset-events` untuk pengiriman data inventaris dari App B ke App A.
- **Test:** Pengujian integrasi Kafka Producer App B dan Kafka Consumer App A, termasuk penerimaan event inventaris dan deduplikasi Inbox ketika event yang sama diterima kembali.

## 3. Koordinasi pekerjaan kelompok

- Dimas mengembangkan paket transaksi peminjaman dan frontend mahasiswa.
- Anisa mengembangkan implementasi dasar paket integrasi Kafka.
- Dimas kemudian melanjutkan sisa integrasi dan keandalan sistem, integrasi frontend operator, serta deployment Docker.
- Kedua anggota menggunakan satu repository kelompok dan perlu memahami alur integrasi.


## 4. Catatan kontribusi

Kontribusi dicatat berdasarkan pekerjaan yang benar-benar dilakukan, fitur/file yang dihasilkan, riwayat commit/PR, dan bukti pengujian. Pekerjaan lanjutan dicatat pada anggota yang mengerjakannya, bukan hanya berdasarkan pembagian tugas awal. Jumlah commit tidak digunakan sebagai satu-satunya ukuran kontribusi.
