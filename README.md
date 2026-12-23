# Rekrutmen & Seleksi Panitia Kampus

Tugas Besar UAS mata kuliah Cloud Computing & Containerization, topik nomor 9.

Aplikasi web untuk mendaftar jadi panitia kampus. Calon panitia memilih divisi dan menyertakan tautan portofolio, lalu tim seleksi menilai dan menentukan siapa yang lolos. Aplikasinya berjalan di Docker, backend-nya bisa ditambah replikanya, diuji bebannya dengan k6, dan ter-deploy otomatis lewat Jenkins.

## Anggota kelompok

| Nama | NIM | Peran |
|---|---|---|
| Ervan Fahri A. W. | 101012300308 | Jenkins CI/CD dan dokumentasi |
| Ali Ridho Rizky Lumintu | 101012580022 | Backend |
| M Alfian Nur Shidiq | 101012330090 | Docker, Nginx, dan k6 |
| Nabila Sintya Wardhani | 101012300228 | Frontend |

## Video demo

[Tonton di YouTube](https://youtu.be/Cefpy7MDoqs) (7 menit 46 detik)

Video ini direkam dengan skrip otomatis: skrip menggerakkan kursor dan mengetik perintah, sementara aplikasi, k6, dan Jenkins berjalan sungguhan. Penjelasannya lewat teks di layar. Bagian yang menunggu lama dipercepat 4x dan diberi tanda.

## Fitur

- Daftar jadi panitia, lihat daftar calon, ubah data, dan hapus.
- Penilaian dua tahap (portofolio lalu wawancara) dengan status otomatis.
- Kuota per divisi. Kalau sudah penuh, calon berikutnya masuk Cadangan.
- Pencarian, filter divisi, dan filter status.
- Panel "Dilayani oleh" yang menunjukkan kontainer mana yang menjawab.

## Arsitektur

```mermaid
flowchart LR
    browser["Browser"] -->|"port 8080"| nginx
    subgraph net["network app-net (bridge)"]
        k6["k6<br/>hanya saat uji beban"] --> nginx
        nginx["nginx<br/>file tampilan + load balancer"]
        nginx -->|"round robin"| b1["backend 1<br/>Flask + gunicorn"]
        nginx --> b2["backend 2"]
        nginx --> bn["backend N"]
    end
    b1 --> vol
    b2 --> vol
    bn --> vol
    vol[("volume event-recruitment-data<br/>/data/panitia.db (SQLite)")]
```

- Hanya Nginx yang membuka port ke laptop. Backend tidak punya `ports`, jadi replikanya bisa ditambah tanpa bentrok.
- Antar kontainer saling memanggil dengan nama service, tidak ada alamat IP kontainer di konfigurasi. Nginx bertanya ke DNS bawaan Docker (`127.0.0.11`) setiap 2 detik, jadi replika baru langsung dikenali tanpa restart.
- Data disimpan di named volume, di luar kontainer.
- Setiap respons membawa header `X-Handled-By` berisi ID kontainer backend.

## Struktur folder

| Folder atau file | Isi |
|---|---|
| `backend/` | REST API (Python, Flask) dan unit test |
| `frontend/` | Tampilan web (HTML, CSS, JavaScript) |
| `nginx/` | Konfigurasi load balancer |
| `docker-compose.yml` | Service nginx, backend, dan k6 |
| `tests/` | Skrip stress test, pengecekan distribusi, dan hasilnya |
| `jenkins/` | Server Jenkins untuk CI/CD |
| `Jenkinsfile` | Tahapan pipeline |

## Cara menjalankan

Yang dibutuhkan: Git dan Docker Desktop (sudah dinyalakan).

```powershell
git clone https://github.com/ervanfahriaw/TUGAS-BESAR-CC.git
cd TUGAS-BESAR-CC
docker compose up -d --build --scale backend=2
```

Buka http://localhost:8080.

| Keperluan | Perintah |
|---|---|
| Lihat kontainer | `docker compose ps` |
| Lihat log | `docker compose logs -f backend nginx` |
| Tambah replika | `docker compose up -d --scale backend=3` |
| Cek pembagian request | `powershell -ExecutionPolicy Bypass -File tests\cek_distribusi.ps1` |
| Jalankan unit test (22 test) | `docker build --no-cache-filter test --target test backend` |
| Matikan aplikasi | `docker compose down` |

Jangan pakai `docker compose down -v`, karena opsi `-v` ikut menghapus volume beserta datanya.

## Alur seleksi

```mermaid
flowchart LR
    A["Terdaftar"] -->|"nilai portofolio >= 60"| B["Wawancara"]
    A -->|"nilai portofolio < 60"| X["Belum Lolos"]
    B -->|"nilai akhir >= 75 dan kuota ada"| L["Lolos"]
    B -->|"nilai akhir >= 75 tapi kuota penuh"| C["Cadangan"]
    B -->|"nilai akhir < 75"| X
```

Nilai akhir = 40% portofolio + 60% wawancara. Status dihitung oleh backend. Pengecekan kuota dan perubahan status dilakukan dalam satu transaksi database, supaya dua replika tidak meloloskan orang melebihi kuota.

| Divisi | ID | Kuota |
|---|---|---|
| Acara | 1 | 5 |
| Humas | 2 | 3 |
| Perlengkapan | 3 | 4 |
| Konsumsi | 4 | 3 |
| Dokumentasi | 5 | 2 |

## Daftar endpoint

Semua alamat diakses lewat `http://localhost:8080`.

| Method | Path | Fungsi | Kode |
|---|---|---|---|
| GET | `/health` | Cek layanan dan database | 200, 503 |
| GET | `/divisions` | Daftar divisi, kuota, dan jumlah lolos | 200 |
| GET | `/candidates?division=&status=&q=` | Daftar calon, bisa difilter | 200, 400 |
| GET | `/candidates/{id}` | Detail satu calon | 200, 404 |
| POST | `/register` | Daftar jadi panitia | 201, 400, 409 |
| PUT | `/candidates/{id}` | Ubah data pendaftar | 200, 400, 404, 409 |
| PUT | `/candidates/{id}/score` | Beri nilai portofolio atau wawancara | 200, 400, 404, 409 |
| DELETE | `/candidates/{id}` | Hapus pendaftaran | 200, 404 |

### Contoh

**Daftar** `POST /register`

```json
{
  "nama": "Dimas Pratama",
  "nim": "1000000001",
  "division_id": 1,
  "portfolio_url": "https://contoh.com/portofolio",
  "alasan": "Ingin belajar mengurus acara."
}
```

Jawaban `201` (dipersingkat):

```json
{
  "data": { "id": 58164, "nama": "Dimas Pratama", "status": "Terdaftar", "divisi": "Acara" },
  "handled_by": "7f3ea68d7463"
}
```

**Beri nilai** `PUT /candidates/{id}/score`

```json
{ "tahap": "wawancara", "nilai": 90, "catatan": "Komunikatif" }
```

Untuk calon dengan nilai portofolio 80, jawabannya `200` dengan `nilai_akhir` 86 dan status `Lolos`.

**Isian salah** (`400`):

```json
{
  "error": "Ada isian yang belum pas.",
  "fields": {
    "nama": "Nama diisi 3 sampai 80 huruf, ya.",
    "nim": "NIM berisi 10 sampai 15 angka.",
    "portfolio_url": "Link portofolio diawali http:// atau https://."
  },
  "handled_by": "7f3ea68d7463"
}
```

**NIM ganda** (`409`): `"NIM ini sudah terdaftar. Coba cek lagi, ya."`

**Tidak ditemukan** (`404`): `"Calon panitia tidak ditemukan."`

## Load balancing

Nginx membagi request secara round robin ke semua replika backend. Hasil pengujian:

- 3 replika, 30 request: terbagi 10, 10, dan 10.
- Skala diubah ke 1 lalu 2 tanpa restart Nginx: request tetap terbagi rata.

## Stress test k6

```powershell
docker compose run --rm k6 run /scripts/stress_test.js
```

Untuk mengulang seluruh perbandingan 1 sampai 4 replika (sekitar 27 menit, butuh Python):

```powershell
powershell -ExecutionPolicy Bypass -File tests\jalankan_benchmark.ps1
```

Beban naik bertahap sampai 100 pengguna virtual, dengan 95% request membaca data dan 5% menulis. Tiap replika dibatasi 0,5 CPU dan 256 MB. Angka di bawah adalah median dari 3 kali uji di laptop i3-10105F, RAM 16 GB.

| Replika | Throughput (RPS) | p(95) latency | Error rate | Target p(95) < 300 ms |
|---|---|---|---|---|
| 1 | 236 | 652 ms | 0% | Belum lolos |
| 2 | 437 | 186 ms | 0% | Lolos |
| 3 | 493 | 201 ms | 0% | Lolos |
| 4 | 508 | 180 ms | 0% | Lolos |

**Analisis singkat**

- Dengan 1 replika, backend sudah menempel di batas CPU-nya, sehingga request mengantre.
- Menambah jadi 2 replika menaikkan throughput 85% dan menurunkan p(95) 72%.
- Di 3 dan 4 replika kenaikannya kecil, karena beban 100 pengguna virtual tidak cukup untuk membuat semua replika penuh.
- k6, Nginx, dan backend berbagi laptop yang sama, jadi angkanya bergantung pada kondisi laptop saat diuji.

Analisis lengkap ada di [tests/hasil/analisis.md](tests/hasil/analisis.md).

Catatan setelan: gunicorn memakai 1 worker `sync` per kontainer. Dengan batas 0,5 CPU, 4 thread justru berebut jatah CPU dan throughput-nya jauh lebih rendah.

## Data tetap aman saat kontainer dihapus

```powershell
docker rm -f $(docker compose ps -q backend)
docker compose up -d --scale backend=2
```

Hasil pengujian:

| | Sebelum dihapus | Sesudah dinyalakan lagi |
|---|---|---|
| ID kontainer backend | `7f3ea68d7463`, `8d50293f005a` | `d644be689a6f`, `ddae1d617501` |
| Jumlah data | 3 | 3 |
| Isi data | Dimas (Lolos), Rani dan Bagas (Terdaftar) | sama persis |

Kontainernya baru, datanya tetap, karena database ada di volume `event-recruitment-data`. Selama belum ada backend yang menyala, Nginx menjawab `504`.

## CI/CD dengan Jenkins

```mermaid
flowchart LR
    push["git push ke main"] --> gh["GitHub"]
    gh -->|"webhook"| tunnel["cloudflared tunnel"]
    tunnel --> gate["gerbang (port 8082)"]
    gate --> jenkins["Jenkins"]
    jenkins --> s1["Checkout SCM"]
    s1 --> s2["Syntax & Integrity Test"]
    s2 --> s3["Build & Scale Deploy"]
    s3 --> s4["Health Check Verification"]
```

| Stage | Yang dikerjakan |
|---|---|
| Checkout SCM | Mengambil kode terbaru dari GitHub |
| Syntax & Integrity Test | Cek sintaks Python, unit test, dan cek file compose |
| Build & Scale Deploy | `docker compose up -d --build --scale backend=2` |
| Health Check Verification | `curl -f` ke `/health`, lalu pastikan yang menjawab minimal 2 kontainer |

Kalau satu stage gagal, stage berikutnya dilewati. Jadi kode yang rusak tidak sampai di-deploy dan aplikasi lama tetap jalan.

### Menyiapkan Jenkins

1. Nyalakan Jenkins, lalu buka http://localhost:8081.
   ```powershell
   docker compose -f jenkins/docker-compose.yml up -d --build
   docker compose -f jenkins/docker-compose.yml exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
   ```
2. Buat akun admin. Plugin yang dibutuhkan sudah terpasang dari image.
3. Buat Personal Access Token GitHub khusus repo ini (Contents: Read-only), lalu simpan di Jenkins > Credentials.
4. Buat job Pipeline from SCM ke repo ini, branch `*/main`, dengan trigger **GitHub hook trigger for GITScm polling**. Jalankan **Build Now** satu kali.
5. Buka tunnel, lalu pasang webhook di GitHub ke `https://<alamat-tunnel>/github-webhook/` dengan secret yang sama seperti di Jenkins.
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8082
   ```

Tunnel diarahkan ke "gerbang" (port 8082) yang hanya meneruskan alamat webhook. Halaman Jenkins sendiri cuma bisa dibuka dari laptop. Ini penting karena Jenkins punya akses ke Docker di laptop. Alamat tunnel gratis berubah setiap dijalankan ulang, jadi alamat di webhook perlu diganti lagi.

Token dan password hanya disimpan di Jenkins, tidak ada di repo.
