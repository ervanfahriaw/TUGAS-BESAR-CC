"""Merangkum hasil k6 di tests/hasil/ menjadi tabel Markdown (median tiap skenario).

Nama file: <jumlah>replika_run<ke>.json, misalnya 2replika_run1.json
Jalankan: python tests/rekap_k6.py
"""
import json
import pathlib
import re
import statistics

HASIL = pathlib.Path(__file__).parent / "hasil"


def baca():
    per_replika = {}
    for berkas in sorted(HASIL.glob("*replika_run*.json")):
        cocok = re.fullmatch(r"(\d+)replika_run\d+", berkas.stem)
        if cocok:
            data = json.loads(berkas.read_text(encoding="utf-8"))
            per_replika.setdefault(int(cocok.group(1)), []).append(data)
    return dict(sorted(per_replika.items()))


def selisih(nilai, acuan):
    return f"{(nilai - acuan) / acuan * 100:+.0f}%"


def main():
    semua = baca()
    if not semua:
        raise SystemExit("Belum ada file hasil di tests/hasil/")

    baris = [
        "| Replika backend | Jumlah uji | Throughput (RPS) | p(95) latency | Error rate | Target p(95) < 300 ms | Perubahan RPS | Perubahan p(95) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    acuan = None
    for jumlah, daftar in semua.items():
        rps = statistics.median(d["rps"] for d in daftar)
        p95 = statistics.median(d["latency_p95_ms"] for d in daftar)
        error = statistics.median(d["error_rate"] for d in daftar)
        if acuan is None:
            acuan = (rps, p95)
            naik = turun = "acuan"
        else:
            naik, turun = selisih(rps, acuan[0]), selisih(p95, acuan[1])
        status = "Lolos" if p95 < 300 else "Belum lolos"
        baris.append(
            f"| {jumlah} | {len(daftar)} | {rps:.0f} | {p95:.0f} ms | {error * 100:.2f}% | {status} | {naik} | {turun} |"
        )

    tabel = "\n".join(baris)
    (HASIL / "rekap.md").write_text(tabel + "\n", encoding="utf-8", newline="\n")
    print(tabel)


if __name__ == "__main__":
    main()
