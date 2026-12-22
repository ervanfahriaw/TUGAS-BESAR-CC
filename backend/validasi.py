"""Pemeriksaan input. Setiap fungsi mengembalikan (data_bersih, pesan_error_per_kolom)."""

import math
import re
from urllib.parse import urlsplit

POLA_NIM = re.compile(r"[0-9]{10,15}")
TAHAP_PENILAIAN = ("portofolio", "wawancara")


def _teks(data, kolom):
    nilai = data.get(kolom)
    return nilai.strip() if isinstance(nilai, str) else ""


def _link_valid(link):
    if len(link) > 500 or any(c.isspace() for c in link):
        return False
    try:
        bagian = urlsplit(link)
    except ValueError:
        return False
    return bagian.scheme in ("http", "https") and bool(bagian.netloc)


def cek_pendaftaran(data):
    error = {}
    nama = _teks(data, "nama")
    nim = _teks(data, "nim")
    link = _teks(data, "portfolio_url")
    alasan = _teks(data, "alasan")
    division_id = data.get("division_id")

    if not 3 <= len(nama) <= 80:
        error["nama"] = "Nama diisi 3 sampai 80 huruf, ya."
    if not POLA_NIM.fullmatch(nim):
        error["nim"] = "NIM berisi 10 sampai 15 angka."
    # bool termasuk turunan int di Python, jadi harus ditolak terpisah
    if not isinstance(division_id, int) or isinstance(division_id, bool):
        error["division_id"] = "Pilih dulu divisinya."
    if not _link_valid(link):
        error["portfolio_url"] = "Link portofolio diawali http:// atau https://."
    if len(alasan) > 500:
        error["alasan"] = "Alasan maksimal 500 huruf."

    bersih = {
        "nama": nama,
        "nim": nim,
        "division_id": division_id,
        "portfolio_url": link,
        "alasan": alasan,
    }
    return bersih, error


def cek_penilaian(data):
    error = {}
    tahap = _teks(data, "tahap").lower()
    catatan = _teks(data, "catatan")
    nilai = data.get("nilai")

    if tahap not in TAHAP_PENILAIAN:
        error["tahap"] = "Tahap penilaian: portofolio atau wawancara."
    angka = isinstance(nilai, (int, float)) and not isinstance(nilai, bool)
    if not angka or not math.isfinite(nilai) or not 0 <= nilai <= 100:
        error["nilai"] = "Nilai berupa angka 0 sampai 100."
    if len(catatan) > 500:
        error["catatan"] = "Catatan maksimal 500 huruf."

    return {"tahap": tahap, "nilai": nilai, "catatan": catatan}, error
