<<<<<<< HEAD
# campus-task-tracker
=======
# Campus Task Tracker

Prototipe Tugas 11 untuk mencatat tugas kuliah. Browser memuat antarmuka HTML, CSS dan JavaScript, lalu memanggil API JSON melalui HTTP pada origin yang sama. Backend Python memakai SQLite untuk praktikum satu mesin.

## Menjalankan aplikasi

Butuh Python 3.10 atau lebih baru. Dari folder proyek, jalankan:

```bash
python3 backend/server.py
```

Buka http://127.0.0.1:8000. Daftar, masuk, tambah tugas, ubah status, cari atau filter, lalu keluar. File `tracker.sqlite3` dibuat saat pertama dijalankan. Gunakan akun dan data fiktif.

Pada Linux, jalankan pemeriksaan dari terminal kedua:

```bash
bash scripts/cek-ec2.sh --health
```

Hilangkan `--health` jika hanya perlu memeriksa instance. Di EC2 gunakan console SSH. Untuk membuka UI di laptop tanpa menerbitkan port aplikasi, gunakan tunnel SSH:

```bash
ssh -i kunci-kelompok.pem -L 8000:127.0.0.1:8000 ubuntu@IP_PUBLIK_EC2
```

Jalankan server dari dalam sesi SSH dan buka URL localhost di laptop. Gunakan port lokal 8001 sebagai pengganti angka 8000 pertama jika port tersebut dipakai aplikasi lain.

## API

| HTTP | Path | Fungsi |
| --- | --- | --- |
| GET | `/api/health` | Memeriksa proses API |
| POST | `/api/register` | Membuat pengguna |
| POST | `/api/login` | Membuat sesi |
| GET | `/api/me` | Mengambil pengguna yang sedang masuk |
| GET | `/api/tasks` | Menampilkan tugas pengguna |
| POST | `/api/tasks` | Menambah tugas |
| PATCH | `/api/tasks/{id}` | Mengubah status tugas milik pengguna |
| POST | `/api/logout` | Menghapus sesi |

## Pengumpulan

Ekstrak folder proyek lalu unggah isinya ke repositori GitHub kelompok. Isi URL repositori di lembar jawaban dan unggah ZIP kode ke LMS. File database, kredensial, dan kunci AWS tidak termasuk dalam repositori.

Prototipe ini ditujukan untuk satu proses pada satu mesin dan pengujian via loopback atau tunnel SSH. Rancangan multi-AZ memakai backend stateless dengan data dan sesi pada lapisan data bersama jika layanan itu sudah tersedia. SQLite lokal di tiap replika akan menghasilkan data yang berbeda, sehingga prototipe ini perlu adaptasi sebelum diskalakan.
>>>>>>> ebde380 (init)
