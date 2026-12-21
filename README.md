# Final Project EAI — Kelompok 5

**Sistem Peminjaman Alat Laboratorium Komputer**

Aplikasi A digunakan mahasiswa untuk mengajukan peminjaman alat, sedangkan Aplikasi B digunakan operator untuk mengelola inventaris dan memproses pengajuan. Kedua aplikasi terintegrasi menggunakan REST API, gRPC, RabbitMQ, dan Kafka, serta dijalankan secara lokal melalui Docker Compose.

## 1. Prasyarat

- Git
- Docker Desktop (Linux containers, WSL2 pada Windows jika diperlukan)
- Docker Compose v2
- Browser web
- Koneksi internet untuk mengunduh image dan dependency pada startup pertama

Python dan virtual environment tidak perlu diaktifkan secara manual jika seluruh layanan dijalankan melalui Docker.

## 2. Startup

Clone repository menggunakan URL GitHub Kelompok 5 (ganti URL_REPOSITORY dengan URL repo yang sebenarnya):

```powershell
git clone "URL_REPOSITORY" kelompok-5-eai
cd kelompok-5-eai
```

Jika repository sudah tersedia di laptop, cukup masuk ke folder proyek. Untuk Windows, file `.env` dibuat dari template `.env.example` yang tersedia di repository. Perintah berikut tidak akan menimpa konfigurasi lokal yang sudah ada:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Contoh konfigurasi `.env.example` untuk akun demo lokal:

```dotenv
LAB_STUDENT_ID=12345
LAB_STUDENT_NAME=Budi
LAB_DEMO_PASSWORD=Mahasiswa123!

LAB_OPERATOR_ID=operator
LAB_OPERATOR_PASSWORD=Operator123!
```

File `.env.example` dikumpulkan ke GitHub agar dosen dapat menjalankan aplikasi setelah clone. File `.env` hanya untuk konfigurasi lokal dan tidak dikumpulkan. Jangan menggunakan password contoh untuk sistem produksi.

Jalankan Docker Desktop, kemudian jalankan perintah berikut dari folder utama proyek:

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Pastikan backend dan broker siap digunakan, worker aktif, dan kedua UI dapat diakses. Service inisialisasi sekali jalan dapat berstatus Exited (0) apabila selesai dengan sukses. Muat data inventaris sintetis sesuai mekanisme seed yang tersedia.

Untuk menghentikan atau menjalankan kembali seluruh layanan tanpa menghapus database:

```powershell
docker compose stop
docker compose start
```

## 3. URL Aplikasi

| Layanan | URL |
| --- | --- |
| Web A — Peminjaman Mahasiswa | http://localhost:5500 |
| Web B — Inventaris Operator | http://localhost:5501 |
| Swagger API App A | http://localhost:8001/docs |
| Swagger API App B | http://localhost:8002/docs |
| RabbitMQ Management | http://localhost:15672 |

## 4. Akun Demo

| Role | Username / NIM | Password contoh |
| --- | --- | --- |
| Mahasiswa | 12345 | Mahasiswa123 |
| Operator | operator | Operator123 |

Kredensial di atas khusus demo lokal, sesuai contoh konfigurasi pada bagian Startup. Nama mahasiswa demo adalah Budi. 

## 5. Test

### Pengujian otomatis

Jika dependency pytest dan suite pengujian sudah tersedia, jalankan dari root repository:

```powershell
python -m pytest -q
```

Perintah ini merupakan contoh untuk suite pytest; sesuaikan dengan runner pengujian aktual di folder `tests/`. Hasil pengujian disimpan dalam dokumentasi proyek.

### Pengujian integrasi

1. Login sebagai mahasiswa pada Web A.
2. Pilih alat dan buat pengajuan peminjaman baru.
3. Login sebagai operator pada Web B.
4. Setujui pengajuan dan periksa pengurangan stok.
5. Serahkan alat dan periksa pembaruan status di Web A.

### Pengujian keandalan

- REST ketika App B tidak tersedia.
- gRPC availability check dan deadline.
- Worker RabbitMQ berhenti dan kembali aktif.
- Duplikasi pesan (idempotency).
- Retry dan Dead Letter Queue (DLQ).
- Kafka replay menggunakan consumer group dan read model terpisah.
- Restart aplikasi tanpa kehilangan data.
- Penolakan akses tanpa autentikasi atau role yang sesuai.

Bukti pengujian broker nyata dicatat secara terpisah dari hasil unit test.

## 6. Troubleshooting

| Masalah | Solusi |
| --- | --- |
| Website tidak dapat dibuka | Pastikan Docker Desktop berjalan dan periksa status service dengan `docker compose ps -a`. |
| API/katalog tidak tersedia | Periksa log backend dan koneksi App A ke App B. |
| Akun operator belum dikonfigurasi | Periksa `LAB_OPERATOR_ID` dan `LAB_OPERATOR_PASSWORD` pada `.env` serta pemetaan environment di Compose. |
| Pengajuan masih pending | Periksa queue RabbitMQ, worker App B, dan log dispatcher. |
| Status tidak diperbarui | Periksa Kafka, dispatcher Kafka App B, consumer Kafka App A, dan refresh UI. |
| Port sudah digunakan | Hentikan service atau container lama yang memakai port yang sama. |
| Perubahan image/kode belum terbaca | Jalankan `docker compose up -d --build` untuk membangun dan memperbarui container. |

Periksa status, nama service, serta log:

```powershell
docker compose ps -a
docker compose config --services
docker compose logs --tail 100
```

Restart worker peminjaman (gunakan nama service aktual jika berbeda):

```powershell
docker compose restart rabbitmq-consumer
```

Jangan menggunakan `docker compose down -v` untuk shutdown rutin karena volume database dapat terhapus.

### Panduan pengoperasian tambahan

- **Shutdown/aktifkan worker:** gunakan tombol OFF dan ON pada Web B, atau jalankan `docker compose stop rabbitmq-consumer` dan `docker compose start rabbitmq-consumer`. Broker RabbitMQ tetap berjalan.
- **Membaca DLQ:** buka http://localhost:15672, pilih Queues and Streams, pilih antrean DLQ, lalu gunakan Get messages dengan requeue agar pesan tidak terhapus.
- **Replay Kafka:** baca ulang event dengan consumer group baru dan offset earliest. Untuk replay aplikasi, gunakan database pengujian terpisah. Contoh inspeksi event:

```powershell
$group = "replay-test-" + (Get-Date -Format yyyyMMddHHmmss)
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 --topic loan.status.changed --group $group --from-beginning --timeout-ms 10000
```

- **Backup/restore SQLite:** hentikan seluruh layanan dengan `docker compose stop`. Salin snapshot database kedua aplikasi beserta file pendampingnya ke folder backup di luar Git. Untuk restore, backup keadaan saat ini terlebih dahulu, pastikan semua penulis berhenti, lalu pulihkan pasangan snapshot yang sesuai ke lokasi volume masing-masing. Periksa integritas database dan konsistensi pesan broker sebelum menjalankan `docker compose start`.
- **Rollback versi:** backup database, simpan perubahan lokal, hentikan layanan, pilih tag sebelumnya (misalnya `git switch --detach final-v1.0`), lalu jalankan `docker compose up -d --build`. Pastikan skema database kompatibel.

Backup/restore, replay dengan database terpisah, serta rollback belum dikonfirmasi melalui pengujian langsung pada versi final.
