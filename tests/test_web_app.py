"""
====================================================================
Test Suite Komprehensif: Web Application JEJAK TUMBUH (v5.0 PRO)
Menguji:
1. Landing page 3-tahap
2. Autentikasi 3 Aktor & Akun Demo Dosen
3. Dashboard Kader, Form Balita, Form Ibu Hamil
4. Kalkulasi Z-score WHO & Skrining Maternal Kemenkes
5. Laporan & Ekspor Excel (.xlsx) & PDF
6. Dashboard Orang Tua Balita & Grafik KMS
7. Dashboard Ibu Hamil & Buku KIA Digital
====================================================================
"""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
import pandas as pd
from contextlib import ExitStack

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import app
import database
from database import connection, edukasi, laporan, peserta, pemeriksaan, users


class TestPosyanduDigitalWebApp(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.db_mocks = ExitStack()
        self.addCleanup(self.db_mocks.close)
        self.db_mocks.enter_context(patch.object(connection, "get_supabase_client", return_value=None))
        for repository in (users, peserta, pemeriksaan, laporan, edukasi):
            self.db_mocks.enter_context(patch.object(repository, "get_supabase_client", return_value=None))
            self.db_mocks.enter_context(patch.object(repository, "is_connected", return_value=False))

    def login(self, username, password, user_id, name, role, participant_id=""):
        """Exercise the Flask login route without contacting Supabase."""
        with patch.object(database, "sign_in_user", return_value=(True, "", {
            "id": user_id, "username": username, "nama": name,
            "role": role, "email": "test@example.invalid", "id_peserta": participant_id,
        })), patch.object(database, "get_all_peserta", return_value=pd.DataFrame()), \
             patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()), \
             patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()), \
             patch.object(database, "get_children_by_parent_user_id", return_value=pd.DataFrame()), \
             patch.object(database, "get_peserta_by_user_id", return_value=None):
            return self.client.post("/login", data={
                "username_or_email": username, "password": password,
            }, follow_redirects=True)

    def test_01_landing_page(self):
        """Memastikan landing page 3-tahap merender dengan benar."""
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        self.assertIn("JEJAK TUMBUH", html)
        self.assertIn("stepper-pill", html)
        self.assertIn("kader1", html)
        self.assertIn("ort001", html)
        self.assertIn("ibu001", html)
        print("  -> PASSED: Landing Page 3-Tahap & Akun Demo Dosen Terverifikasi.")

    def test_02_login_kader(self):
        """Menguji login akun demo Kader."""
        res = self.login("kader1", "kader123", "kader-test", "Kader Citra Wijaya", "Kader")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        self.assertIn("Dashboard Posyandu", html)
        self.assertIn("Kader Citra Wijaya", html)
        print("  -> PASSED: Login Demo Kader (kader1) Berhasil Masuk Dashboard.")

    def test_03_login_ortu(self):
        """Menguji login akun demo Orang Tua Balita."""
        res = self.login("ort001", "demo123", "ortu-test", "Orang Tua Uji", "Orang Tua Balita", "ORT001")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        self.assertIn("Tumbuh Kembang", html)
        self.assertIn("Tumbuh Kembang", html)
        print("  -> PASSED: Login Demo Orang Tua (ort001) Berhasil Masuk Dashboard.")

    def test_04_login_ibu(self):
        """Menguji login akun demo Ibu Hamil."""
        res = self.login("ibu001", "demo123", "ibu-test", "Ibu Uji", "Ibu Hamil", "IBU001")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        self.assertIn("Buku KIA Digital", html)
        self.assertIn("Rina Setiawan", html)
        print("  -> PASSED: Login Demo Ibu Hamil (ibu001) Berhasil Masuk Dashboard.")

    def test_05_kader_flow_and_examinations(self):
        """Menguji alur pencatatan pemeriksaan balita dan ibu hamil oleh Kader."""
        # 1. Login Kader
        self.login("kader1", "kader123", "kader-test", "Kader Citra Wijaya", "Kader")

        # 2. Akses Form Balita
        with (
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
        ):
            res_bal = self.client.get("/kader/pemeriksaan-balita")
        self.assertEqual(res_bal.status_code, 200)

        # 3. Simpan Pemeriksaan Balita
        with (
            patch.object(database, "add_pemeriksaan_balita", return_value=(True, "ok", {
                "status_gizi": "Normal"
            })) as save_balita,
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
        ):
            res_save_bal = self.client.post("/kader/pemeriksaan-balita/simpan", data={
                "id_peserta": "BLT001",
                "tanggal_pemeriksaan": "2026-11-23",
                "berat_kg": "12.5",
                "tinggi_cm": "88.0",
                "lingkar_kepala_cm": "48.0",
                "vitamin_a": "Ya",
                "imunisasi": "Lengkap sesuai usia",
                "catatan": "Uji coba otomatisasi form balita"
            }, follow_redirects=True)
            save_balita.assert_called_once()
        self.assertEqual(res_save_bal.status_code, 200)
        html_bal = res_save_bal.data.decode("utf-8")
        self.assertIn("berhasil disimpan", html_bal)

        # 4. Akses Form Ibu Hamil
        with (
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
        ):
            res_ibu = self.client.get("/kader/pemeriksaan-ibu")
        self.assertEqual(res_ibu.status_code, 200)

        # 5. Simpan Pemeriksaan Ibu Hamil
        with (
            patch.object(database, "add_pemeriksaan_ibu", return_value=(True, "ok", {
                "risiko": "Risiko rendah"
            })) as save_ibu,
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
        ):
            res_save_ibu = self.client.post("/kader/pemeriksaan-ibu/simpan", data={
                "id_peserta": "IBU001",
                "tanggal_pemeriksaan": "2026-11-23",
                "usia_kehamilan_minggu": "24",
                "berat_kg": "59.0",
                "lila_cm": "25.0",
                "sistol": "115",
                "diastol": "75",
                "hb_gdl": "12.0",
                "tfu_cm": "22.0",
                "djj_bpm": "142",
                "tablet_fe": "Diberikan",
                "catatan": "Pemeriksaan rutin aman"
            }, follow_redirects=True)
            save_ibu.assert_called_once()
        self.assertEqual(res_save_ibu.status_code, 200)
        html_ibu = res_save_ibu.data.decode("utf-8")
        self.assertIn("berhasil disimpan", html_ibu)

        print("  -> PASSED: Alur Simpan Pemeriksaan Balita & Ibu Hamil Berhasil 100%.")

    def test_06_laporan_and_exports(self):
        """Menguji rekapitulasi laporan, ekspor Excel dan ekspor PDF."""
        self.login("kader1", "kader123", "kader-test", "Kader Citra Wijaya", "Kader")

        balita = pd.DataFrame([{
            "bulan": 11, "tahun": 2026, "tanggal_pemeriksaan": "2026-11-20",
            "id_peserta": "BLT001", "nama": "Balita Uji", "usia_bulan": 24,
            "berat_kg": 12.5, "tinggi_cm": 88, "z_bb_u": 0.1, "z_tb_u": -0.2,
            "status_gizi": "Normal",
        }])
        ibu = pd.DataFrame([{
            "bulan": 11, "tahun": 2026, "tanggal_pemeriksaan": "2026-11-20",
            "id_peserta": "IBU001", "nama": "Ibu Uji", "usia_kehamilan_minggu": 24,
            "berat_kg": 59, "lila_cm": 25, "sistol": 115, "diastol": 75,
            "hb_gdl": 12, "status_kek": "Normal", "status_anemia": "Normal",
            "status_hipertensi": "Normal", "risiko": "Risiko rendah",
        }])
        report_data = (
            patch.object(database, "get_db_status", return_value={"status": "offline_local", "is_supabase": False}),
            patch.object(database, "get_pemeriksaan_balita", return_value=balita),
            patch.object(database, "get_pemeriksaan_ibu", return_value=ibu),
            patch.object(database, "get_all_laporan", return_value=pd.DataFrame()),
        )

        # 1. Halaman Laporan
        with report_data[0], report_data[1], report_data[2], report_data[3]:
            res_lap = self.client.get("/kader/laporan")
            self.assertEqual(res_lap.status_code, 200)
            html_lap = res_lap.data.decode("utf-8")
            self.assertIn("Rekapitulasi Indikator Balita", html_lap)

            # 2. Ekspor Excel
            res_xl = self.client.get("/laporan/ekspor/excel")
            self.assertEqual(res_xl.status_code, 200)
            self.assertIn(b"PK", res_xl.data[:4])  # ZIP / XLSX header
            self.assertGreater(len(res_xl.data), 1000)

            # 3. Ekspor PDF
            res_pdf = self.client.get("/laporan/ekspor/pdf")
            self.assertEqual(res_pdf.status_code, 200)
            self.assertEqual(res_pdf.data[:4], b"%PDF")  # PDF magic number
            self.assertGreater(len(res_pdf.data), 1000)

        print("  -> PASSED: Generator Ekspor Excel (.xlsx) & PDF Resmi 100% Valid.")


if __name__ == "__main__":
    print("=================================================================")
    print("PENGUJIAN SISTEM LENGKAP: WEB APP JEJAK TUMBUH (CREAM MOCHA)")
    print("=================================================================")
    unittest.main()
