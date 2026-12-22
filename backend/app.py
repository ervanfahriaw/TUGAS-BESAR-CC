"""REST API rekrutmen dan seleksi panitia kampus."""

import os
import socket
import sqlite3
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException

from db import buka_koneksi, siapkan_database
from validasi import cek_pendaftaran, cek_penilaian

# Di dalam Docker, hostname = ID kontainer
CONTAINER_ID = socket.gethostname()

SEMUA_STATUS = ("Terdaftar", "Wawancara", "Lolos", "Cadangan", "Belum Lolos")

BATAS_PORTOFOLIO = 60
BATAS_AKHIR = 75
BOBOT_PORTOFOLIO = 0.4
BOBOT_WAWANCARA = 0.6

QUERY_CALON = """
    SELECT c.*, d.nama AS divisi
    FROM candidates c
    JOIN divisions d ON d.id = c.division_id
"""


def sekarang():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def jawab(kode=200, **isi):
    """Semua respons JSON menyertakan ID kontainer yang melayani."""
    return jsonify(**isi, handled_by=CONTAINER_ID), kode


def gagal(kode, pesan, fields=None):
    isi = {"error": pesan}
    if fields:
        isi["fields"] = fields
    return jawab(kode, **isi)


def create_app(db_path=None):
    app = Flask(__name__)
    app.json.sort_keys = False
    app.json.ensure_ascii = False
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.config["DB_PATH"] = db_path or os.environ.get("DB_PATH", "/data/panitia.db")
    siapkan_database(app.config["DB_PATH"])

    def db():
        if "db" not in g:
            g.db = buka_koneksi(app.config["DB_PATH"])
        return g.db

    @app.teardown_appcontext
    def tutup_db(_error):
        conn = g.pop("db", None)
        if conn is not None:
            if conn.in_transaction:
                conn.rollback()
            conn.close()

    @app.after_request
    def tandai_kontainer(respons):
        respons.headers["X-Handled-By"] = CONTAINER_ID
        respons.headers["Cache-Control"] = "no-store"
        return respons

    def cari_calon(calon_id):
        baris = db().execute(QUERY_CALON + " WHERE c.id = ?", (calon_id,)).fetchone()
        return dict(baris) if baris else None

    def divisi_ada(division_id):
        # angka di luar jangkauan SQLite jangan sampai masuk ke query
        if not 0 < division_id < 2**31:
            return False
        return db().execute("SELECT 1 FROM divisions WHERE id = ?", (division_id,)).fetchone() is not None

    def baca_json():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else None

    @app.get("/health")
    def health():
        try:
            db().execute("SELECT 1 FROM divisions LIMIT 1").fetchone()
        except sqlite3.Error:
            return jawab(503, status="database bermasalah")
        return jawab(status="ok")

    @app.get("/divisions")
    def daftar_divisi():
        baris = db().execute(
            """
            SELECT d.id, d.nama, d.deskripsi, d.kuota,
                   COUNT(c.id) AS jumlah_pendaftar,
                   COALESCE(SUM(c.status = 'Lolos'), 0) AS jumlah_lolos
            FROM divisions d
            LEFT JOIN candidates c ON c.division_id = d.id
            GROUP BY d.id
            ORDER BY d.id
            """
        ).fetchall()
        return jawab(data=[dict(b) for b in baris])

    @app.get("/candidates")
    def daftar_calon():
        syarat, nilai = [], []

        divisi = request.args.get("division", "").strip()
        if divisi:
            if not (divisi.isascii() and divisi.isdigit() and divisi_ada(int(divisi))):
                return gagal(400, "Divisi yang dipilih tidak dikenal.")
            syarat.append("c.division_id = ?")
            nilai.append(int(divisi))

        status = request.args.get("status", "").strip()
        if status:
            if status not in SEMUA_STATUS:
                return gagal(400, "Status tidak dikenal.")
            syarat.append("c.status = ?")
            nilai.append(status)

        cari = request.args.get("q", "").strip()[:80]
        if cari:
            # % dan _ dianggap huruf biasa, bukan wildcard
            pola = "%" + cari.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            syarat.append("(c.nama LIKE ? ESCAPE '\\' OR c.nim LIKE ? ESCAPE '\\')")
            nilai += [pola, pola]

        sql = QUERY_CALON
        if syarat:
            sql += " WHERE " + " AND ".join(syarat)
        sql += " ORDER BY c.id DESC"
        data = [dict(b) for b in db().execute(sql, nilai).fetchall()]
        return jawab(data=data, total=len(data))

    @app.get("/candidates/<int:calon_id>")
    def detail_calon(calon_id):
        calon = cari_calon(calon_id)
        if calon is None:
            return gagal(404, "Calon panitia tidak ditemukan.")
        return jawab(data=calon)

    @app.post("/register")
    def daftar():
        data = baca_json()
        if data is None:
            return gagal(400, "Isi permintaan harus berupa JSON.")
        bersih, error = cek_pendaftaran(data)
        if "division_id" not in error and not divisi_ada(bersih["division_id"]):
            error["division_id"] = "Divisi itu tidak ada."
        if error:
            return gagal(400, "Ada isian yang belum pas.", error)

        waktu = sekarang()
        try:
            hasil = db().execute(
                """
                INSERT INTO candidates
                    (nama, nim, division_id, portfolio_url, alasan, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bersih["nama"], bersih["nim"], bersih["division_id"],
                    bersih["portfolio_url"], bersih["alasan"], waktu, waktu,
                ),
            )
        except sqlite3.IntegrityError:
            return gagal(409, "NIM ini sudah terdaftar. Coba cek lagi, ya.")
        return jawab(201, data=cari_calon(hasil.lastrowid))

    @app.put("/candidates/<int:calon_id>")
    def ubah_calon(calon_id):
        data = baca_json()
        if data is None:
            return gagal(400, "Isi permintaan harus berupa JSON.")
        bersih, error = cek_pendaftaran(data)
        if "division_id" not in error and not divisi_ada(bersih["division_id"]):
            error["division_id"] = "Divisi itu tidak ada."
        if error:
            return gagal(400, "Ada isian yang belum pas.", error)

        conn = db()
        conn.execute("BEGIN IMMEDIATE")
        calon = cari_calon(calon_id)
        if calon is None:
            return gagal(404, "Calon panitia tidak ditemukan.")
        # pindah divisi setelah dinilai bisa membuat kuota divisi lain kelebihan
        if calon["status"] != "Terdaftar" and bersih["division_id"] != calon["division_id"]:
            return gagal(409, "Divisi tidak bisa diganti karena sudah mulai dinilai.")
        try:
            conn.execute(
                """
                UPDATE candidates
                SET nama = ?, nim = ?, division_id = ?, portfolio_url = ?, alasan = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    bersih["nama"], bersih["nim"], bersih["division_id"],
                    bersih["portfolio_url"], bersih["alasan"], sekarang(), calon_id,
                ),
            )
        except sqlite3.IntegrityError:
            return gagal(409, "NIM ini sudah dipakai pendaftar lain.")
        conn.execute("COMMIT")
        return jawab(data=cari_calon(calon_id))

    @app.put("/candidates/<int:calon_id>/score")
    def nilai_calon(calon_id):
        data = baca_json()
        if data is None:
            return gagal(400, "Isi permintaan harus berupa JSON.")
        bersih, error = cek_penilaian(data)
        if error:
            return gagal(400, "Ada isian yang belum pas.", error)

        # BEGIN IMMEDIATE mengunci penulisan, jadi dua replika tidak bisa
        # sama-sama mengambil sisa kuota yang cuma satu
        conn = db()
        conn.execute("BEGIN IMMEDIATE")
        calon = cari_calon(calon_id)
        if calon is None:
            return gagal(404, "Calon panitia tidak ditemukan.")

        nilai = bersih["nilai"]
        if bersih["tahap"] == "portofolio":
            if calon["status"] != "Terdaftar":
                return gagal(409, "Portofolio calon ini sudah pernah dinilai.")
            status = "Wawancara" if nilai >= BATAS_PORTOFOLIO else "Belum Lolos"
            conn.execute(
                "UPDATE candidates SET nilai_portofolio = ?, status = ?, catatan = ?, updated_at = ? WHERE id = ?",
                (nilai, status, bersih["catatan"], sekarang(), calon_id),
            )
        else:
            if calon["status"] != "Wawancara":
                return gagal(409, "Nilai wawancara hanya untuk calon yang statusnya Wawancara.")
            akhir = round(BOBOT_PORTOFOLIO * calon["nilai_portofolio"] + BOBOT_WAWANCARA * nilai, 2)
            status = "Belum Lolos"
            if akhir >= BATAS_AKHIR:
                sisa = conn.execute(
                    """
                    SELECT d.kuota - COUNT(c.id)
                    FROM divisions d
                    LEFT JOIN candidates c ON c.division_id = d.id AND c.status = 'Lolos'
                    WHERE d.id = ?
                    """,
                    (calon["division_id"],),
                ).fetchone()[0]
                status = "Lolos" if sisa > 0 else "Cadangan"
            conn.execute(
                """
                UPDATE candidates
                SET nilai_wawancara = ?, nilai_akhir = ?, status = ?, catatan = ?, updated_at = ?
                WHERE id = ?
                """,
                (nilai, akhir, status, bersih["catatan"], sekarang(), calon_id),
            )
        conn.execute("COMMIT")
        return jawab(data=cari_calon(calon_id))

    @app.delete("/candidates/<int:calon_id>")
    def hapus_calon(calon_id):
        hasil = db().execute("DELETE FROM candidates WHERE id = ?", (calon_id,))
        if hasil.rowcount == 0:
            return gagal(404, "Calon panitia tidak ditemukan.")
        return jawab(pesan="Data pendaftaran sudah dihapus.")

    @app.errorhandler(HTTPException)
    def error_http(e):
        pesan = {
            400: "Permintaannya tidak bisa dibaca.",
            404: "Alamat yang diminta tidak ada.",
            405: "Metode ini tidak didukung di alamat tersebut.",
            413: "Data yang dikirim terlalu besar.",
        }.get(e.code, e.description)
        respons, kode = gagal(e.code, pesan)
        if e.code == 405:
            respons.headers["Allow"] = ", ".join(e.valid_methods or [])
        return respons, kode

    @app.errorhandler(Exception)
    def error_server(e):
        app.logger.exception("Kesalahan tak terduga: %s", e)
        return gagal(500, "Server lagi bermasalah. Coba lagi sebentar.")

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5000)
