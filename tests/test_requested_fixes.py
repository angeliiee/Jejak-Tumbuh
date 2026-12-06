import sys
import socket
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import app as web_app
from database import connection, edukasi, pemeriksaan


class InsertTable:
    def __init__(self, table_name, already_exists=False):
        self.table_name = table_name
        self.row = None
        self.already_exists = already_exists

    def insert(self, row):
        self.row = dict(row)
        return self

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def limit(self, *_args):
        return self

    def execute(self):
        if self.row is None:
            return SimpleNamespace(data=[{"id": 1}] if self.already_exists else [])
        return SimpleNamespace(data=[dict(self.row, id=1)])


class InsertClient:
    def __init__(self, already_exists=False):
        self.tables = {}
        self.already_exists = already_exists
        self.inserts = 0

    def table(self, name):
        self.tables[name] = InsertTable(name, already_exists=self.already_exists)
        return self.tables[name]


class MemoryEdukasiTable:
    def __init__(self, store):
        self.store = store
        self.action = "select"
        self.filters = {}
        self.pending = {}

    def select(self, *_args):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def insert(self, row):
        self.action = "insert"
        self.pending = dict(row)
        self.pending["id"] = len(self.store) + 1
        self.store.append(self.pending)
        return self

    def update(self, row):
        self.action = "update"
        self.pending = dict(row)
        return self

    def delete(self):
        self.action = "delete"
        return self

    def eq(self, field, value):
        self.filters[field] = str(value)
        return self

    def execute(self):
        if self.action == "select":
            return SimpleNamespace(data=list(self.store))
        matches = [
            row for row in self.store
            if all(str(row.get(field)) == value for field, value in self.filters.items())
        ]
        if self.action == "update":
            for row in matches:
                row.update(self.pending)
        elif self.action == "delete":
            self.store[:] = [row for row in self.store if row not in matches]
        return SimpleNamespace(data=[{"id": row["id"]} for row in matches])


class MemoryEdukasiClient:
    def __init__(self):
        self.articles = []

    def table(self, _name):
        return MemoryEdukasiTable(self.articles)


class TestRequestedFixes(unittest.TestCase):
    def setUp(self):
        web_app.app.config["TESTING"] = True
        self.client = web_app.app.test_client()

    def login_as_kader(self):
        with self.client.session_transaction() as session:
            session["user_id"] = "kader-test-id"
            session["user_role"] = "Kader"
            session["user_name"] = "Kader Penguji"

    def test_configured_supabase_dns_failure_is_not_reported_as_local_fallback(self):
        previous_state = (
            connection._supabase_client,
            connection._connection_checked,
            connection._connection_status,
            connection._connection_error,
        )
        try:
            connection._supabase_client = None
            connection._connection_checked = False
            connection._connection_status = "uninitialized"
            connection._connection_error = None
            with (
                patch.object(connection, "get_credentials", return_value=(
                    "https://configured.example", "public-key"
                )),
                patch.object(socket, "create_connection", side_effect=socket.gaierror()),
            ):
                self.assertIsNone(connection.get_supabase_client())
                status = connection.get_db_status()
            self.assertEqual(status["status"], "connection_failed")
            self.assertFalse(status["is_supabase"])
            self.assertIn("gaierror", status["error"])
        finally:
            (
                connection._supabase_client,
                connection._connection_checked,
                connection._connection_status,
                connection._connection_error,
            ) = previous_state

    def test_balita_weight_is_numeric_validated_and_inserted(self):
        client = InsertClient()
        data = {
            "id_peserta": "BLT001",
            "tanggal_pemeriksaan": "2026-11-20",
            "berat_kg": "12.35",
            "tinggi_cm": "88.0",
            "lingkar_kepala_cm": "48.0",
        }
        with (
            patch.object(pemeriksaan, "get_peserta_by_id", return_value={
                "id_peserta": "BLT001",
                "jenis_peserta": "Balita",
                "tanggal_lahir": "2024-11-20",
                "jenis_kelamin": "Perempuan",
            }),
            patch.object(pemeriksaan, "get_supabase_client", return_value=client),
            patch.object(pemeriksaan, "is_connected", return_value=True),
        ):
            success, message, record = pemeriksaan.add_pemeriksaan_balita(data)
            self.assertTrue(success, message)
            self.assertEqual(record["berat_kg"], 12.35)
            self.assertEqual(client.tables["pemeriksaan_balita"].row["berat_kg"], 12.35)

            data["berat_kg"] = "1e1"
            success, message, _ = pemeriksaan.add_pemeriksaan_balita(data)
            self.assertFalse(success)
            self.assertIn("angka", message)

    def test_balita_optional_head_measurement_and_height_are_validated(self):
        client = InsertClient()
        data = {
            "id_peserta": "BLT001",
            "tanggal_pemeriksaan": "2026-11-20",
            "berat_kg": "12.35",
            "tinggi_cm": "88.0",
            "lingkar_kepala_cm": "",
        }
        with (
            patch.object(pemeriksaan, "get_peserta_by_id", return_value={
                "id_peserta": "BLT001", "jenis_peserta": "Balita",
                "tanggal_lahir": "2024-11-20", "jenis_kelamin": "Perempuan",
            }),
            patch.object(pemeriksaan, "get_supabase_client", return_value=client),
            patch.object(pemeriksaan, "is_connected", return_value=True),
        ):
            success, message, record = pemeriksaan.add_pemeriksaan_balita(data)
            self.assertTrue(success, message)
            self.assertIsNone(record["lingkar_kepala_cm"])

            data["tinggi_cm"] = ""
            success, message, _ = pemeriksaan.add_pemeriksaan_balita(data)
            self.assertFalse(success)
            self.assertIn("Tinggi badan wajib diisi", message)

            data["tinggi_cm"] = "88"
            data["vitamin_a"] = "Tidak diketahui"
            success, message, _ = pemeriksaan.add_pemeriksaan_balita(data)
            self.assertFalse(success)
            self.assertIn("vitamin A tidak valid", message)

    def test_balita_duplicate_participant_date_is_rejected(self):
        client = InsertClient(already_exists=True)
        with (
            patch.object(pemeriksaan, "get_peserta_by_id", return_value={
                "id_peserta": "BLT001", "jenis_peserta": "Balita",
                "tanggal_lahir": "2024-11-20", "jenis_kelamin": "Perempuan",
            }),
            patch.object(pemeriksaan, "get_supabase_client", return_value=client),
            patch.object(pemeriksaan, "is_connected", return_value=True),
        ):
            success, message, _ = pemeriksaan.add_pemeriksaan_balita({
                "id_peserta": "BLT001", "tanggal_pemeriksaan": "2026-11-20",
                "berat_kg": "12", "tinggi_cm": "88",
            })
        self.assertFalse(success)
        self.assertIn("sudah tersimpan", message)
        self.assertIsNone(client.tables["pemeriksaan_balita"].row)

    def test_maternal_exam_validates_patient_and_persists_all_fields(self):
        client = InsertClient()
        data = {
            "id_peserta": "IBU001",
            "tanggal_pemeriksaan": "2026-11-20",
            "usia_kehamilan_minggu": "24",
            "berat_kg": "59.25",
            "lila_cm": "25.0",
            "sistol": "115",
            "diastol": "75",
            "hb_gdl": "12.0",
            "tfu_cm": "22.0",
            "djj_bpm": "142",
            "tablet_fe": "Diberikan",
            "catatan": "Kontrol rutin",
        }
        with (
            patch.object(pemeriksaan, "get_peserta_by_id", return_value={
                "id_peserta": "IBU001", "jenis_peserta": "Ibu Hamil"
            }),
            patch.object(pemeriksaan, "get_supabase_client", return_value=client),
            patch.object(pemeriksaan, "is_connected", return_value=True),
        ):
            success, message, record = pemeriksaan.add_pemeriksaan_ibu(data)
            self.assertTrue(success, message)
            self.assertEqual(client.tables["pemeriksaan_ibu_hamil"].row["id_peserta"], "IBU001")
            self.assertEqual(record["berat_kg"], 59.25)
            self.assertEqual(record["djj_bpm"], 142)
            self.assertEqual(record["status_hipertensi"], "Normal")

            wrong_patient = patch.object(
                pemeriksaan, "get_peserta_by_id",
                return_value={"id_peserta": "BLT001", "jenis_peserta": "Balita"}
            )
            with wrong_patient:
                success, message, _ = pemeriksaan.add_pemeriksaan_ibu(data)
            self.assertFalse(success)
            self.assertIn("bukan peserta ibu hamil", message)

            data["hb_gdl"] = "1e1"
            success, message, _ = pemeriksaan.add_pemeriksaan_ibu(data)
            self.assertFalse(success)
            self.assertIn("angka", message)

    def test_maternal_exam_rejects_duplicate_participant_date(self):
        client = InsertClient(already_exists=True)
        with (
            patch.object(pemeriksaan, "get_peserta_by_id", return_value={
                "id_peserta": "IBU001", "jenis_peserta": "Ibu Hamil"
            }),
            patch.object(pemeriksaan, "get_supabase_client", return_value=client),
            patch.object(pemeriksaan, "is_connected", return_value=True),
        ):
            success, message, _ = pemeriksaan.add_pemeriksaan_ibu({
                "id_peserta": "IBU001",
                "tanggal_pemeriksaan": "2026-11-20",
                "usia_kehamilan_minggu": "24",
                "berat_kg": "59.25",
                "lila_cm": "25",
                "sistol": "115",
                "diastol": "75",
                "hb_gdl": "12",
                "tablet_fe": "Diberikan",
            })
        self.assertFalse(success)
        self.assertIn("sudah tersimpan", message)
        self.assertIsNone(client.tables["pemeriksaan_ibu_hamil"].row)

    def test_online_empty_maternal_history_does_not_show_local_sample_data(self):
        class EmptyTable:
            def select(self, *_args):
                return self

            def order(self, *_args, **_kwargs):
                return self

            def execute(self):
                return SimpleNamespace(data=[])

        class EmptyClient:
            def table(self, _name):
                return EmptyTable()

        with (
            patch.object(pemeriksaan, "get_supabase_client", return_value=EmptyClient()),
            patch.object(pemeriksaan, "is_connected", return_value=True),
            patch.object(pemeriksaan, "load_local_csv") as load_local,
            patch.object(pemeriksaan, "get_all_peserta", return_value=pd.DataFrame()),
        ):
            history = pemeriksaan.get_pemeriksaan_ibu()
            self.assertTrue(history.empty)
            load_local.assert_not_called()

    def test_maternal_history_is_joined_to_participant_and_charted(self):
        row = {
            "id_peserta": "IBU001",
            "tanggal_pemeriksaan": "2026-11-20",
            "usia_kehamilan_minggu": 24,
            "berat_kg": 59.25,
            "lila_cm": 25.0,
            "sistol": 115,
            "diastol": 75,
            "hb_gdl": 12.0,
            "risiko": "Risiko rendah",
        }

        class HistoryTable:
            def select(self, *_args):
                return self

            def order(self, *_args, **_kwargs):
                return self

            def execute(self):
                return SimpleNamespace(data=[row])

        class HistoryClient:
            def table(self, _name):
                return HistoryTable()

        with (
            patch.object(pemeriksaan, "get_supabase_client", return_value=HistoryClient()),
            patch.object(pemeriksaan, "is_connected", return_value=True),
            patch.object(pemeriksaan, "get_all_peserta", return_value=pd.DataFrame([{
                "id_peserta": "IBU001", "nama": "Peserta yang benar",
                "alamat_dusun": "Melati", "email": "ibu@example.test",
            }])),
        ):
            history = pemeriksaan.get_pemeriksaan_ibu()
        self.assertEqual(history.iloc[0]["nama"], "Peserta yang benar")
        self.assertEqual(history.iloc[0]["berat_kg"], 59.25)

        with self.client.session_transaction() as session:
            session["user_id"] = "ibu-test-id"
            session["user_role"] = "Ibu Hamil"
            session["user_name"] = "Ibu Uji"
            session["id_peserta"] = "IBU001"
        with (
            patch.object(web_app.database, "get_peserta_by_user_id", return_value={
                "id_peserta": "IBU001", "nama": "Peserta yang benar",
                "usia_kehamilan_minggu": 24,
            }),
            patch.object(web_app.database, "get_pemeriksaan_by_peserta", return_value=pd.DataFrame([row])),
        ):
            response = self.client.get("/ibu/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn('"weight": 59.25', response.data.decode("utf-8"))

    def test_kader_maternal_form_and_save_result_notifications(self):
        self.login_as_kader()
        empty_participants = pd.DataFrame(columns=["id_peserta", "nama", "jenis_peserta"])
        form_data = {
            "id_peserta": "ibu001",
            "tanggal_pemeriksaan": "2026-11-20",
            "usia_kehamilan_minggu": "24",
            "berat_kg": "59.25",
            "lila_cm": "25",
            "sistol": "115",
            "diastol": "75",
            "hb_gdl": "12",
        }
        with (
            patch.object(web_app.database, "get_all_peserta", return_value=empty_participants),
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(web_app.database, "add_pemeriksaan_ibu", return_value=(
                True, "Pemeriksaan tersimpan", {"risiko": "Risiko rendah"}
            )) as save_exam,
        ):
            form_response = self.client.get("/kader/pemeriksaan-ibu")
            save_response = self.client.post(
                "/kader/pemeriksaan-ibu/simpan",
                data=form_data,
                follow_redirects=True,
            )
            self.assertEqual(form_response.status_code, 200)
            self.assertIn("Formulir Pemeriksaan ANC Baru", form_response.data.decode("utf-8"))
            self.assertEqual(save_response.status_code, 200)
            self.assertIn("berhasil disimpan", save_response.data.decode("utf-8"))
            self.assertEqual(save_exam.call_args.args[0]["id_peserta"], "IBU001")

        with (
            patch.object(web_app.database, "get_all_peserta", return_value=empty_participants),
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(web_app.database, "add_pemeriksaan_ibu", return_value=(
                False, "Supabase menolak penyimpanan", {}
            )),
        ):
            failure_response = self.client.post(
                "/kader/pemeriksaan-ibu/simpan",
                data=form_data,
                follow_redirects=True,
            )
        self.assertIn("Supabase menolak penyimpanan", failure_response.data.decode("utf-8"))

    def test_education_create_edit_delete_persist_and_reload(self):
        client = MemoryEdukasiClient()
        patches = (
            patch.object(edukasi, "get_supabase_client", return_value=client),
            patch.object(edukasi, "is_connected", return_value=True),
        )
        with patches[0], patches[1]:
            success, message = edukasi.save_edukasi_content("kader-uuid", {
                "judul": "Perawatan Ibu",
                "kategori": "Ibu Hamil",
                "ringkasan": "Ringkasan",
                "konten": "Isi materi",
            }, idempotency_key="submit-once")
            self.assertTrue(success, message)
            records, error = edukasi.get_edukasi_records()
            self.assertEqual(error, "")
            self.assertEqual(records[0]["judul"], "Perawatan Ibu")

            success, message = edukasi.save_edukasi_content("kader-uuid", {
                "judul": "Perawatan Ibu",
                "kategori": "Ibu Hamil",
                "ringkasan": "Ringkasan",
                "konten": "Isi materi",
            }, idempotency_key="submit-once")
            self.assertTrue(success, message)
            self.assertEqual(len(edukasi.get_edukasi_records()[0]), 1)

            success, message = edukasi.save_edukasi_content("kader-uuid", {
                "judul": "Perawatan Ibu Terbaru",
                "kategori": "Ibu Hamil",
                "ringkasan": "Ringkasan",
                "konten": "Isi materi terbaru",
            }, record_id=str(records[0]["id"]))
            self.assertTrue(success, message)
            self.assertEqual(edukasi.get_edukasi_records()[0][0]["judul"], "Perawatan Ibu Terbaru")

            success, message = edukasi.delete_edukasi_content("kader-uuid", str(records[0]["id"]))
            self.assertTrue(success, message)
            self.assertEqual(edukasi.get_edukasi_records()[0], [])

            success, message = edukasi.save_edukasi_content("kader-uuid", {
                "judul": "Materi invalid",
                "kategori": "Kategori tidak dikenal",
                "konten": "Isi",
            })
            self.assertFalse(success)
            self.assertIn("kategori", message)

    def test_education_form_keeps_builtin_material_and_has_submission_key(self):
        self.login_as_kader()
        with patch.object(web_app.database, "get_edukasi_records", return_value=([], "")):
            response = self.client.get("/edukasi")
        html = response.data.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Pencegahan Stunting (1.000 HPK)", html)
        self.assertRegex(html, r'name="submission_id" value="[0-9a-f]{32}"')
        self.assertIn("preventDuplicateEducationSubmit", html)

    def test_landing_includes_scroll_guide_parallax_and_reduced_motion_fallback(self):
        response = self.client.get("/")
        html = response.data.decode("utf-8")
        css_response = self.client.get("/static/css/landing.css")
        script_response = self.client.get("/static/js/landing.js")
        css = css_response.get_data(as_text=True)
        script = script_response.get_data(as_text=True)
        css_response.close()
        script_response.close()
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="step-1"', html)
        self.assertIn('id="step-2"', html)
        self.assertIn('id="step-3"', html)
        self.assertIn('id="usage-guide-prev"', html)
        self.assertIn('id="usage-guide-next"', html)
        self.assertIn('data-parallax="0.018"', html)
        self.assertIn("prefers-reduced-motion: reduce", css)
        self.assertNotIn("height: 220vh", css)
        self.assertIn("'Lanjut ke Autentikasi'", script)
        self.assertIn("window.goToStep(3)", script)
        self.assertIn("step === activeGuideStep", script)

    def test_pdf_download_is_generated_for_selected_period(self):
        self.login_as_kader()
        balita = pd.DataFrame([{
            "bulan": 11, "tahun": 2026, "tanggal_pemeriksaan": "2026-11-20",
            "id_peserta": "BLT001", "nama": "Balita Uji", "usia_bulan": 24,
            "berat_kg": 12.5, "tinggi_cm": 88.0, "z_bb_u": 0.1, "z_tb_u": -0.2,
            "status_gizi": "Normal", "imunisasi": "Lengkap sesuai usia",
        }])
        ibu = pd.DataFrame([{
            "bulan": 11, "tahun": 2026, "tanggal_pemeriksaan": "2026-11-21",
            "id_peserta": "IBU001", "nama": "Ibu Uji", "usia_kehamilan_minggu": 24,
            "berat_kg": 59.0, "lila_cm": 25.0, "sistol": 115, "diastol": 75,
            "hb_gdl": 12.0, "tfu_cm": 22.0, "djj_bpm": 142, "risiko": "Risiko rendah",
        }])
        with (
            patch.object(web_app.database, "get_db_status", return_value={"status": "connected", "is_supabase": True}),
            patch.object(web_app.database, "get_pemeriksaan_balita", return_value=balita),
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=ibu),
            patch.object(web_app, "_calculate_rekap_stats", return_value={}),
        ):
            response = self.client.get("/laporan/ekspor/pdf?bulan=11&tahun=2026")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[:4], b"%PDF")
        self.assertIn("attachment;", response.headers["Content-Disposition"])
        self.assertIn("Laporan_Posyandu_November_2026.pdf", response.headers["Content-Disposition"])

    def test_excel_download_uses_supabase_source_and_has_frozen_filterable_detail_sheets(self):
        self.login_as_kader()
        balita = pd.DataFrame([{
            "bulan": 11, "tahun": 2026, "tanggal_pemeriksaan": "2026-11-20",
            "id_peserta": "BLT001", "nama": "Balita Uji", "usia_bulan": 24,
            "berat_kg": 12.5, "tinggi_cm": 88.0, "z_bb_u": 0.1, "z_tb_u": -0.2,
            "status_gizi": "Normal",
        }])
        with (
            patch.object(web_app.database, "get_db_status", return_value={"status": "connected", "is_supabase": True}),
            patch.object(web_app.database, "get_pemeriksaan_balita", return_value=balita) as read_balita,
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()) as read_ibu,
        ):
            response = self.client.get("/laporan/ekspor/excel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[:4], b"PK\x03\x04")
        read_balita.assert_called_once_with(require_supabase=True)
        read_ibu.assert_called_once_with(require_supabase=True)

        from io import BytesIO
        import openpyxl
        workbook = openpyxl.load_workbook(BytesIO(response.data), read_only=False)
        self.assertEqual(workbook["Detail Pemeriksaan Balita"].freeze_panes, "A2")
        self.assertTrue(workbook["Detail Pemeriksaan Balita"].auto_filter.ref)
        self.assertEqual(workbook["Detail Pemeriksaan Ibu Hamil"].freeze_panes, "A2")
        self.assertTrue(workbook["Detail Pemeriksaan Ibu Hamil"].auto_filter.ref)

    def test_report_exports_are_kader_only(self):
        for role, destination in (("Orang Tua Balita", "/ortu/dashboard"), ("Ibu Hamil", "/ibu/dashboard")):
            with self.subTest(role=role):
                with self.client.session_transaction() as session:
                    session["user_id"] = "participant-id"
                    session["user_role"] = role
                for endpoint in ("/laporan/ekspor/excel", "/laporan/ekspor/pdf"):
                    response = self.client.get(endpoint)
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(response.headers["Location"], destination)

    def test_pdf_generation_failure_is_reported_instead_of_downloaded(self):
        self.login_as_kader()
        with (
            patch.object(web_app.database, "get_db_status", return_value={"status": "connected", "is_supabase": True}),
            patch.object(web_app.database, "get_pemeriksaan_balita", return_value=pd.DataFrame([{
                "bulan": 11, "tahun": 2026, "status_gizi": "Normal",
            }])),
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(web_app.database, "get_all_laporan", return_value=pd.DataFrame()),
            patch.object(web_app, "generate_pdf_report", side_effect=RuntimeError("generator gagal")),
        ):
            with self.assertLogs(web_app.app.logger, level="ERROR"):
                response = self.client.get("/laporan/ekspor/pdf?bulan=11&tahun=2026", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Ekspor PDF gagal", response.data.decode("utf-8"))
        self.assertIn("generator gagal", response.data.decode("utf-8"))

    def test_pdf_supabase_read_failure_is_reported_instead_of_empty_report(self):
        self.login_as_kader()

        def read_report_data(require_supabase=False):
            if require_supabase:
                raise RuntimeError("query Supabase gagal")
            return pd.DataFrame()

        with (
            patch.object(web_app.database, "get_db_status", return_value={"status": "connected", "is_supabase": True}),
            patch.object(web_app.database, "get_pemeriksaan_balita", side_effect=read_report_data),
            patch.object(web_app.database, "get_pemeriksaan_ibu", side_effect=read_report_data),
            patch.object(web_app.database, "get_all_laporan", return_value=pd.DataFrame()),
        ):
            response = self.client.get(
                "/laporan/ekspor/pdf?bulan=11&tahun=2026",
                follow_redirects=True
            )
        self.assertIn("Ekspor PDF gagal", response.data.decode("utf-8"))
        self.assertIn("query Supabase gagal", response.data.decode("utf-8"))

    def test_table_migration_needed_blocks_pdf_instead_of_using_local_data(self):
        previous_state = (
            connection._supabase_client,
            connection._connection_checked,
            connection._connection_status,
            connection._connection_error,
        )
        try:
            connection._supabase_client = object()
            connection._connection_checked = True
            connection._connection_status = "table_migration_needed"
            connection._connection_error = "PGRST205"

            self.assertFalse(connection.is_connected())
            status = connection.get_db_status()
            self.assertEqual(status["status"], "table_migration_needed")
            self.assertFalse(status["is_supabase"])

            self.login_as_kader()
            with self.assertLogs(web_app.app.logger, level="ERROR"):
                response = self.client.get("/laporan/ekspor/pdf", follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertNotEqual(response.data[:4], b"%PDF")
            self.assertIn("Ekspor PDF gagal", response.data.decode("utf-8"))
            self.assertIn("PGRST205", response.data.decode("utf-8"))
        finally:
            (
                connection._supabase_client,
                connection._connection_checked,
                connection._connection_status,
                connection._connection_error,
            ) = previous_state

    def test_pdf_pgrst205_error_is_formatted_clearly(self):
        self.login_as_kader()
        pgrst_error = RuntimeError(
            "{'message': \"Could not find the table 'public.pemeriksaan_balita' in the schema cache\", 'code': 'PGRST205'}"
        )

        def read_balita(require_supabase=False):
            if require_supabase:
                raise pgrst_error
            return pd.DataFrame()

        with (
            patch.object(web_app.database, "get_db_status", return_value={"status": "connected", "is_supabase": True}),
            patch.object(web_app.database, "get_pemeriksaan_balita", side_effect=read_balita),
            patch.object(web_app.database, "get_pemeriksaan_ibu", return_value=pd.DataFrame()),
            patch.object(web_app.database, "get_all_laporan", return_value=pd.DataFrame()),
        ):
            with self.assertLogs(web_app.app.logger, level="ERROR"):
                response = self.client.get("/laporan/ekspor/pdf", follow_redirects=True)
        html = response.data.decode("utf-8")
        self.assertIn("Ekspor PDF gagal", html)
        self.assertIn("database/schema.sql", html)
        self.assertNotIn("schema cache", html)

    def test_mobile_balita_form_uses_direct_numeric_weight_input(self):
        self.login_as_kader()
        empty_participants = pd.DataFrame(columns=["id_peserta", "nama", "jenis_peserta"])
        with (
            patch.object(web_app.database, "get_all_peserta", return_value=empty_participants),
            patch.object(web_app.database, "get_pemeriksaan_balita", return_value=pd.DataFrame()),
        ):
            response = self.client.get("/kader/pemeriksaan-balita")
        html = response.data.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        self.assertIn('type="number" inputmode="decimal" min="0.5" max="50"', html)
        self.assertNotIn('<select class="form-select" id="inputBB"', html)

    def test_education_supports_gizi_category_and_contextual_icon(self):
        client = MemoryEdukasiClient()
        with (
            patch.object(edukasi, "get_supabase_client", return_value=client),
            patch.object(edukasi, "is_connected", return_value=True),
        ):
            success, message = edukasi.save_edukasi_content("kader-uuid-1", {
                "judul": "Panduan Protein Hewani Balita",
                "kategori": "Gizi",
                "ringkasan": "Telur dan ikan sangat efektif cegah stunting.",
                "konten": "Materi lengkap nutrisi protein hewani harian untuk tumbuh kembang optimal.",
            }, idempotency_key="gizi-test-key")
            self.assertTrue(success, message)
            records, err = edukasi.get_edukasi_records()
            self.assertEqual(err, "")
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["kategori"], "Gizi")
            self.assertEqual(records[0]["ikon"], "🥗")

    def test_education_dummy_data_preserved_with_dynamic_articles(self):
        # Memastikan data dummy bawaan tetap utuh
        dummy_list = edukasi.get_edukasi_list()
        self.assertGreaterEqual(len(dummy_list), 6)
        titles = [a["judul"] for a in dummy_list]
        self.assertIn("Pemeriksaan Rutin Kehamilan (ANC 10T)", titles)
        self.assertIn("Pedoman Gizi Seimbang: Isi Piringku", titles)
        self.assertIn("Pemantauan Tumbuh Kembang Setiap Bulan", titles)

        self.login_as_kader()
        mock_dynamic = [{
            "id": 999,
            "slug": "kader-custom-slug",
            "ikon": "🥗",
            "kategori": "Gizi",
            "judul": "Menu MP-ASI Bergizi",
            "ringkasan": "Resep menu lokal",
            "konten": "Isi panduan menu lokal..."
        }]
        with patch.object(web_app.database, "get_edukasi_records", return_value=(mock_dynamic, "")):
            response = self.client.get("/edukasi")
        html = response.data.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        # Kartu materi bawaan tetap tampil
        self.assertIn("Pencegahan Stunting (1.000 HPK)", html)
        self.assertIn("Tahapan MP-ASI Berkelanjutan", html)
        # Materi dinamis dari Supabase juga tampil berdampingan
        self.assertIn("Menu MP-ASI Bergizi", html)
        self.assertIn("Resep menu lokal", html)

    def test_landing_character_animations_and_interactive_focus(self):
        response = self.client.get("/")
        html = response.data.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        # Karakter 1: Kader
        self.assertIn("anim-kader", html)
        self.assertIn("anim-waving-arm", html)
        # Karakter 2: Ibu Hamil
        self.assertIn("anim-pregnant", html)
        self.assertIn("anim-pregnant-hand", html)
        # Karakter 3: Balita
        self.assertIn("anim-child", html)
        self.assertIn("anim-ball", html)
        # Interaktivitas Sorotan Karakter
        self.assertIn("character-interactive-badges", html)
        self.assertIn("triggerCharFocus", html)


if __name__ == "__main__":
    unittest.main()
