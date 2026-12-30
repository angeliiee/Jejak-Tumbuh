import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret")

from app import create_app
from services.export_utils import generate_excel_report, generate_pdf_report
from services.report_service import build_custom_visualization, build_report_payload, filter_frames_by_period


class TestLaporanLengkap(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        self.sample_balita = pd.DataFrame([
            {
                "id_peserta": "BAL001",
                "nama": "Adinda Adelia",
                "jenis_kelamin": "Perempuan",
                "tanggal_pemeriksaan": "2026-01-15",
                "bulan": 1,
                "tahun": 2026,
                "usia_bulan": 24.0,
                "berat_kg": 11.2,
                "tinggi_cm": 85.0,
                "lingkar_kepala_cm": 47.0,
                "z_bb_u": -0.2,
                "z_tb_u": -0.3,
                "status_gizi": "Normal",
                "vitamin_a": "Ya",
                "imunisasi": "Lengkap sesuai usia",
                "nama_orang_tua": "Dewi",
                "alamat_dusun": "Melati",
                "catatan": "Sehat",
            },
            # Duplikat peserta & tanggal identik harus dideduplikasi
            {
                "id_peserta": "BAL001",
                "nama": "Adinda Adelia",
                "jenis_kelamin": "Perempuan",
                "tanggal_pemeriksaan": "2026-01-15",
                "bulan": 1,
                "tahun": 2026,
                "usia_bulan": 24.0,
                "berat_kg": 11.2,
                "tinggi_cm": 85.0,
                "status_gizi": "Normal",
                "vitamin_a": "Ya",
                "imunisasi": "Lengkap sesuai usia",
                "nama_orang_tua": "Dewi",
                "alamat_dusun": "Melati",
            },
            {
                "id_peserta": "BAL002",
                "nama": "Bima Pratama",
                "jenis_kelamin": "Laki-laki",
                "tanggal_pemeriksaan": "2026-02-10",
                "bulan": 2,
                "tahun": 2026,
                "usia_bulan": 18.0,
                "berat_kg": 8.4,
                "tinggi_cm": 74.0,
                "lingkar_kepala_cm": 45.0,
                "z_bb_u": -2.3,
                "z_tb_u": -2.5,
                "status_gizi": "Stunting & Gizi Kurang",
                "vitamin_a": "Tidak",
                "imunisasi": "Belum lengkap",
                "nama_orang_tua": "Siti",
                "alamat_dusun": "Mawar",
                "catatan": "Perlu pemantauan",
            },
        ])

        self.sample_ibu = pd.DataFrame([
            {
                "id_peserta": "IBU001",
                "nama": "Rina Setiawan",
                "tanggal_pemeriksaan": "2026-01-20",
                "bulan": 1,
                "tahun": 2026,
                "usia_ibu_tahun": 27,
                "usia_kehamilan_minggu": 20,
                "berat_kg": 56.0,
                "lila_cm": 24.5,
                "sistol": 110,
                "diastol": 75,
                "hb_gdl": 11.8,
                "tablet_fe": "Diberikan",
                "status_kek": "Normal",
                "status_anemia": "Normal",
                "status_hipertensi": "Normal",
                "risiko": "Risiko rendah",
                "alamat_dusun": "Melati",
            },
            {
                "id_peserta": "IBU002",
                "nama": "Sari Lestari",
                "tanggal_pemeriksaan": "2026-02-12",
                "bulan": 2,
                "tahun": 2026,
                "usia_ibu_tahun": 30,
                "usia_kehamilan_minggu": 28,
                "berat_kg": 52.0,
                "lila_cm": 22.0,
                "sistol": 145,
                "diastol": 95,
                "hb_gdl": 10.2,
                "tablet_fe": "Diberikan",
                "status_kek": "KEK",
                "status_anemia": "Anemia",
                "status_hipertensi": "Hipertensi",
                "risiko": "Risiko tinggi",
                "alamat_dusun": "Kenanga",
                "catatan": "Rujuk Puskesmas",
            },
        ])

    def _login_kader(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = "kader-1"
            sess["user_name"] = "Kader Citra"
            sess["user_role"] = "Kader"

    def test_report_payload_dedup_analytics_interpretations_and_zero_div(self):
        payload = build_report_payload(self.sample_balita, self.sample_ibu, "Semua Periode", "Kader Citra")
        rekap = payload["rekap"]
        self.assertEqual(rekap["total_balita_diperiksa"], 2)  # 3 baris -> 2 setelah dedup
        self.assertEqual(rekap["balita_normal"], 1)
        self.assertEqual(rekap["balita_normal_pct"], 50.0)
        self.assertEqual(rekap["balita_stunting"], 1)
        self.assertEqual(rekap["total_ibu_diperiksa"], 2)
        self.assertEqual(rekap["ibu_kek"], 1)
        self.assertEqual(rekap["ibu_kek_pct"], 50.0)
        self.assertTrue(payload["charts"]["balita_trend"]["available"])
        self.assertTrue(payload["charts"]["ibu_trend"]["available"])
        self.assertIn("50.0%", payload["interpretasi"]["balita_proporsi"])
        self.assertGreaterEqual(len(payload["kesimpulan"]), 2)
        self.assertGreaterEqual(len(payload["rekomendasi"]), 2)

        # Zero denominator safety
        empty_payload = build_report_payload(pd.DataFrame(), pd.DataFrame(), "Januari 2026")
        self.assertEqual(empty_payload["rekap"]["total_pemeriksaan"], 0)
        self.assertEqual(empty_payload["rekap"]["balita_normal_pct"], 0.0)
        self.assertEqual(empty_payload["rekap"]["ibu_kek_pct"], 0.0)

    def test_excel_4_sheets_and_native_charts(self):
        payload = build_report_payload(self.sample_balita, self.sample_ibu, "Semua Periode")
        custom = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "usia_bulan", "berat_kg"
        )
        buf = generate_excel_report(
            "Semua Periode", self.sample_balita, self.sample_ibu, payload["rekap"],
            custom_visualization=custom,
        )
        wb = openpyxl.load_workbook(io.BytesIO(buf.getvalue()))
        self.assertEqual(
            wb.sheetnames,
            [
                "Ringkasan Laporan",
                "Detail Pemeriksaan Balita",
                "Detail Pemeriksaan Ibu Hamil",
                "Visualisasi dan Analisis",
            ],
        )
        ws4 = wb["Visualisasi dan Analisis"]
        self.assertGreaterEqual(len(ws4._charts), 5)
        balita_colors = [
            point.spPr.solidFill.srgbClr
            for point in ws4._charts[0].series[0].data_points
        ]
        self.assertEqual(balita_colors, ["6B9078", "D99B66", "C86D5E", "A68A76"])
        self.assertEqual(
            [point.spPr.solidFill.srgbClr for point in ws4._charts[1].series[0].data_points],
            balita_colors,
        )
        chart_rows = [chart.anchor._from.row for chart in ws4._charts]
        self.assertEqual(chart_rows, sorted(chart_rows))
        self.assertEqual([chart.anchor._from.col for chart in ws4._charts], [3] * 7)
        self.assertEqual(ws4._charts[0].anchor.ext.cx, 6_480_000)
        self.assertEqual(ws4._charts[0].anchor.ext.cy, 3_240_000)
        for chart in ws4._charts:
            title_row = chart.anchor._from.row
            self.assertTrue(str(ws4.cell(title_row, 1).value).startswith("VISUALISASI"))
            self.assertEqual(ws4.cell(title_row + 20, 2).value, "Interpretasi")
            self.assertTrue(ws4.cell(title_row + 21, 2).value)
        def chart_top_in_emu(chart):
            anchor_row = chart.anchor._from.row
            top_points = sum(
                ws4.row_dimensions[row_idx].height or 15
                for row_idx in range(1, anchor_row + 1)
            )
            return top_points * 12_700

        for previous, current in zip(ws4._charts, ws4._charts[1:]):
            previous_end = chart_top_in_emu(previous) + previous.anchor.ext.cy
            current_start = chart_top_in_emu(current)
            self.assertLess(previous_end, current_start)
        self.assertEqual(ws4._charts[4].series[0].graphicalProperties.line.solidFill.srgbClr, "46372E")
        self.assertEqual(ws4._charts[5].series[1].graphicalProperties.line.solidFill.srgbClr, "C86D5E")
        self.assertEqual(ws4.page_setup.fitToWidth, 1)
        sheet4_text = " ".join(
            str(cell.value) for row in ws4.iter_rows() for cell in row if cell.value is not None
        )
        self.assertIn("VISUALISASI DAN INTERPRETASI DATA", sheet4_text)
        self.assertIn("VISUALISASI 1 - PROPORSI STATUS GIZI BALITA", sheet4_text)
        self.assertIn("VISUALISASI 6 - TREN RATA-RATA BERAT BADAN DAN HB IBU HAMIL", sheet4_text)
        self.assertIn("KESIMPULAN LAPORAN", sheet4_text)
        self.assertIn("REKOMENDASI TINDAK LANJUT", sheet4_text)
        self.assertIn("VISUALISASI PILIHAN KADER", sheet4_text)
        self.assertIn(custom["interpretation"], sheet4_text)
        self.assertEqual(ws4.column_dimensions["X"].hidden, True)
        self.assertEqual(str(ws4.page_setup.paperSize), ws4.PAPERSIZE_A3)
        self.assertEqual(ws4.sheet_view.zoomScale, 85)

    def test_pdf_valid_and_multipage_with_landscape_tables(self):
        payload = build_report_payload(self.sample_balita, self.sample_ibu, "Semua Periode")
        custom = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "usia_bulan", "berat_kg"
        )
        buf = generate_pdf_report(
            "Semua Periode", self.sample_balita, self.sample_ibu, payload["rekap"],
            "Kader Citra", custom_visualization=custom,
        )
        data = buf.getvalue()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertGreater(len(data), 5000)

    def test_custom_visualization_matches_field_types_and_has_data_based_interpretation(self):
        scatter = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "usia_bulan", "berat_kg"
        )
        self.assertTrue(scatter["available"])
        self.assertEqual(scatter["chart_type"], "scatter")
        self.assertEqual(len(scatter["x_values"]), 2)
        self.assertIn("korelasi", scatter["interpretation"])

        categorical = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "status_gizi", ""
        )
        self.assertTrue(categorical["available"])
        self.assertEqual(categorical["chart_type"], "bar")
        self.assertIn("50.0%", categorical["interpretation"])

        historical = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "tanggal_pemeriksaan", "berat_kg"
        )
        self.assertTrue(historical["available"])
        self.assertEqual(historical["chart_type"], "line")
        self.assertEqual(historical["labels"], ["2026-01", "2026-02"])

        invalid_pair = build_custom_visualization(
            self.sample_balita, self.sample_ibu, "balita", "status_gizi", "jenis_kelamin"
        )
        self.assertFalse(invalid_pair["available"])
        self.assertIn("numerik", invalid_pair["message"])

    def test_laporan_route_and_period_filter_with_no_store_cache(self):
        self._login_kader()
        with patch("database.get_pemeriksaan_balita", return_value=self.sample_balita), \
             patch("database.get_pemeriksaan_ibu", return_value=self.sample_ibu), \
             patch("database.get_all_laporan", return_value=pd.DataFrame()):
            res = self.client.get(
                "/kader/laporan?bulan=1&tahun=2026&visual_dataset=balita&visual_x=usia_bulan&visual_y=berat_kg"
            )
            self.assertEqual(res.status_code, 200)
            self.assertIn("no-store", res.headers.get("Cache-Control", ""))
            html = res.get_data(as_text=True)
            self.assertIn("Balita Ditimbang", html)
            self.assertIn("Proporsi Status Gizi Balita", html)
            self.assertNotIn("Bima Pratama", html)  # Bulan 2 terfilter keluar
            self.assertIn("customReportChart", html)
            self.assertIn("usia_bulan", html)
            self.assertIn("visual_dataset=balita", html)
            self.assertNotIn("A. Identitas Laporan", html)

    def test_selected_visualization_is_carried_into_both_exports(self):
        self._login_kader()
        query = "?visual_dataset=balita&visual_x=usia_bulan&visual_y=berat_kg"
        with patch("backend.routes.shared_routes.report_requires_supabase", return_value=False), \
             patch("backend.routes.shared_routes.database.get_pemeriksaan_balita", return_value=self.sample_balita), \
             patch("backend.routes.shared_routes.database.get_pemeriksaan_ibu", return_value=self.sample_ibu):
            excel_response = self.client.get("/laporan/ekspor/excel" + query)
            self.assertEqual(excel_response.status_code, 200)
            self.assertIn("attachment;", excel_response.headers["Content-Disposition"])
            wb = openpyxl.load_workbook(io.BytesIO(excel_response.data))
            self.assertGreaterEqual(len(wb["Visualisasi dan Analisis"]._charts), 5)
            sheet_text = " ".join(
                str(cell.value)
                for row in wb["Visualisasi dan Analisis"].iter_rows()
                for cell in row
                if cell.value is not None
            )
            self.assertIn("VISUALISASI PILIHAN KADER", sheet_text)
            self.assertIn("korelasi", sheet_text)

            pdf_response = self.client.get("/laporan/ekspor/pdf" + query)
            self.assertEqual(pdf_response.status_code, 200)
            self.assertEqual(pdf_response.mimetype, "application/pdf")
            self.assertIn("attachment;", pdf_response.headers["Content-Disposition"])
            self.assertIn(".pdf", pdf_response.headers["Content-Disposition"])
            self.assertIn("max-age=0", pdf_response.headers.get("Cache-Control", ""))
            self.assertTrue(pdf_response.data.startswith(b"%PDF"))
            self.assertGreater(len(pdf_response.data), 5000)


if __name__ == "__main__":
    unittest.main()
