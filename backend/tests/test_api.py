import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import create_app  # noqa: E402

ACARA, HUMAS, DOKUMENTASI = 1, 2, 5


class TesApi(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.folder.name, "tes.db")
        self.app = create_app(self.db_path)
        self.client = self.app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    # --- alat bantu ---

    def isian(self, **ubah):
        data = {
            "nama": "Dimas Pratama",
            "nim": "1010120000001",
            "division_id": ACARA,
            "portfolio_url": "https://contoh.com/dimas",
            "alasan": "Ingin belajar mengurus acara",
        }
        data.update(ubah)
        return data

    def daftar(self, **ubah):
        respons = self.client.post("/register", json=self.isian(**ubah))
        self.assertEqual(respons.status_code, 201, respons.get_json())
        return respons.get_json()["data"]["id"]

    def beri_nilai(self, calon_id, tahap, nilai, client=None):
        return (client or self.client).put(
            f"/candidates/{calon_id}/score", json={"tahap": tahap, "nilai": nilai}
        )

    def status(self, calon_id):
        return self.client.get(f"/candidates/{calon_id}").get_json()["data"]["status"]

    # --- dasar ---

    def test_health_menyertakan_id_kontainer(self):
        respons = self.client.get("/health")
        self.assertEqual(respons.status_code, 200)
        self.assertEqual(respons.headers["X-Handled-By"], respons.get_json()["handled_by"])

    def test_divisi_awal_tidak_dobel_walau_app_dibuat_dua_kali(self):
        create_app(self.db_path)
        data = self.client.get("/divisions").get_json()["data"]
        self.assertEqual(len(data), 5)
        self.assertEqual(data[0]["jumlah_pendaftar"], 0)
        self.assertEqual(data[0]["jumlah_lolos"], 0)

    # --- pendaftaran dan validasi ---

    def test_daftar_berhasil(self):
        calon_id = self.daftar()
        data = self.client.get(f"/candidates/{calon_id}").get_json()["data"]
        self.assertEqual(data["status"], "Terdaftar")
        self.assertEqual(data["divisi"], "Acara")

    def test_validasi_menyebut_kolom_yang_salah(self):
        respons = self.client.post(
            "/register",
            json={"nama": "Al", "nim": "12ab", "division_id": "1", "portfolio_url": "javascript:alert(1)"},
        )
        self.assertEqual(respons.status_code, 400)
        self.assertEqual(
            set(respons.get_json()["fields"]), {"nama", "nim", "division_id", "portfolio_url"}
        )

    def test_divisi_tidak_ada(self):
        for division_id in (99, 0, -1, 10**30, True):
            respons = self.client.post("/register", json=self.isian(division_id=division_id))
            self.assertEqual(respons.status_code, 400, division_id)

    def test_body_bukan_json(self):
        for isi in ("bukan json", "[1, 2]"):
            respons = self.client.post("/register", data=isi, content_type="application/json")
            self.assertEqual(respons.status_code, 400)

    def test_nim_ganda(self):
        self.daftar()
        respons = self.client.post("/register", json=self.isian(nama="Orang Lain"))
        self.assertEqual(respons.status_code, 409)

    # --- daftar, filter, ubah, hapus ---

    def test_filter_dan_pencarian(self):
        self.daftar()
        self.daftar(nama="Sari Ayu", nim="1010120000002", division_id=HUMAS)

        def nama(query):
            return [c["nama"] for c in self.client.get("/candidates" + query).get_json()["data"]]

        self.assertEqual(nama(""), ["Sari Ayu", "Dimas Pratama"])
        self.assertEqual(nama(f"?division={HUMAS}"), ["Sari Ayu"])
        self.assertEqual(nama("?status=Terdaftar&q=dimas"), ["Dimas Pratama"])
        self.assertEqual(nama("?q=%25"), [])

    def test_filter_tidak_valid(self):
        for query in ("?division=abc", "?division=99", "?status=Ngawur"):
            self.assertEqual(self.client.get("/candidates" + query).status_code, 400, query)

    def test_ubah_data(self):
        calon_id = self.daftar()
        respons = self.client.put(f"/candidates/{calon_id}", json=self.isian(nama="Dimas P."))
        self.assertEqual(respons.status_code, 200)
        self.assertEqual(respons.get_json()["data"]["nama"], "Dimas P.")

    def test_ubah_ke_nim_orang_lain(self):
        self.daftar()
        kedua = self.daftar(nim="1010120000002")
        respons = self.client.put(f"/candidates/{kedua}", json=self.isian())
        self.assertEqual(respons.status_code, 409)

    def test_divisi_terkunci_setelah_dinilai(self):
        calon_id = self.daftar()
        self.beri_nilai(calon_id, "portofolio", 80)
        respons = self.client.put(f"/candidates/{calon_id}", json=self.isian(division_id=HUMAS))
        self.assertEqual(respons.status_code, 409)

    def test_hapus(self):
        calon_id = self.daftar()
        self.assertEqual(self.client.delete(f"/candidates/{calon_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/candidates/{calon_id}").status_code, 404)

    def test_tidak_ditemukan(self):
        self.assertEqual(self.client.get("/candidates/999").status_code, 404)
        self.assertEqual(self.client.put("/candidates/999", json=self.isian()).status_code, 404)
        self.assertEqual(self.beri_nilai(999, "portofolio", 80).status_code, 404)
        self.assertIn("error", self.client.get("/tidak-ada").get_json())

    def test_metode_salah_dijawab_json(self):
        respons = self.client.delete("/divisions")
        self.assertEqual(respons.status_code, 405)
        self.assertIn("handled_by", respons.get_json())

    # --- alur penilaian ---

    def test_alur_sampai_lolos(self):
        calon_id = self.daftar()
        self.beri_nilai(calon_id, "portofolio", 80)
        self.assertEqual(self.status(calon_id), "Wawancara")
        data = self.beri_nilai(calon_id, "wawancara", 90).get_json()["data"]
        self.assertEqual(data["status"], "Lolos")
        self.assertEqual(data["nilai_akhir"], 86)

    def test_batas_nilai(self):
        pas = self.daftar()
        self.beri_nilai(pas, "portofolio", 60)
        self.assertEqual(self.status(pas), "Wawancara")
        self.beri_nilai(pas, "wawancara", 85)  # 0,4*60 + 0,6*85 = 75
        self.assertEqual(self.status(pas), "Lolos")

        kurang = self.daftar(nim="1010120000002")
        self.beri_nilai(kurang, "portofolio", 59.9)
        self.assertEqual(self.status(kurang), "Belum Lolos")

    def test_gagal_di_wawancara(self):
        calon_id = self.daftar()
        self.beri_nilai(calon_id, "portofolio", 70)
        self.beri_nilai(calon_id, "wawancara", 60)
        self.assertEqual(self.status(calon_id), "Belum Lolos")

    def test_urutan_tahap(self):
        calon_id = self.daftar()
        self.assertEqual(self.beri_nilai(calon_id, "wawancara", 80).status_code, 409)
        self.beri_nilai(calon_id, "portofolio", 80)
        self.assertEqual(self.beri_nilai(calon_id, "portofolio", 90).status_code, 409)

    def test_nilai_tidak_valid(self):
        calon_id = self.daftar()
        for nilai in (-1, 101, "80", True, None, float("nan")):
            self.assertEqual(self.beri_nilai(calon_id, "portofolio", nilai).status_code, 400, nilai)
        self.assertEqual(self.beri_nilai(calon_id, "lainnya", 80).status_code, 400)

    def test_kuota_penuh_jadi_cadangan(self):
        # kuota Dokumentasi = 2
        hasil = []
        for i in range(3):
            calon_id = self.daftar(nim=f"101012000000{i}", division_id=DOKUMENTASI)
            self.beri_nilai(calon_id, "portofolio", 90)
            self.beri_nilai(calon_id, "wawancara", 90)
            hasil.append(self.status(calon_id))
        self.assertEqual(hasil, ["Lolos", "Lolos", "Cadangan"])

    def test_kuota_aman_saat_dinilai_bersamaan(self):
        ids = []
        for i in range(8):
            calon_id = self.daftar(nim=f"10101200000{i:02d}", division_id=DOKUMENTASI)
            self.beri_nilai(calon_id, "portofolio", 90)
            ids.append(calon_id)

        def nilai(calon_id):
            return self.beri_nilai(calon_id, "wawancara", 90, self.app.test_client()).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(nilai, ids)), [200] * 8)

        hasil = [self.status(i) for i in ids]
        self.assertEqual(hasil.count("Lolos"), 2)
        self.assertEqual(hasil.count("Cadangan"), 6)


if __name__ == "__main__":
    unittest.main()
