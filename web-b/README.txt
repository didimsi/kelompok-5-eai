LABDESK — WEB B | KELOMPOK 5 EAI (Revisi 2)
Sistem Inventaris dan Peminjaman Alat Laboratorium Komputer
=========================================================

INSTALASI
1. Ekstrak ZIP, lalu salin isi folder web-b ke:
       D:\kelompok-5-eai\web-b
   Timpa index.html, style.css, app.js, config.js, README.txt.
   Pastikan index.html langsung berada di web-b, bukan web-b\web-b.
   Cadangkan file frontend lama bila masih diperlukan.
2. Di PowerShell, dari folder utama proyek jalankan:
       docker compose up -d web-b
   App B harus aktif pada port 8002. Docker Compose menggunakan bind
   mount folder web-b sehingga tidak perlu build ulang.
3. Kunjungi http://localhost:5501 lalu tekan Ctrl+F5.
4. Login kembali dengan LAB_OPERATOR_ID dan LAB_OPERATOR_PASSWORD
   yang sudah dikonfigurasi di .env. Frontend menghapus token versi lama.
   Jangan menyimpan kata sandi atau token di kode sumber.

RUTE API (SESUAI FILE operator_api.py DAN main.py)
- POST /operator/login         {"username": "...", "password": "..."}
- GET  /operator/me            Verifikasi role operator
- GET  /operator/loans          Daftar LoanRequest
- GET  /operator/assets         Daftar Asset
- PUT  /operator/loans/{loan_id}/action
         {"action":"approve"}  Setujui
         {"action":"reject"}   Tolak
         {"action":"handover"} Serahkan
         {"action":"cancel"}   Batalkan
- POST /assets                 Tambah inventaris sesuai AssetCreate
- POST /operator/logout        Hapus sesi di App B
Semua endpoint terlindungi memakai tepat satu header:
    Authorization: Bearer <access_token>
Token disimpan di sessionStorage tab browser, bukan di source code.
Sesi dapat kedaluwarsa setelah 8 jam atau ketika App B dimulai ulang;
login kembali ketika API memberi status 401.

CARA KERJA
- Ringkasan jumlah pengajuan dan jenis alat.
- Pengajuan: setujui, tolak, serahkan, atau batalkan sesuai status.
- Inventaris: tampilkan informasi alat dan tambahkan inventaris baru.
- Riwayat: transaksi diserahkan, ditolak, dibatalkan, dan status akhir lain.
- Status dan stok diperoleh dari backend; tidak ada data simulasinya
  dalam frontend, dan tidak ada perubahan database langsung dari JS.
- Tombol pembatalan ditampilkan untuk pending dan approved berdasarkan
  kontrak event sebelumnya. Backend tetap menentukan transisi yang sah.
- Aksi ditolak backend (misalnya HTTP 409) akan menampilkan pesan asli.
- App A tetap menerima pembaruan status melalui integrasi yang ada.

PEMECAHAN MASALAH
- Login ditolak: pastikan ID/password sesuai .env dan App B healthy.
- Sesi kedaluwarsa: masuk ulang; sesi di backend memang berbasis memori.
- Koneksi gagal: pastikan App B port 8002 aktif dan CORS menerima port 5501.
- Status App A belum berubah: periksa kafka-outbox dan kafka-consumer.
- Tidak perlu menghapus database, volume, atau memindahkan file Python.
- Jika port API berubah, edit api di config.js.

VERIFIKASI
Versi ini telah diperiksa sintaksnya dan diuji menggunakan API/DOM simulasi
yang mengikuti rute, header, JSON, dan respons yang diberikan pengguna.
Pengujian meliputi login, /me, daftar loan/inventaris, approve, reject,
handover, cancel, tambah aset, logout server, dan penanganan token kedaluwarsa.
Backend nyata di laptop pengguna dan tampilan browser aktual belum diuji.
