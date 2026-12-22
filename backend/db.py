"""Urusan database: koneksi SQLite, pembuatan tabel, dan data awal."""

import sqlite3
import time

# (nama, deskripsi, kuota)
DIVISI_AWAL = [
    ("Acara", "Menyusun rundown dan memandu jalannya kegiatan", 5),
    ("Humas", "Publikasi dan komunikasi dengan pihak luar", 3),
    ("Perlengkapan", "Menyiapkan alat dan tempat", 4),
    ("Konsumsi", "Mengurus makan dan minum panitia serta tamu", 3),
    ("Dokumentasi", "Foto, video, dan arsip kegiatan", 2),
]

SKEMA = [
    """
    CREATE TABLE IF NOT EXISTS divisions (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        nama      TEXT NOT NULL UNIQUE,
        deskripsi TEXT NOT NULL,
        kuota     INTEGER NOT NULL CHECK (kuota >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS candidates (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        nama             TEXT NOT NULL,
        nim              TEXT NOT NULL UNIQUE,
        division_id      INTEGER NOT NULL REFERENCES divisions (id),
        portfolio_url    TEXT NOT NULL,
        alasan           TEXT NOT NULL DEFAULT '',
        status           TEXT NOT NULL DEFAULT 'Terdaftar',
        nilai_portofolio REAL,
        nilai_wawancara  REAL,
        nilai_akhir      REAL,
        catatan          TEXT NOT NULL DEFAULT '',
        created_at       TEXT NOT NULL,
        updated_at       TEXT NOT NULL
    )
    """,
]


def buka_koneksi(path):
    # isolation_level=None: transaksi kita atur sendiri pakai BEGIN
    conn = sqlite3.connect(path, timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def siapkan_database(path, percobaan=20):
    """Buat tabel dan isi divisi awal.

    Beberapa replika bisa menyala bersamaan dan berebut file yang sama,
    jadi kalau database sedang terkunci kita tunggu sebentar lalu coba lagi.
    """
    for ke in range(1, percobaan + 1):
        conn = None
        try:
            conn = buka_koneksi(path)
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("BEGIN IMMEDIATE")
            for perintah in SKEMA:
                conn.execute(perintah)
            conn.executemany(
                "INSERT OR IGNORE INTO divisions (nama, deskripsi, kuota) VALUES (?, ?, ?)",
                DIVISI_AWAL,
            )
            conn.execute("COMMIT")
            return
        except sqlite3.OperationalError:
            if ke == percobaan:
                raise
            time.sleep(0.25)
        finally:
            if conn is not None:
                conn.close()
