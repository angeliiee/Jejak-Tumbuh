"""
Pengujian regresi untuk perbaikan struktur, database, ekspor PDF/Excel, CRUD peserta, dan keamanan akses.
"""
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import app as web_app
import database
from database import connection, edukasi, laporan, pemeriksaan, peserta, users
from services.export_utils import generate_excel_report, generate_pdf_report
from services.report_service import calculate_rekap_stats, filter_frames_by_period


class TestImprovementsRegression(unittest.TestCase):
    def setUp(self):
        web_app.app.config["TESTING"] = True
        self.client = web_app.app.test_client()

    def _login_as(self, role: str, user_id: str = "u-test", name: str = "Penguji", pid: str = ""):
        with self.client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_role"] = role
            sess["user_name"] = name
            sess["id_peserta"] = pid

    def test_laporan_id_generation_and_null_tanggal_serah(self):
        existing = pd.DataFrame([{"id_laporan": "LAP001"}, {"id_laporan": "LAP004"}])
        self.assertEqual(laporan._generate_next_laporan_id(existing), "LAP005")
        self.assertEqual(laporan._generate_next_laporan_id(pd.DataFrame()), "LAP001")

        captured = {}

        class CaptureTable:
            def insert(self, row):
                captured["row"] = row
                return self

            def execute(self):
                return type("Res", (), {"data": [captured["row"]]})()

        class CaptureClient:
            def table(self, _name):
                return CaptureTable()

        with (
            patch.object(laporan, "get_all_laporan", return_value=existing),
            patch.object(laporan, "get_supabase_client", return_value=CaptureClient()),
            patch.object(laporan, "is_connected", return_value=True),
        ):
            ok, _, new_id = laporan.save_laporan("November 2026", "Balita", "WHO", "Kader A", "Catatan")
        self.assertTrue(ok)
        self.assertEqual(new_id, "LAP005")
        self.assertIsNone(captured["row"]["tanggal_serah"])

    def test_balita_exam_handles_missing_dob_and_dedup_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_map = {
                "peserta": tmp_path / "peserta.csv",
                "pemeriksaan_balita": tmp_path / "pemeriksaan_balita.csv",
                "pemeriksaan_ibu_hamil": tmp_path / "pemeriksaan_ibu_hamil.csv",
            }
            pd.DataFrame([
                {
                    "id_peserta": "BLT001", "jenis_peserta": "Balita", "nama": "Alya",
                    "tanggal_lahir": "", "usia_bulan": "14.0", "jenis_kelamin": "Perempuan",
                    "alamat_dusun": "Melati",
                },
                {
                    "id_peserta": "BLT001", "jenis_peserta": "Balita", "nama": "Alya",
                    "tanggal_lahir": "", "usia_bulan": "14.0", "jenis_kelamin": "Perempuan",
                    "alamat_dusun": "Melati",
                },
            ]).to_csv(csv_map["peserta"], index=False)
            pd.DataFrame().to_csv(csv_map["pemeriksaan_balita"], index=False)

            with ExitStack() as stack:
                stack.enter_context(patch.object(connection, "CSV_FILES", csv_map))
                stack.enter_context(patch.object(connection, "_connection_status", "offline_local"))
                for repo in (peserta, pemeriksaan):
                    stack.enter_context(patch.object(repo, "get_supabase_client", return_value=None))
                    stack.enter_context(patch.object(repo, "is_connected", return_value=False))
                stack.enter_context(patch.object(pemeriksaan, "get_db_status", return_value={"status": "offline_local", "is_supabase": False}))

                ok, msg, rec = pemeriksaan.add_pemeriksaan_balita({
                    "id_peserta": "BLT001",
                    "tanggal_pemeriksaan": "2026-11-20",
                    "usia_bulan": "14.0",
                    "berat_kg": "9.5",
                    "tinggi_cm": "76.0",
                })
                self.assertTrue(ok, msg)
                self.assertEqual(rec["usia_bulan"], 14.0)

                df_b = pemeriksaan.get_pemeriksaan_balita()
                self.assertEqual(len(df_b), 1)

    def test_delete_peserta_local_cascades_and_rejects_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_map = {}
            for tbl, src in connection.CSV_FILES.items():
                dst = tmp_path / src.name
                if src.exists():
                    shutil.copy2(src, dst)
                csv_map[tbl] = dst

            with ExitStack() as stack:
                stack.enter_context(patch.object(connection, "CSV_FILES", csv_map))
                for repo in (peserta, pemeriksaan):
                    stack.enter_context(patch.object(repo, "get_supabase_client", return_value=None))
                    stack.enter_context(patch.object(repo, "is_connected", return_value=False))
                stack.enter_context(patch.object(peserta, "get_db_status", return_value={"status": "offline_local", "is_supabase": False}))

                ok_missing, _ = peserta.delete_peserta("BLT999999")
                self.assertFalse(ok_missing)

                ok_del, _ = peserta.delete_peserta("BLT001")
                self.assertTrue(ok_del)
                rem_p = connection.load_local_csv("peserta")
                rem_b = connection.load_local_csv("pemeriksaan_balita")
                self.assertFalse((rem_p["id_peserta"] == "BLT001").any())
                self.assertFalse((rem_b["id_peserta"] == "BLT001").any())

    def test_export_pdf_and_excel_deduplication_and_formatting(self):
        b_df = pd.DataFrame([
            {
                "tanggal_pemeriksaan": "2026-11-20", "id_peserta": "BLT001", "nama": "Alya <Uji>",
                "jenis_kelamin": "Perempuan", "usia_bulan": 12.0, "berat_kg": 8.8, "tinggi_cm": 72.0,
                "z_bb_u": -0.2, "z_tb_u": -2.3, "status_gizi": "Stunting", "vitamin_a": "Ya",
                "imunisasi": "Lengkap sesuai usia", "nama_orang_tua": "Ibu & Ayah", "alamat_dusun": "Melati",
            },
            {
                "tanggal_pemeriksaan": "2026-11-20", "id_peserta": "BLT001", "nama": "Alya <Uji>",
                "jenis_kelamin": "Perempuan", "usia_bulan": 12.0, "berat_kg": 8.8, "tinggi_cm": 72.0,
                "z_bb_u": -0.2, "z_tb_u": -2.3, "status_gizi": "Stunting", "vitamin_a": "Ya",
                "imunisasi": "Lengkap sesuai usia", "nama_orang_tua": "Ibu & Ayah", "alamat_dusun": "Melati",
            },
        ])
        i_df = pd.DataFrame([
            {
                "tanggal_pemeriksaan": "2026-11-21", "id_peserta": "IBU001", "nama": "Siti",
                "usia_ibu_tahun": 28, "usia_kehamilan_minggu": 24, "berat_kg": 58.5, "lila_cm": 22.5,
                "sistol": 145, "diastol": 95, "hb_gdl": 10.2, "tfu_cm": 22.0, "djj_bpm": 140,
                "tablet_fe": "Diberikan", "status_kek": "KEK", "status_anemia": "Anemia",
                "status_hipertensi": "Hipertensi", "risiko": "Risiko tinggi", "alamat_dusun": "Mawar",
            }
        ])
        b_filt, i_filt, label, _, _ = filter_frames_by_period(b_df, i_df, "11", "2026")
        self.assertEqual(label, "November 2026")
        rekap = calculate_rekap_stats(b_filt.drop_duplicates(subset=["id_peserta"]), i_filt)

        xl_buf = generate_excel_report(label, b_filt, i_filt, rekap)
        self.assertEqual(xl_buf.read(4), b"PK\x03\x04")
        xl_buf.seek(0)
        wb = openpyxl.load_workbook(xl_buf)
        self.assertEqual(wb["Detail Pemeriksaan Balita"].max_row, 2)  # header + 1 deduped row
        self.assertEqual(wb["Detail Pemeriksaan Balita"].freeze_panes, "A2")
        self.assertEqual(wb["Detail Pemeriksaan Ibu Hamil"].max_row, 2)

        pdf_buf = generate_pdf_report(label, b_filt, i_filt, rekap, dibuat_oleh="Kader Citra")
        self.assertEqual(pdf_buf.read(4), b"%PDF")
        self.assertGreater(len(pdf_buf.getvalue()), 2000)

    def test_peserta_crud_ui_and_laporan_pgrst205_banner(self):
        self._login_as("Kader", "kader-1", "Kader Citra")
        sample_p = pd.DataFrame([
            {
                "id_peserta": "BLT001", "jenis_peserta": "Balita", "nama": "Alya",
                "usia_bulan": 12.0, "jenis_kelamin": "Perempuan", "nama_orang_tua": "Dewi",
                "alamat_dusun": "Melati", "alamat_lengkap": "Jl. Mawar 1", "email": "",
            }
        ])
        with (
            patch.object(database, "search_peserta", return_value=sample_p),
            patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(database, "get_all_laporan", return_value=pd.DataFrame()),
            patch.object(database, "get_db_status", return_value={
                "status": "table_migration_needed",
                "is_supabase": False,
                "mode_label": "🟠 Supabase terjangkau; tabel belum tersedia di Data API",
                "error": "PGRST205",
            }),
        ):
            res_p = self.client.get("/kader/peserta")
            html_p = res_p.data.decode("utf-8")
            self.assertEqual(res_p.status_code, 200)
            self.assertIn("openEditPesertaModal", html_p)
            self.assertIn("/kader/peserta/BLT001/hapus", html_p)

            res_l = self.client.get("/kader/laporan")
            html_l = res_l.data.decode("utf-8")
            self.assertEqual(res_l.status_code, 200)
            self.assertIn("PGRST205", html_l)
            self.assertIn("database/schema.sql", html_l)

    def test_rbac_blocks_kader_pages_for_participants(self):
        for role, expected_dest in (("Orang Tua Balita", "/ortu/dashboard"), ("Ibu Hamil", "/ibu/dashboard")):
            self._login_as(role, "p-1", "Peserta", "BLT001")
            for route in ("/kader/dashboard", "/kader/peserta", "/kader/pemeriksaan-balita", "/kader/pemeriksaan-ibu", "/kader/laporan"):
                res = self.client.get(route)
                self.assertEqual(res.status_code, 302)
                self.assertEqual(res.headers["Location"], expected_dest)

    def test_landing_step_navigation_and_real_features(self):
        res = self.client.get("/")
        html = res.data.decode("utf-8")
        css_res = self.client.get("/static/css/landing.css")
        js_res = self.client.get("/static/js/landing.js")
        css = css_res.get_data(as_text=True)
        js = js_res.get_data(as_text=True)
        css_res.close()
        js_res.close()

        self.assertEqual(res.status_code, 200)
        self.assertIn('id="step-1"', html)
        self.assertIn('id="pengguna"', html)
        self.assertIn('id="manfaat"', html)
        self.assertIn('id="preview-dashboard"', html)
        self.assertIn('id="step-2"', html)
        self.assertIn('id="pusat-edukasi"', html)
        self.assertIn('id="step-3"', html)
        self.assertIn('id="usage-guide-prev"', html)
        self.assertIn('id="usage-guide-next"', html)
        self.assertNotIn("height: 220vh", css)
        self.assertNotIn("scrollToGuideStep", js)
        self.assertNotIn("updateGuideFromScroll", js)

    def test_ortu_and_ibu_dashboards_have_no_add_peserta_button(self):
        sample_child = pd.DataFrame([
            {
                "id_peserta": "BLT001", "nama": "Alya", "usia_bulan": 14.0,
                "jenis_kelamin": "Perempuan", "nama_orang_tua": "Ibu Dewi", "alamat_dusun": "Melati",
            }
        ])
        self._login_as("Orang Tua Balita", "ortu-uuid-1", "Ibu Dewi", "ORT001")
        with (
            patch.object(database, "get_children_by_parent_user_id", return_value=sample_child),
            patch.object(database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_saran_pertumbuhan", return_value={"status": "Belum Ada Data", "warna": "#8B7355", "pesan": "Belum ada data.", "tips": []}),
        ):
            res_ortu = self.client.get("/ortu/dashboard")
        html_ortu = res_ortu.data.decode("utf-8")
        self.assertEqual(res_ortu.status_code, 200)
        self.assertNotIn("modalTambahAnak", html_ortu)
        self.assertNotIn("Tambah Profil Balita", html_ortu)
        self.assertNotIn("Tambah Balita", html_ortu)

        self._login_as("Ibu Hamil", "ibu-uuid-1", "Ibu Siti", "IBU001")
        with (
            patch.object(database, "get_peserta_by_user_id", return_value={"id_peserta": "IBU001", "nama": "Ibu Siti", "usia_kehamilan_minggu": 24, "alamat_dusun": "Mawar"}),
            patch.object(database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame()),
        ):
            res_ibu = self.client.get("/ibu/dashboard")
        html_ibu = res_ibu.data.decode("utf-8")
        self.assertEqual(res_ibu.status_code, 200)
        self.assertNotIn("Tambah Peserta", html_ibu)
        self.assertNotIn("modalTambahAnak", html_ibu)

    def test_sidebar_hover_collapse_and_submenu_assets(self):
        self._login_as("Kader", "kader-1", "Kader Citra")
        with (
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(database, "get_db_status", return_value={"status": "offline_local", "is_supabase": False, "mode_label": "Lokal", "error": ""}),
        ):
            res = self.client.get("/kader/dashboard")
        html = res.data.decode("utf-8")
        css_res = self.client.get("/static/css/sidebar.css")
        js_res = self.client.get("/static/js/sidebar.js")
        css = css_res.get_data(as_text=True)
        js = js_res.get_data(as_text=True)
        css_res.close()
        js_res.close()

        self.assertEqual(res.status_code, 200)
        self.assertIn("nav-submenu", html)
        self.assertIn("Kalender Kegiatan", html)
        self.assertIn("Panduan Website", html)
        self.assertIn(".sidebar:not(.mobile-open).mini .nav-submenu", css)
        self.assertIn("pointerenter", js)
        self.assertIn("mouseleave", js)
        self.assertIn("det.open = true", js)
        self.assertNotIn("desktopTouchHandled", js)

        # Pastikan dropdown Kalender & Panduan juga tersedia untuk Orang Tua Balita dan Ibu Hamil
        for role, dash_url, pid in (
            ("Orang Tua Balita", "/ortu/dashboard", "ORT001"),
            ("Ibu Hamil", "/ibu/dashboard", "IBU001"),
        ):
            self._login_as(role, f"u-{role}", f"User {role}", pid)
            with (
                patch.object(database, "get_children_by_parent_user_id", return_value=pd.DataFrame()),
                patch.object(database, "get_peserta_by_user_id", return_value=None),
                patch.object(database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame()),
            ):
                dash_res = self.client.get(dash_url)
            dash_html = dash_res.data.decode("utf-8")
            self.assertEqual(dash_res.status_code, 200)
            self.assertIn("Kalender &amp; Panduan", dash_html)
            self.assertIn("Kalender Kegiatan", dash_html)
            self.assertIn("Panduan Website", dash_html)

    def test_kegiatan_calendar_accessible_for_all_roles_and_case_insensitive_parent_id(self):
        balita_df = pd.DataFrame([
            {"id_peserta": "blt001", "nama": "Alya", "alamat_dusun": "Melati", "jadwal_berikutnya": "2026-11-25"},
            {"id_peserta": "BLT999", "nama": "Anak Lain", "alamat_dusun": "Mawar", "jadwal_berikutnya": "2026-11-26"},
        ])
        ibu_df = pd.DataFrame([
            {"id_peserta": "IBU001", "nama": "Ibu Siti", "alamat_dusun": "Mawar", "jadwal_berikutnya": "2026-11-27"},
        ])
        all_p = pd.DataFrame([
            {"id_peserta": "BLT001", "jenis_peserta": "Balita", "nama": "Alya", "id_orang_tua": "ort001"},
            {"id_peserta": "BLT999", "jenis_peserta": "Balita", "nama": "Anak Lain", "id_orang_tua": "ORT999"},
            {"id_peserta": "IBU001", "jenis_peserta": "Ibu Hamil", "nama": "Ibu Siti", "id_orang_tua": ""},
        ])

        self._login_as("Kader", "kader-1", "Kader Citra")
        with (
            patch.object(database, "get_all_peserta", return_value=all_p),
            patch.object(database, "get_pemeriksaan_balita", return_value=balita_df),
            patch.object(database, "get_pemeriksaan_ibu", return_value=ibu_df),
        ):
            res_k = self.client.get("/kegiatan?bulan=11&tahun=2026")
        html_k = res_k.data.decode("utf-8")
        self.assertEqual(res_k.status_code, 200)
        self.assertIn("Alya", html_k)
        self.assertIn("Ibu Siti", html_k)
        self.assertIn("Hari Ini", html_k)

        self._login_as("Orang Tua Balita", "ortu-uuid-1", "Ibu Dewi", "ORT001")
        with (
            patch.object(database, "get_children_by_parent_user_id", return_value=pd.DataFrame()),
            patch.object(database, "get_all_peserta", return_value=all_p),
            patch.object(database, "get_pemeriksaan_balita", return_value=balita_df),
        ):
            res_o = self.client.get("/kegiatan?bulan=11&tahun=2026")
        html_o = res_o.data.decode("utf-8")
        self.assertEqual(res_o.status_code, 200)
        self.assertIn("Alya", html_o)
        self.assertNotIn("Anak Lain", html_o)
        self.assertNotIn("Ibu Siti", html_o)

        self._login_as("Ibu Hamil", "ibu-uuid-1", "Ibu Siti", "IBU001")
        with (
            patch.object(database, "get_peserta_by_user_id", return_value={"id_peserta": "IBU001", "nama": "Ibu Siti"}),
            patch.object(database, "get_pemeriksaan_by_peserta", return_value=ibu_df),
        ):
            res_i = self.client.get("/kegiatan?bulan=11&tahun=2026")
        html_i = res_i.data.decode("utf-8")
        self.assertEqual(res_i.status_code, 200)
        self.assertIn("Ibu Siti", html_i)
        self.assertNotIn("Anak Lain", html_i)

    def test_edukasi_backend_and_route_filter_by_user_role(self):
        class CaptureQuery:
            def __init__(self, rows):
                self.rows = rows
                self.in_calls = []

            def select(self, *_args):
                return self

            def in_(self, col, values):
                self.in_calls.append((col, list(values)))
                return self

            def order(self, *_args, **_kwargs):
                return self

            def execute(self):
                return type("Res", (), {"data": list(self.rows)})()

        class CaptureClient:
            def __init__(self, rows):
                self.query = CaptureQuery(rows)

            def table(self, _name):
                return self.query

        mixed_articles = [
            {"id": 1, "slug": "k-1", "kategori": "Balita", "judul": "Artikel Khusus Balita", "ringkasan": "", "konten": "Konten balita."},
            {"id": 2, "slug": "k-2", "kategori": "Ibu Hamil", "judul": "Artikel Khusus Ibu Hamil", "ringkasan": "", "konten": "Konten ibu hamil."},
            {"id": 3, "slug": "k-3", "kategori": "Umum", "judul": "Artikel Umum Posyandu", "ringkasan": "", "konten": "Konten umum."},
        ]
        client = CaptureClient(mixed_articles)
        with (
            patch.object(edukasi, "get_supabase_client", return_value=client),
            patch.object(edukasi, "is_connected", return_value=True),
        ):
            ortu_recs, err_o = edukasi.get_edukasi_records(role="Orang Tua Balita")
            ibu_recs, err_i = edukasi.get_edukasi_records(role="Ibu Hamil")

        self.assertEqual(err_o, "")
        self.assertEqual(err_i, "")
        self.assertEqual(client.query.in_calls[0], ("kategori", ["Balita", "Umum", "Gizi"]))
        self.assertEqual(client.query.in_calls[1], ("kategori", ["Ibu Hamil", "Umum", "Gizi"]))
        self.assertEqual([r["judul"] for r in ortu_recs], ["Artikel Khusus Balita", "Artikel Umum Posyandu"])
        self.assertEqual([r["judul"] for r in ibu_recs], ["Artikel Khusus Ibu Hamil", "Artikel Umum Posyandu"])

        self._login_as("Orang Tua Balita", "ortu-1", "Ibu Dewi", "ORT001")
        with patch.object(database, "get_edukasi_records", return_value=(mixed_articles, "")):
            res_ortu = self.client.get("/edukasi?kategori=Ibu+Hamil")
        html_ortu = res_ortu.data.decode("utf-8")
        self.assertEqual(res_ortu.status_code, 200)
        self.assertIn("Artikel Khusus Balita", html_ortu)
        self.assertIn("Artikel Umum Posyandu", html_ortu)
        self.assertIn("Pencegahan Stunting (1.000 HPK)", html_ortu)
        self.assertIn("Pedoman Gizi Seimbang: Isi Piringku", html_ortu)
        self.assertNotIn("Artikel Khusus Ibu Hamil", html_ortu)
        self.assertNotIn("Nutrisi Esensial Ibu Hamil", html_ortu)
        self.assertNotIn("Tanda Bahaya Kehamilan Segera Rujuk", html_ortu)
        self.assertNotIn(">Semua</a>", html_ortu)

        self._login_as("Ibu Hamil", "ibu-1", "Ibu Siti", "IBU001")
        with patch.object(database, "get_edukasi_records", return_value=(mixed_articles, "")):
            res_ibu = self.client.get("/edukasi?kategori=Balita")
        html_ibu = res_ibu.data.decode("utf-8")
        self.assertEqual(res_ibu.status_code, 200)
        self.assertIn("Artikel Khusus Ibu Hamil", html_ibu)
        self.assertIn("Artikel Umum Posyandu", html_ibu)
        self.assertIn("Nutrisi Esensial Ibu Hamil", html_ibu)
        self.assertIn("Pedoman Gizi Seimbang: Isi Piringku", html_ibu)
        self.assertNotIn("Artikel Khusus Balita", html_ibu)
        self.assertNotIn("Pencegahan Stunting (1.000 HPK)", html_ibu)
        self.assertNotIn("Tahapan MP-ASI Berkelanjutan", html_ibu)
        self.assertNotIn(">Semua</a>", html_ibu)

        self._login_as("Kader", "kader-1", "Kader Citra")
        with patch.object(database, "get_edukasi_records", return_value=(mixed_articles, "")):
            res_kader = self.client.get("/edukasi")
        html_kader = res_kader.data.decode("utf-8")
        self.assertEqual(res_kader.status_code, 200)
        self.assertNotIn(">Semua</a>", html_kader)
        self.assertIn("Artikel Khusus Balita", html_kader)
        self.assertIn("Artikel Khusus Ibu Hamil", html_kader)
        self.assertIn("Artikel Umum Posyandu", html_kader)
        self.assertIn('<option value="Balita"', html_kader)
        self.assertIn('<option value="Ibu Hamil"', html_kader)
        self.assertIn('<option value="Umum"', html_kader)

    def test_table_live_search_by_name_or_id_assets_and_views(self):
        js_res = self.client.get("/static/js/table_search.js")
        js = js_res.get_data(as_text=True)
        js_res.close()
        self.assertEqual(js_res.status_code, 200)
        self.assertIn("data-table-search", js)
        self.assertIn("Data tidak ditemukan", js)

        self._login_as("Kader", "kader-1", "Kader Citra")
        sample_p = pd.DataFrame([
            {
                "id_peserta": "BLT001", "jenis_peserta": "Balita", "nama": "Adinda Putri",
                "usia_bulan": 12.0, "jenis_kelamin": "Perempuan", "nama_orang_tua": "Dewi",
                "alamat_dusun": "Melati", "alamat_lengkap": "Jl. Mawar 1", "email": "",
            },
            {
                "id_peserta": "IBU001", "jenis_peserta": "Ibu Hamil", "nama": "Siti Aminah",
                "usia_ibu_tahun": 28, "usia_kehamilan_minggu": 24,
                "alamat_dusun": "Mawar", "alamat_lengkap": "Jl. Melati 2", "email": "",
            },
        ])
        balita_df = pd.DataFrame([
            {
                "tanggal_pemeriksaan": "2026-11-20", "id_peserta": "BLT001", "nama": "Adinda Putri",
                "jenis_kelamin": "Perempuan", "usia_bulan": 12.0, "berat_kg": 9.2, "tinggi_cm": 74.0,
                "z_bb_u": 0.1, "z_tb_u": 0.2, "status_gizi": "Normal", "imunisasi": "Lengkap sesuai usia",
                "nama_orang_tua": "Dewi", "alamat_dusun": "Melati", "bulan": 11, "tahun": 2026,
            }
        ])
        ibu_df = pd.DataFrame([
            {
                "tanggal_pemeriksaan": "2026-11-21", "id_peserta": "IBU001", "nama": "Siti Aminah",
                "usia_kehamilan_minggu": 24, "berat_kg": 58.0, "lila_cm": 24.5, "sistol": 110, "diastol": 75,
                "hb_gdl": 11.8, "status_kek": "Normal", "status_anemia": "Normal", "risiko": "Risiko rendah",
                "tablet_fe": "Diberikan", "alamat_dusun": "Mawar", "bulan": 11, "tahun": 2026,
            }
        ])
        laporan_df = pd.DataFrame([
            {
                "id_laporan": "LAP001", "periode": "November 2026", "dibuat_oleh": "Kader Citra",
                "tanggal_dibuat": "2026-11-30", "status": "Belum Diserahkan", "tanggal_serah": "",
            }
        ])
        with (
            patch.object(database, "search_peserta", return_value=sample_p),
            patch.object(database, "get_all_peserta", return_value=sample_p),
            patch.object(database, "get_pemeriksaan_balita", return_value=balita_df),
            patch.object(database, "get_pemeriksaan_ibu", return_value=ibu_df),
            patch.object(database, "get_all_laporan", return_value=laporan_df),
            patch.object(database, "get_db_status", return_value={"status": "offline_local", "is_supabase": False, "mode_label": "Lokal", "error": ""}),
        ):
            for route, table_id, expected_search in (
                ("/kader/peserta", "tablePeserta", 'data-search="BLT001 Adinda Putri"'),
                ("/kader/pemeriksaan-balita", "tableRiwayatBalita", 'data-search="BLT001 Adinda Putri"'),
                ("/kader/pemeriksaan-ibu", "tableRiwayatIbu", 'data-search="IBU001 Siti Aminah"'),
                ("/kader/dashboard", "tableRecentBalita", 'data-search="BLT001 Adinda Putri"'),
                ("/kader/laporan", "tableArsipLaporan", 'data-search="LAP001 Kader Citra"'),
            ):
                res = self.client.get(route)
                html = res.data.decode("utf-8")
                self.assertEqual(res.status_code, 200)
                self.assertIn(f'data-table-search="{table_id}"', html)
                self.assertIn('placeholder="Cari berdasarkan nama atau ID..."', html)
                self.assertIn(expected_search, html)
                self.assertIn("table_search.js", html)

    def test_dashboard_visualizations_use_harmonized_cream_mocha_palette(self):
        self._login_as("Kader", "kader-1", "Kader Citra")
        with (
            patch.object(database, "get_all_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
            patch.object(database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(database, "get_all_laporan", return_value=pd.DataFrame()),
            patch.object(database, "get_db_status", return_value={"status": "offline_local", "is_supabase": False, "mode_label": "Lokal", "error": ""}),
        ):
            kader_html = self.client.get("/kader/dashboard").data.decode("utf-8")
            laporan_html = self.client.get("/kader/laporan").data.decode("utf-8")
        for html in (kader_html, laporan_html):
            self.assertIn("#6B9078", html)
            self.assertIn("#D99B66", html)
            self.assertIn("#C86D5E", html)
            self.assertIn("#A68A76", html)

        sample_child = pd.DataFrame([
            {"id_peserta": "BLT001", "nama": "Alya", "usia_bulan": 14.0, "jenis_kelamin": "Perempuan", "nama_orang_tua": "Dewi", "alamat_dusun": "Melati"}
        ])
        self._login_as("Orang Tua Balita", "ortu-1", "Ibu Dewi", "ORT001")
        with (
            patch.object(database, "get_children_by_parent_user_id", return_value=sample_child),
            patch.object(database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame()),
            patch.object(database, "get_saran_pertumbuhan", return_value={"status": "Belum Ada Data", "warna": "#8B7355", "pesan": "Belum ada data.", "tips": []}),
        ):
            ortu_html = self.client.get("/ortu/dashboard").data.decode("utf-8")
        self.assertIn("#6B9078", ortu_html)
        self.assertIn("#C86D5E", ortu_html)
        self.assertIn("#A68A76", ortu_html)

        self._login_as("Ibu Hamil", "ibu-1", "Ibu Siti", "IBU001")
        with (
            patch.object(database, "get_peserta_by_user_id", return_value={"id_peserta": "IBU001", "nama": "Ibu Siti", "usia_kehamilan_minggu": 24, "alamat_dusun": "Mawar"}),
            patch.object(database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame()),
        ):
            ibu_html = self.client.get("/ibu/dashboard").data.decode("utf-8")
        self.assertIn("#C86D5E", ibu_html)
        self.assertIn("#D99B66", ibu_html)
        self.assertIn("#A68A76", ibu_html)


if __name__ == "__main__":
    unittest.main()
