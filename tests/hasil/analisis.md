# Analisis hasil stress test

Angka lengkapnya ada di [rekap.md](rekap.md). Semua angka di bawah adalah median dari 3 kali uji.

## Kondisi uji

- Laptop i3-10105F (4 core, 8 thread), RAM 16 GB. k6, Nginx, dan backend berjalan di laptop yang sama.
- Tiap replika backend dibatasi 0,5 CPU dan 256 MB.
- Beban naik bertahap sampai 100 pengguna virtual dengan jeda 0,1 detik, sekitar 2 menit.
- Isi request: 95% membaca data, 5% daftar lalu hapus.

## Yang terlihat

- **1 replika kewalahan.** CPU-nya sekitar 49% dari batas 50%, dan p(95) 652 ms, di atas target 300 ms.
- **2 replika sudah cukup untuk lolos target.** Throughput naik dari 236 ke 437 RPS (+85%), p(95) turun dari 652 ke 186 ms.
- **3 dan 4 replika hanya naik sedikit** (493 dan 508 RPS). Ini karena bebannya yang terbatas. Kira-kira RPS = jumlah pengguna virtual / (jeda + latency rata-rata). Rata-rata selama uji ada sekitar 66 pengguna virtual (karena ada tahap naik dan turun), jadi pada 4 replika hitungannya 66 / (0,1 + 0,033) = sekitar 500 RPS.
- **3 dan 4 replika setara.** Selisih p(95) keduanya (201 dan 180 ms) lebih kecil daripada selisih antar uji pada skenario yang sama.
- **Error 0%** di semua skenario.

## Letak hambatan

Pada 1 dan 2 replika, hambatannya CPU backend karena pemakaiannya menempel di batas 0,5 CPU. Pada 3 dan 4 replika tidak semua backend terpakai penuh. Pemakaian CPU dicatat sekali di detik ke-85 tiap uji (file `*_cpu.txt`), jadi ini gambaran sesaat.

Pada 4 replika, median latency hanya sekitar 3 ms tetapi p(95) 180 ms. Penyebab sebagian request yang lambat itu belum kami selidiki.

## Catatan pengulangan

Uji pertama dijalankan saat browser masih terbuka dan RAM hampir penuh. Hasilnya lebih lambat:

| Replika | RPS | p(95) |
|---|---|---|
| 1 | 240 | 563 ms |
| 2 | 375 | 370 ms |
| 3 | 430 | 306 ms |
| 4 | 439 | 299 ms |

Uji diulang setelah aplikasi lain ditutup, dengan skrip dan beban yang sama persis. Yang dipakai di laporan adalah hasil ulangan. Jadi angka ini bergantung pada kondisi laptop saat diuji.
