"""
====================================================================
JEJAK TUMBUH — POSYANDU DIGITAL
Modul Generator Ekspor Laporan Resmi (Excel .xlsx & PDF)
====================================================================
"""
import io
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

import openpyxl
from openpyxl.chart import BarChart, DoughnutChart, LineChart, PieChart, Reference, ScatterChart, Series
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.series import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from config import Config
from services.report_service import build_report_payload, dedup_exam_df


# The workbook reuses the chart colors already used by Plotly in laporan.html.
WEBSITE_CHART_PALETTE = {
    "normal": "6B9078",
    "kurang": "D99B66",
    "stunting": "C86D5E",
    "lebih": "A68A76",
    "ibu_anemia": "E3B284",
    "ibu_hipertensi": "C86D5E",
    "ibu_risiko_tinggi": "A65A4E",
    "mocha": "46372E",
    "mocha_light": "A68A76",
    "hb": "C86D5E",
}


def _set_chart_point_colors(chart, palette: List[str], point_count: Optional[int] = None) -> None:
    """Warnai kategori satu seri dengan warna status yang dipakai grafik website."""
    if not chart.series or not palette:
        return
    count = point_count or max(len(palette), 4)
    chart.series[0].data_points = [
        DataPoint(idx=i, spPr=GraphicalProperties(solidFill=palette[i % len(palette)]))
        for i in range(count)
    ]


def _set_line_series_colors(chart, palette: List[str]) -> None:
    """Terapkan warna website pada setiap seri grafik tren Excel."""
    for idx, series in enumerate(chart.series):
        color = palette[idx % len(palette)]
        series.graphicalProperties.line.solidFill = color
        series.graphicalProperties.line.width = 25400
        series.marker.symbol = "circle"
        series.marker.size = 6
        series.marker.graphicalProperties.solidFill = color
        series.marker.graphicalProperties.line.solidFill = color


def _format_excel_chart(chart, width: float = 13, height: float = 7.5) -> None:
    """Gunakan ukuran konsisten dan letakkan legenda di bawah grafik."""
    chart.width = width
    chart.height = height
    if chart.legend is not None:
        chart.legend.position = "b"


def _is_missing(val: Any) -> bool:
    if val is None:
        return True
    try:
        return bool(pd.isna(val))
    except Exception:
        return False


def _clean_text(val: Any, default: str = "-") -> str:
    if _is_missing(val):
        return default
    text = str(val).strip()
    if not text or text.lower() in {"nan", "none", "nat"}:
        return default
    return text


def _clean_float(val: Any) -> Optional[float]:
    if _is_missing(val):
        return None
    try:
        num = float(val)
        return None if pd.isna(num) else num
    except (TypeError, ValueError):
        return None


def _clean_int(val: Any) -> Optional[int]:
    num = _clean_float(val)
    return int(round(num)) if num is not None else None


def _format_num_str(val: Any, decimals: int = 2, suffix: str = "") -> str:
    num = _clean_float(val)
    if num is None:
        return "-"
    formatted = f"{num:.{decimals}f}" if decimals > 0 else f"{int(round(num))}"
    return f"{formatted}{suffix}"


def _format_bp(sistol: Any, diastol: Any) -> str:
    s = _clean_int(sistol)
    d = _clean_int(diastol)
    if s is None or d is None:
        return "-"
    return f"{s}/{d}"


def _excel_date(value: Any):
    """Konversi nilai tanggal Supabase/CSV ke objek date native Excel jika memungkinkan."""
    if _is_missing(value):
        return ""
    parsed = pd.to_datetime(value, errors="coerce")
    return parsed.date() if not pd.isna(parsed) else _clean_text(value, "")


def _format_id_date(d: date) -> str:
    bulan_id = [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    ]
    return f"{d.day} {bulan_id[d.month - 1]} {d.year}"


def _status_excel_style(status_text: str):
    """Mengembalikan (PatternFill, Font) semantik lembut untuk kolom status kesehatan."""
    low = (status_text or "").lower()
    if "stunting" in low or "sangat" in low or "risiko tinggi" in low:
        return (
            PatternFill(start_color="FCEBEA", end_color="FCEBEA", fill_type="solid"),
            Font(name="Calibri", size=10, bold=True, color="C0392B"),
        )
    if "kurang" in low or "lebih" in low or "pemantauan" in low:
        return (
            PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
            Font(name="Calibri", size=10, bold=True, color="B45309"),
        )
    if "normal" in low or "risiko rendah" in low:
        return (
            PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid"),
            Font(name="Calibri", size=10, bold=True, color="2E7D32"),
        )
    return None, None


def _status_pdf_color(status_text: str) -> str:
    """Mengembalikan kode warna hex yang konsisten untuk teks status kesehatan di PDF."""
    low = (status_text or "").lower()
    if "stunting" in low or "sangat" in low or "risiko tinggi" in low:
        return "#C0392B"
    if "kurang" in low or "lebih" in low or "pemantauan" in low:
        return "#B45309"
    if "normal" in low or "risiko rendah" in low:
        return "#2E7D32"
    return "#46372E"


def _format_detail_sheet(
    sheet,
    date_cols: tuple = (1,),
    numeric_formats: Optional[Dict[int, str]] = None,
    center_cols: tuple = (2,),
    status_col: Optional[int] = None,
) -> None:
    """Menerapkan freeze panes, filter otomatis, format sel, dan lebar kolom proporsional."""
    sheet.freeze_panes = "A2"
    if sheet.dimensions:
        sheet.auto_filter.ref = sheet.dimensions

    for cell in sheet[1]:
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 32

    for row_idx in range(2, sheet.max_row + 1):
        sheet.row_dimensions[row_idx].height = 20
        for col_idx in range(1, sheet.max_column + 1):
            cell = sheet.cell(row_idx, col_idx)
            if numeric_formats and col_idx in numeric_formats and isinstance(cell.value, (int, float)):
                cell.number_format = numeric_formats[col_idx]
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx in date_cols:
                if isinstance(cell.value, (date, datetime)):
                    cell.number_format = "dd mmmm yyyy"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in center_cols:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

        if status_col is not None:
            s_cell = sheet.cell(row_idx, status_col)
            s_fill, s_font = _status_excel_style(str(s_cell.value or ""))
            if s_fill and s_font:
                s_cell.fill = s_fill
                s_cell.font = s_font
                s_cell.alignment = Alignment(horizontal="center", vertical="center")

    for column in sheet.columns:
        letter = column[0].column_letter
        longest = 0
        for cell in column:
            val = cell.value
            if isinstance(val, (date, datetime)):
                text_len = 18
            elif isinstance(val, float):
                text_len = len(f"{val:.2f}")
            else:
                text_len = len(str(val or ""))
            if text_len > longest:
                longest = text_len
        sheet.column_dimensions[letter].width = min(max(longest + 4, 14), 36)

    sheet.page_setup.orientation = sheet.ORIENTATION_LANDSCAPE
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0


def generate_excel_report(
    periode: str,
    balita_df: pd.DataFrame,
    ibu_df: pd.DataFrame,
    rekap: Dict[str, Any],
    custom_visualization: Optional[Dict[str, Any]] = None,
) -> io.BytesIO:
    """
    Menghasilkan berkas Excel (.xlsx) resmi laporan posyandu 4 sheet:
    1. Ringkasan Laporan
    2. Detail Pemeriksaan Balita
    3. Detail Pemeriksaan Ibu Hamil
    4. Visualisasi dan Analisis (grafik native Excel, interpretasi, kesimpulan, rekomendasi)
    """
    wb = openpyxl.Workbook()
    balita_df = dedup_exam_df(balita_df)
    ibu_df = dedup_exam_df(ibu_df)
    payload = build_report_payload(balita_df, ibu_df, periode)
    rekap = payload["rekap"]
    identitas = payload["identitas"]
    charts_data = payload["charts"]
    interp = payload["interpretasi"]

    # ── PALET WARNA CREAM MOCHA ──
    FILL_DARK = PatternFill(start_color="46372E", end_color="46372E", fill_type="solid")
    FILL_HEADER = PatternFill(start_color="A68A76", end_color="A68A76", fill_type="solid")
    FILL_SUB = PatternFill(start_color="E8DCCB", end_color="E8DCCB", fill_type="solid")
    FILL_ZEBRA = PatternFill(start_color="FAF7F2", end_color="FAF7F2", fill_type="solid")

    FONT_TITLE = Font(name="Calibri", size=14, bold=True, color="46372E")
    FONT_SUBTITLE = Font(name="Calibri", size=11, bold=True, color="8C715E")
    FONT_HEADER = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="46372E")
    FONT_BODY = Font(name="Calibri", size=10, color="333333")

    THIN_BORDER = Border(
        left=Side(style="thin", color="DECFC0"),
        right=Side(style="thin", color="DECFC0"),
        top=Side(style="thin", color="DECFC0"),
        bottom=Side(style="thin", color="DECFC0"),
    )

    # ── SHEET 1: RINGKASAN LAPORAN ──
    ws1 = wb.active
    ws1.title = "Ringkasan Laporan"
    ws1.views.sheetView[0].showGridLines = False
    ws1.freeze_panes = "A6"

    ws1.append([identitas["institusi"]])
    ws1.append([identitas["nama_posyandu"]])
    ws1.append([f"LAPORAN POSYANDU DIGITAL JEJAK TUMBUH — PERIODE: {periode}"])
    ws1.append([f"Tanggal export: {identitas['tanggal_pembuatan']}  |  Sistem: {identitas['jenis_sistem']}"])
    ws1.append([])

    for r_head in range(1, 5):
        ws1.merge_cells(f"A{r_head}:C{r_head}")
        ws1[f"A{r_head}"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[1].height = 18
    ws1.row_dimensions[2].height = 24
    ws1.row_dimensions[3].height = 20
    ws1.row_dimensions[4].height = 18

    ws1["A1"].font = FONT_BOLD
    ws1["A2"].font = FONT_TITLE
    ws1["A3"].font = FONT_SUBTITLE
    ws1["A4"].font = FONT_BODY

    # Identitas & Ringkasan Eksekutif
    ws1.append(["IDENTITAS & RINGKASAN EKSEKUTIF"])
    r_id_title = ws1.max_row
    ws1.merge_cells(f"A{r_id_title}:C{r_id_title}")
    ws1[f"A{r_id_title}"].font = FONT_HEADER
    ws1[f"A{r_id_title}"].fill = FILL_DARK
    ws1.row_dimensions[r_id_title].height = 22

    identitas_rows = [
        ["Nama Sistem", identitas["nama_posyandu"], ""],
        ["Jenis Sistem", identitas["jenis_sistem"], ""],
        ["Periode Laporan", identitas["periode"], ""],
        ["Kategori Laporan", identitas["kategori"], ""],
        ["Tanggal & Waktu Pembuatan", identitas["waktu_pembuatan"], ""],
        ["Total Pemeriksaan Tercatat", identitas["total_pemeriksaan"], f"{identitas['total_balita']} Balita, {identitas['total_ibu']} Ibu Hamil"],
    ]
    if identitas.get("puskesmas"):
        identitas_rows.insert(2, ["Puskesmas Pembina", identitas["puskesmas"], ""])
    for idx_r, row in enumerate(identitas_rows):
        ws1.append(row)
        r_now = ws1.max_row
        for c_i, cell in enumerate(ws1[r_now], start=1):
            cell.font = FONT_BOLD if c_i == 1 else FONT_BODY
            cell.border = THIN_BORDER
            if idx_r % 2 == 1:
                cell.fill = FILL_ZEBRA
            if c_i == 2 and isinstance(row[1], int):
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right")

    ws1.append(["Tujuan Sistem", identitas["tujuan_sistem"], ""])
    purpose_row = ws1.max_row
    ws1.merge_cells(start_row=purpose_row, start_column=2, end_row=purpose_row, end_column=3)
    ws1[f"A{purpose_row}"].font = FONT_BOLD
    ws1[f"B{purpose_row}"].font = FONT_BODY
    ws1[f"B{purpose_row}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws1.row_dimensions[purpose_row].height = 34
    ws1.append(["Pendahuluan", identitas["pendahuluan"], ""])
    intro_row = ws1.max_row
    ws1.merge_cells(start_row=intro_row, start_column=2, end_row=intro_row, end_column=3)
    ws1[f"A{intro_row}"].font = FONT_BOLD
    ws1[f"B{intro_row}"].font = FONT_BODY
    ws1[f"B{intro_row}"].alignment = Alignment(wrap_text=True, vertical="top")
    ws1.row_dimensions[intro_row].height = 58

    ws1.append([])

    # Tabel Ringkasan Balita
    ws1.append(["REKAPITULASI INDIKATOR BALITA (WHO)"])
    r_bal_title = ws1.max_row
    ws1.merge_cells(f"A{r_bal_title}:C{r_bal_title}")
    ws1[f"A{r_bal_title}"].font = FONT_HEADER
    ws1[f"A{r_bal_title}"].fill = FILL_DARK
    ws1[f"A{r_bal_title}"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[r_bal_title].height = 24

    ws1.append(["Status Antropometri / Indikator", "Jumlah Balita", "Persentase"])
    for cell in ws1[ws1.max_row]:
        cell.font = FONT_BOLD
        cell.fill = FILL_SUB
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")

    tot_bal = int(rekap.get("total_balita_diperiksa", len(balita_df)) or 0)
    balita_stats = [
        ["Normal / Gizi Baik", int(rekap.get("balita_normal", 0) or 0), float(rekap.get("balita_normal_pct", 0) or 0) / 100.0],
        ["Gizi Kurang (Underweight)", int(rekap.get("balita_kurang", 0) or 0), float(rekap.get("balita_kurang_pct", 0) or 0) / 100.0],
        ["Stunting (Pendek / Sangat Pendek)", int(rekap.get("balita_stunting", 0) or 0), float(rekap.get("balita_stunting_pct", 0) or 0) / 100.0],
        ["Risiko Gizi Lebih", int(rekap.get("balita_lebih", 0) or 0), float(rekap.get("balita_lebih_pct", 0) or 0) / 100.0],
        ["TOTAL BALITA DIPERIKSA", tot_bal, 1.0 if tot_bal > 0 else 0.0],
    ]
    for idx_r, row in enumerate(balita_stats):
        ws1.append(row)
        is_total = idx_r == len(balita_stats) - 1
        r_now = ws1.max_row
        for c_i, cell in enumerate(ws1[r_now], start=1):
            cell.font = FONT_BOLD if is_total else FONT_BODY
            cell.border = THIN_BORDER
            if is_total:
                cell.fill = FILL_SUB
            elif idx_r % 2 == 1:
                cell.fill = FILL_ZEBRA
            if c_i == 2:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right")
            elif c_i == 3:
                cell.number_format = "0.0%"
                cell.alignment = Alignment(horizontal="right")

    ws1.append([])

    # Tabel Ringkasan Ibu Hamil
    ws1.append(["REKAPITULASI KESEHATAN IBU HAMIL (KEMENKES RI)"])
    r_ibu_title = ws1.max_row
    ws1.merge_cells(f"A{r_ibu_title}:C{r_ibu_title}")
    ws1[f"A{r_ibu_title}"].font = FONT_HEADER
    ws1[f"A{r_ibu_title}"].fill = FILL_DARK
    ws1[f"A{r_ibu_title}"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[r_ibu_title].height = 24

    ws1.append(["Indikator Faktor Risiko Maternal", "Jumlah Ibu", "Persentase & Keterangan"])
    for cell in ws1[ws1.max_row]:
        cell.font = FONT_BOLD
        cell.fill = FILL_SUB
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")

    ibu_stats = [
        ["Total Ibu Hamil Diperiksa ANC", int(rekap.get("total_ibu_diperiksa", len(ibu_df)) or 0), "100.0% kunjungan tercatat" if rekap.get("total_ibu_diperiksa", 0) > 0 else "0.0%"],
        ["Indikasi KEK (LILA < 23.5 cm)", int(rekap.get("ibu_kek", 0) or 0), f"{rekap.get('ibu_kek_pct', 0.0)}%"],
        ["Indikasi Anemia (Hb < 11.0 g/dL)", int(rekap.get("ibu_anemia", 0) or 0), f"{rekap.get('ibu_anemia_pct', 0.0)}%"],
        ["Tekanan Darah Tinggi (>= 140/90 mmHg)", int(rekap.get("ibu_hipertensi", 0) or 0), f"{rekap.get('ibu_hipertensi_pct', 0.0)}%"],
        ["Ibu Hamil Perlu Pemantauan", int(rekap.get("ibu_perlu_pemantauan", 0) or 0), f"{rekap.get('ibu_perlu_pemantauan_pct', 0.0)}%"],
        ["Ibu Hamil Risiko Tinggi", int(rekap.get("ibu_risiko_tinggi", 0) or 0), f"{rekap.get('ibu_risiko_tinggi_pct', 0.0)}% (koordinasi faskes)"],
    ]
    for idx_r, row in enumerate(ibu_stats):
        ws1.append(row)
        r_now = ws1.max_row
        for c_i, cell in enumerate(ws1[r_now], start=1):
            cell.font = FONT_BOLD if idx_r == len(ibu_stats) - 1 else FONT_BODY
            cell.border = THIN_BORDER
            if idx_r % 2 == 1:
                cell.fill = FILL_ZEBRA
            if c_i == 2:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right")

    ws1.column_dimensions["A"].width = 44
    ws1.column_dimensions["B"].width = 24
    ws1.column_dimensions["C"].width = 34
    ws1.page_setup.orientation = ws1.ORIENTATION_PORTRAIT
    ws1.page_setup.paperSize = ws1.PAPERSIZE_A4
    ws1.sheet_properties.pageSetUpPr.fitToPage = True
    ws1.page_setup.fitToWidth = 1
    ws1.page_setup.fitToHeight = 1

    # ── SHEET 2: DATA PEMERIKSAAN BALITA ──
    ws2 = wb.create_sheet(title="Detail Pemeriksaan Balita")
    ws2.views.sheetView[0].showGridLines = False

    headers_balita = [
        "Tanggal Periksa", "ID Peserta", "Nama Balita", "Jenis Kelamin",
        "Usia (Bulan)", "Berat (kg)", "Tinggi (cm)", "Lingkar Kepala (cm)",
        "Z-BB/U", "Z-TB/U", "Status Gizi WHO", "Vitamin A",
        "Imunisasi", "Nama Orang Tua", "Dusun", "Catatan", "Jadwal Berikutnya",
    ]
    ws2.append(headers_balita)
    for cell in ws2[1]:
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER

    if not balita_df.empty:
        sorted_b = balita_df.sort_values("tanggal_pemeriksaan", ascending=False) if "tanggal_pemeriksaan" in balita_df.columns else balita_df
        for seq_idx, (_, r) in enumerate(sorted_b.iterrows()):
            row_vals = [
                _excel_date(r.get("tanggal_pemeriksaan")),
                _clean_text(r.get("id_peserta")),
                _clean_text(r.get("nama")),
                _clean_text(r.get("jenis_kelamin")),
                _clean_float(r.get("usia_bulan")),
                _clean_float(r.get("berat_kg")),
                _clean_float(r.get("tinggi_cm")),
                _clean_float(r.get("lingkar_kepala_cm")),
                _clean_float(r.get("z_bb_u")),
                _clean_float(r.get("z_tb_u")),
                _clean_text(r.get("status_gizi")),
                _clean_text(r.get("vitamin_a")),
                _clean_text(r.get("imunisasi")),
                _clean_text(r.get("nama_orang_tua")),
                _clean_text(r.get("alamat_dusun")),
                _clean_text(r.get("catatan")),
                _excel_date(r.get("jadwal_berikutnya")),
            ]
            ws2.append(row_vals)
            for cell in ws2[ws2.max_row]:
                cell.font = FONT_BODY
                cell.border = THIN_BORDER
                if seq_idx % 2 == 1:
                    cell.fill = FILL_ZEBRA

    _format_detail_sheet(
        ws2,
        date_cols=(1, 17),
        numeric_formats={5: "0.0", 6: "0.00", 7: "0.0", 8: "0.0", 9: "0.00", 10: "0.00"},
        center_cols=(2, 4, 12),
        status_col=11,
    )

    # ── SHEET 3: DATA PEMERIKSAAN IBU HAMIL ──
    ws3 = wb.create_sheet(title="Detail Pemeriksaan Ibu Hamil")
    ws3.views.sheetView[0].showGridLines = False

    headers_ibu = [
        "Tanggal Periksa", "ID Peserta", "Nama Ibu", "Usia Ibu (Th)",
        "Usia Hamil (Mgg)", "Berat (kg)", "LILA (cm)", "Tekanan Darah",
        "Hb (g/dL)", "TFU (cm)", "DJJ (bpm)", "Tablet Fe",
        "Status KEK", "Status Anemia", "Tingkat Risiko", "Dusun", "Catatan", "Jadwal Berikutnya",
    ]
    ws3.append(headers_ibu)
    for cell in ws3[1]:
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER

    if not ibu_df.empty:
        sorted_i = ibu_df.sort_values("tanggal_pemeriksaan", ascending=False) if "tanggal_pemeriksaan" in ibu_df.columns else ibu_df
        for seq_idx, (_, r) in enumerate(sorted_i.iterrows()):
            row_vals = [
                _excel_date(r.get("tanggal_pemeriksaan")),
                _clean_text(r.get("id_peserta")),
                _clean_text(r.get("nama")),
                _clean_int(r.get("usia_ibu_tahun")),
                _clean_int(r.get("usia_kehamilan_minggu")),
                _clean_float(r.get("berat_kg")),
                _clean_float(r.get("lila_cm")),
                _format_bp(r.get("sistol"), r.get("diastol")),
                _clean_float(r.get("hb_gdl")),
                _clean_float(r.get("tfu_cm")),
                _clean_int(r.get("djj_bpm")),
                _clean_text(r.get("tablet_fe")),
                _clean_text(r.get("status_kek")),
                _clean_text(r.get("status_anemia")),
                _clean_text(r.get("risiko")),
                _clean_text(r.get("alamat_dusun")),
                _clean_text(r.get("catatan")),
                _excel_date(r.get("jadwal_berikutnya")),
            ]
            ws3.append(row_vals)
            for cell in ws3[ws3.max_row]:
                cell.font = FONT_BODY
                cell.border = THIN_BORDER
                if seq_idx % 2 == 1:
                    cell.fill = FILL_ZEBRA

    _format_detail_sheet(
        ws3,
        date_cols=(1, 18),
        numeric_formats={4: "0", 5: "0", 6: "0.00", 7: "0.0", 9: "0.0", 10: "0.0", 11: "0"},
        center_cols=(2, 8, 12, 13, 14),
        status_col=15,
    )

    # ── SHEET 4: VISUALISASI DAN ANALISIS ──
    ws4 = wb.create_sheet(title="Visualisasi dan Analisis")
    ws4.views.sheetView[0].showGridLines = False
    ws4.sheet_view.zoomScale = 85

    ws4.append([f"VISUALISASI, INTERPRETASI, KESIMPULAN & REKOMENDASI - PERIODE {periode}"])
    ws4.merge_cells("A1:O1")
    ws4["A1"].font = FONT_TITLE
    ws4["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws4.row_dimensions[1].height = 28
    ws4.append(["VISUALISASI DAN INTERPRETASI DATA"])
    ws4.merge_cells("A2:O2")
    ws4["A2"].font = FONT_HEADER
    ws4["A2"].fill = FILL_DARK
    ws4["A2"].alignment = Alignment(horizontal="left", vertical="center")
    ws4.row_dimensions[2].height = 24

    # Data sumber grafik diletakkan pada kolom bantu tersembunyi agar area
    # visualisasi hanya berisi grafik dan interpretasi yang berpasangan.
    support_col = 24  # X
    support_row = 1
    for col_idx in range(support_col, support_col + 3):
        ws4.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].hidden = True

    def _write_chart_source(headers: List[str], rows: List[List[Any]]):
        nonlocal support_row
        header_row = support_row
        for col_offset, value in enumerate(headers):
            ws4.cell(header_row, support_col + col_offset, value)
        for row_offset, values in enumerate(rows, start=1):
            for col_offset, value in enumerate(values):
                ws4.cell(header_row + row_offset, support_col + col_offset, value)
        last_row = header_row + len(rows)
        support_row = last_row + 2
        return header_row, last_row

    def _category_chart_source(labels: List[str], values: List[Any]):
        return _write_chart_source(["Kategori", "Jumlah"], [[label, value] for label, value in zip(labels, values)])

    def _make_bar_chart(title: str, source, x_title: str, y_title: str, palette: Optional[List[str]] = None, keep_title: bool = False):
        first_row, last_row = source
        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        # Judul lengkap ditampilkan sebagai heading blok di atas grafik.
        chart.title = title if keep_title else None
        chart.x_axis.title = x_title
        chart.y_axis.title = y_title
        chart.add_data(Reference(ws4, min_col=support_col + 1, min_row=first_row, max_row=last_row), titles_from_data=True)
        chart.set_categories(Reference(ws4, min_col=support_col, min_row=first_row + 1, max_row=last_row))
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showVal = True
        chart.dataLabels.dLblPos = "outEnd"
        chart.legend = None
        if palette:
            _set_chart_point_colors(chart, palette, point_count=last_row - first_row)
        chart.visible_cells_only = False
        return chart

    def _make_pie_chart(title: str, source, palette: List[str], doughnut: bool = False):
        first_row, last_row = source
        chart = DoughnutChart() if doughnut else PieChart()
        chart.style = 10
        chart.title = None
        chart.add_data(Reference(ws4, min_col=support_col + 1, min_row=first_row, max_row=last_row), titles_from_data=True)
        chart.set_categories(Reference(ws4, min_col=support_col, min_row=first_row + 1, max_row=last_row))
        chart.dataLabels = DataLabelList()
        chart.dataLabels.showPercent = True
        chart.dataLabels.showVal = False
        chart.dataLabels.showCatName = False
        _set_chart_point_colors(chart, palette, point_count=last_row - first_row)
        chart.visible_cells_only = False
        _format_excel_chart(chart, width=18, height=9)
        return chart

    def _make_line_chart(title: str, source, y_title: str):
        first_row, last_row = source
        chart = LineChart()
        chart.style = 10
        chart.title = None
        chart.x_axis.title = "Periode pemeriksaan"
        chart.y_axis.title = y_title
        chart.add_data(Reference(ws4, min_col=support_col + 1, max_col=support_col + 2, min_row=first_row, max_row=last_row), titles_from_data=True)
        chart.set_categories(Reference(ws4, min_col=support_col, min_row=first_row + 1, max_row=last_row))
        chart.visible_cells_only = False
        return chart

    visual_row = 4
    visual_block_rows = []

    def _add_visualization(title: str, chart, interpretation: str, unavailable_message: str = ""):
        nonlocal visual_row
        title_row = visual_row
        ws4.merge_cells(start_row=title_row, start_column=1, end_row=title_row, end_column=15)
        title_cell = ws4.cell(title_row, 1, title)
        title_cell.font = FONT_HEADER
        title_cell.fill = FILL_HEADER
        title_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        for col_idx in range(1, 16):
            ws4.cell(title_row, col_idx).fill = FILL_HEADER
        ws4.row_dimensions[title_row].height = 24

        if chart is not None:
            _format_excel_chart(chart, width=18, height=9)
            chart.visible_cells_only = False
            ws4.add_chart(chart, f"D{title_row + 1}")
            interpretation_title_row = title_row + 20
        else:
            message_row = title_row + 1
            ws4.merge_cells(start_row=message_row, start_column=2, end_row=message_row, end_column=15)
            message_cell = ws4.cell(message_row, 2, unavailable_message or "Data belum tersedia pada periode ini.")
            message_cell.font = FONT_BODY
            message_cell.fill = FILL_ZEBRA
            message_cell.alignment = Alignment(wrap_text=True, vertical="center")
            ws4.row_dimensions[message_row].height = 34
            interpretation_title_row = title_row + 3

        ws4.merge_cells(start_row=interpretation_title_row, start_column=2, end_row=interpretation_title_row, end_column=15)
        label_cell = ws4.cell(interpretation_title_row, 2, "Interpretasi")
        label_cell.font = FONT_BOLD
        label_cell.fill = FILL_SUB
        label_cell.alignment = Alignment(horizontal="left", vertical="center")
        for col_idx in range(2, 16):
            ws4.cell(interpretation_title_row, col_idx).fill = FILL_SUB
        ws4.row_dimensions[interpretation_title_row].height = 20

        body_row = interpretation_title_row + 1
        ws4.merge_cells(start_row=body_row, start_column=2, end_row=body_row, end_column=15)
        body_cell = ws4.cell(body_row, 2, interpretation)
        body_cell.font = FONT_BODY
        body_cell.fill = FILL_ZEBRA
        body_cell.border = THIN_BORDER
        body_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws4.row_dimensions[body_row].height = 42
        visual_block_rows.append((title_row, body_row))
        visual_row = body_row + 3

    balita_labels = charts_data["balita_status"]["labels"]
    balita_values = charts_data["balita_status"]["values"]
    balita_source = _category_chart_source(balita_labels, balita_values)
    ibu_factor_labels = charts_data["ibu_risiko"]["labels"]
    ibu_factor_values = charts_data["ibu_risiko"]["values"]
    ibu_factor_source = _category_chart_source(ibu_factor_labels, ibu_factor_values)
    ibu_condition_labels = charts_data["ibu_kondisi"]["labels"]
    ibu_condition_values = charts_data["ibu_kondisi"]["values"]
    ibu_condition_source = _category_chart_source(ibu_condition_labels, ibu_condition_values)

    tot_bal = int(rekap.get("total_balita_diperiksa", len(balita_df)) or 0)
    tot_ibu = int(rekap.get("total_ibu_diperiksa", len(ibu_df)) or 0)

    balita_palette = [
        WEBSITE_CHART_PALETTE["normal"], WEBSITE_CHART_PALETTE["kurang"],
        WEBSITE_CHART_PALETTE["stunting"], WEBSITE_CHART_PALETTE["lebih"],
    ]
    ibu_risk_palette = [
        WEBSITE_CHART_PALETTE["kurang"], WEBSITE_CHART_PALETTE["ibu_anemia"],
        WEBSITE_CHART_PALETTE["ibu_hipertensi"], WEBSITE_CHART_PALETTE["ibu_risiko_tinggi"],
    ]

    _add_visualization(
        "VISUALISASI 1 - PROPORSI STATUS GIZI BALITA",
        _make_pie_chart("Proporsi Status Gizi Balita", balita_source, balita_palette, doughnut=True) if tot_bal > 0 else None,
        interp["balita_proporsi"],
        "Data pemeriksaan balita belum tersedia pada periode ini.",
    )
    _add_visualization(
        "VISUALISASI 2 - PERBANDINGAN JUMLAH BALITA BERDASARKAN STATUS GIZI",
        _make_bar_chart("Perbandingan Jumlah Balita per Status Gizi", balita_source, "Kategori Status Gizi", "Jumlah Balita (Anak)", balita_palette) if tot_bal > 0 else None,
        interp["balita_perbandingan"],
        "Data pemeriksaan balita belum tersedia pada periode ini.",
    )
    _add_visualization(
        "VISUALISASI 3 - FAKTOR RISIKO IBU HAMIL",
        _make_bar_chart("Faktor Risiko Ibu Hamil (ANC)", ibu_factor_source, "Faktor Risiko Maternal", "Jumlah Kasus", ibu_risk_palette) if tot_ibu > 0 else None,
        interp["ibu_risiko_bar"],
        "Data pemeriksaan ibu hamil belum tersedia pada periode ini.",
    )
    _add_visualization(
        "VISUALISASI 4 - PROPORSI KONDISI KESEHATAN IBU HAMIL",
        _make_pie_chart("Proporsi Kondisi Kesehatan Ibu Hamil", ibu_condition_source, [
            WEBSITE_CHART_PALETTE["normal"], WEBSITE_CHART_PALETTE["kurang"], WEBSITE_CHART_PALETTE["stunting"],
        ]) if tot_ibu > 0 else None,
        interp["ibu_kondisi_pie"],
        "Data pemeriksaan ibu hamil belum tersedia pada periode ini.",
    )

    bal_trend = charts_data["balita_trend"]
    if bal_trend.get("available"):
        bal_trend_source = _write_chart_source(
            ["Periode", "Rata-rata Berat (kg)", "Rata-rata Tinggi (cm)"],
            [[label, berat, tinggi] for label, berat, tinggi in zip(bal_trend["labels"], bal_trend["avg_berat"], bal_trend["avg_tinggi"])],
        )
        bal_trend_chart = _make_line_chart("Tren Rata-rata Antropometri Balita", bal_trend_source, "Rata-rata pengukuran (kg / cm)")
        _set_line_series_colors(bal_trend_chart, [WEBSITE_CHART_PALETTE["mocha"], WEBSITE_CHART_PALETTE["mocha_light"]])
    else:
        bal_trend_chart = None
    _add_visualization(
        "VISUALISASI 5 - TREN RATA-RATA ANTROPOMETRI BALITA",
        bal_trend_chart,
        interp["balita_tren"],
        "Tren ditampilkan jika tersedia sedikitnya dua titik waktu pemeriksaan yang berbeda.",
    )

    ibu_trend = charts_data["ibu_trend"]
    if ibu_trend.get("available"):
        ibu_trend_source = _write_chart_source(
            ["Periode", "Rata-rata Berat (kg)", "Rata-rata Hb (g/dL)"],
            [[label, berat, hb] for label, berat, hb in zip(ibu_trend["labels"], ibu_trend["avg_berat"], ibu_trend["avg_hb"])],
        )
        ibu_trend_chart = _make_line_chart("Tren Rata-rata Berat dan Hb Ibu Hamil", ibu_trend_source, "Rata-rata pengukuran (kg / g/dL)")
        _set_line_series_colors(ibu_trend_chart, [WEBSITE_CHART_PALETTE["mocha"], WEBSITE_CHART_PALETTE["hb"]])
    else:
        ibu_trend_chart = None
    _add_visualization(
        "VISUALISASI 6 - TREN RATA-RATA BERAT BADAN DAN HB IBU HAMIL",
        ibu_trend_chart,
        interp["ibu_tren"],
        "Tren ditampilkan jika tersedia sedikitnya dua titik waktu pemeriksaan yang berbeda.",
    )

    if custom_visualization:
        custom_chart = None
        if custom_visualization.get("available"):
            chart_type = custom_visualization["chart_type"]
            if chart_type == "scatter":
                source = _write_chart_source(
                    [custom_visualization["x_label"], custom_visualization["y_label"]],
                    [[x_value, y_value] for x_value, y_value in zip(custom_visualization["x_values"], custom_visualization["y_values"])],
                )
                first_row, last_row = source
                custom_chart = ScatterChart()
                custom_chart.title = f"{custom_visualization['x_label']} dibanding {custom_visualization['y_label']}"
                custom_chart.x_axis.title = custom_visualization["x_label"]
                custom_chart.y_axis.title = custom_visualization["y_label"]
                custom_chart.series.append(Series(
                    Reference(ws4, min_col=support_col + 1, min_row=first_row + 1, max_row=last_row),
                    Reference(ws4, min_col=support_col, min_row=first_row + 1, max_row=last_row),
                    title=custom_visualization["y_label"],
                ))
                _set_line_series_colors(custom_chart, [WEBSITE_CHART_PALETTE["mocha_light"]])
                custom_chart.legend = None
            else:
                labels = custom_visualization["labels"]
                values = custom_visualization["values"] if chart_type == "bar" else custom_visualization["y_values"]
                source = _write_chart_source(
                    [custom_visualization["x_label"], custom_visualization["y_label"] or "Jumlah"],
                    [[label, value] for label, value in zip(labels, values)],
                )
                if chart_type == "bar":
                    custom_chart = _make_bar_chart(
                        f"{custom_visualization['y_label']} menurut {custom_visualization['x_label']}" if custom_visualization.get("y_key") else f"Jumlah berdasarkan {custom_visualization['x_label']}",
                        source,
                        custom_visualization["x_label"],
                        custom_visualization["y_label"] or "Jumlah",
                        ["6B9078", "D99B66", "C86D5E", "A68A76"],
                        keep_title=True,
                    )
                else:
                    first_row, last_row = source
                    custom_chart = LineChart()
                    custom_chart.title = custom_visualization["y_label"]
                    custom_chart.x_axis.title = custom_visualization["x_label"]
                    custom_chart.y_axis.title = custom_visualization["y_label"]
                    custom_chart.add_data(Reference(ws4, min_col=support_col + 1, min_row=first_row, max_row=last_row), titles_from_data=True)
                    custom_chart.set_categories(Reference(ws4, min_col=support_col, min_row=first_row + 1, max_row=last_row))
                    _set_line_series_colors(custom_chart, [WEBSITE_CHART_PALETTE["mocha_light"]])
            custom_chart.visible_cells_only = False
        _add_visualization(
            "VISUALISASI PILIHAN KADER",
            custom_chart,
            custom_visualization.get("interpretation") or custom_visualization.get("message") or "Data belum tersedia untuk visualisasi yang dipilih.",
            custom_visualization.get("message") or "Data belum tersedia untuk visualisasi yang dipilih.",
        )

    def _add_narrative_block(title: str, items: List[str]):
        nonlocal visual_row
        title_row = visual_row
        ws4.merge_cells(start_row=title_row, start_column=1, end_row=title_row, end_column=15)
        title_cell = ws4.cell(title_row, 1, title)
        title_cell.font = FONT_HEADER
        title_cell.fill = FILL_DARK
        title_cell.alignment = Alignment(horizontal="left", vertical="center")
        for col_idx in range(1, 16):
            ws4.cell(title_row, col_idx).fill = FILL_DARK
        ws4.row_dimensions[title_row].height = 24
        for item in items:
            body_row = ws4.max_row + 1
            ws4.merge_cells(start_row=body_row, start_column=2, end_row=body_row, end_column=15)
            body_cell = ws4.cell(body_row, 2, item)
            body_cell.font = FONT_BODY
            body_cell.fill = FILL_ZEBRA
            body_cell.border = THIN_BORDER
            body_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws4.row_dimensions[body_row].height = 36
        visual_row = ws4.max_row + 2

    _add_narrative_block("KESIMPULAN LAPORAN", payload["kesimpulan"])
    _add_narrative_block("REKOMENDASI TINDAK LANJUT", payload["rekomendasi"])

    # Grafik utama dipusatkan pada kolom D dalam area A:O.
    for col_idx in range(1, 16):
        ws4.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 11
    ws4.page_setup.orientation = ws4.ORIENTATION_LANDSCAPE
    ws4.page_setup.paperSize = ws4.PAPERSIZE_A3
    ws4.sheet_properties.pageSetUpPr.fitToPage = True
    ws4.page_setup.fitToWidth = 1
    ws4.page_setup.fitToHeight = 0
    ws4.page_margins.left = 0.25
    ws4.page_margins.right = 0.25
    ws4.page_margins.top = 0.45
    ws4.page_margins.bottom = 0.45
    ws4.print_options.horizontalCentered = True
    ws4.print_title_rows = "1:2"
    ws4.print_area = f"A1:O{ws4.max_row}"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


class _NumberedPosyanduCanvas(rl_canvas.Canvas):
    """Canvas ReportLab dengan nomor halaman total (Halaman X dari Y) serta header & footer resmi."""

    def __init__(self, *args, logo_path: Optional[Path] = None, periode: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []
        self._logo_path = logo_path
        self._periode = periode

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(num_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int):
        self.saveState()
        page_num = self.getPageNumber()
        width, height = self._pagesize

        if page_num == 1:
            if self._logo_path and self._logo_path.exists():
                self.drawImage(
                    ImageReader(str(self._logo_path)),
                    36,
                    height - 62,
                    width=36,
                    height=36,
                    preserveAspectRatio=True,
                    mask="auto",
                )
        else:
            if self._logo_path and self._logo_path.exists():
                self.drawImage(
                    ImageReader(str(self._logo_path)),
                    36,
                    height - 46,
                    width=22,
                    height=22,
                    preserveAspectRatio=True,
                    mask="auto",
                )
            self.setFont("Helvetica-Bold", 8.5)
            self.setFillColor(colors.HexColor("#46372E"))
            self.drawString(64, height - 38, f"{Config.POSYANDU_NAME} — Laporan Periode {self._periode}")
            self.setStrokeColor(colors.HexColor("#DECFC0"))
            self.setLineWidth(0.75)
            self.line(36, height - 50, width - 36, height - 50)

        self.setStrokeColor(colors.HexColor("#DECFC0"))
        self.setLineWidth(0.6)
        self.line(36, 36, width - 36, 36)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#6E5B50"))
        footer_parts = ["JEJAK TUMBUH"]
        if Config.POSYANDU_PUSKESMAS:
            footer_parts.append(Config.POSYANDU_PUSKESMAS)
        footer_parts.append(f"Dicetak {_format_id_date(date.today())}")
        self.drawString(36, 23, " · ".join(footer_parts))
        self.drawRightString(width - 36, 23, f"Halaman {page_num} dari {page_count}")
        self.restoreState()


def _make_pie_drawing(title: str, labels: List[str], values: List[int], palette: List[str], width: int = 245, height: int = 165) -> Drawing:
    d = Drawing(width, height)
    d.add(String(width / 2, height - 14, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.5, fillColor=colors.HexColor("#46372E")))
    total = sum(values)
    if total <= 0:
        d.add(String(width / 2, height / 2, "Data belum tersedia pada periode ini.", textAnchor="middle", fontName="Helvetica", fontSize=8, fillColor=colors.HexColor("#6E5B50")))
        return d

    pie = Pie()
    pie.x = 22
    pie.y = 24
    pie.width = 96
    pie.height = 96
    pie.data = values
    pie.labels = [f"{v}" for v in values]
    pie.slices.strokeWidth = 1
    pie.slices.strokeColor = colors.white
    for i, col in enumerate(palette[:len(pie.data)]):
        pie.slices[i].fillColor = colors.HexColor(col)
    d.add(pie)

    leg = Legend()
    leg.x = 132
    leg.y = 108
    leg.fontName = "Helvetica"
    leg.fontSize = 7.2
    leg.dx = 8
    leg.dy = 8
    leg.deltay = 11
    leg.columnMaximum = 6
    leg.colorNamePairs = [
        (colors.HexColor(palette[i % len(palette)]), f"{lbl}: {val} ({round(val / total * 100, 1)}%)")
        for i, (lbl, val) in enumerate(zip(labels, values))
    ]
    d.add(leg)
    return d


def _make_bar_drawing(title: str, labels: List[str], values: List[int], bar_colors: List[str], y_label: str = "Jumlah", width: int = 255, height: int = 165) -> Drawing:
    d = Drawing(width, height)
    d.add(String(width / 2, height - 14, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.5, fillColor=colors.HexColor("#46372E")))
    if not values or sum(values) <= 0:
        d.add(String(width / 2, height / 2, "Data belum tersedia pada periode ini.", textAnchor="middle", fontName="Helvetica", fontSize=8, fillColor=colors.HexColor("#6E5B50")))
        return d

    bc = VerticalBarChart()
    bc.x = 34
    bc.y = 32
    bc.width = width - 50
    bc.height = height - 60
    bc.data = [values if values else [0]]
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.fontName = "Helvetica"
    bc.categoryAxis.labels.fontSize = 6.8
    bc.categoryAxis.labels.boxAnchor = "n"
    bc.valueAxis.valueMin = 0
    max_v = max(values) if values else 1
    bc.valueAxis.valueMax = max(2, int(max_v * 1.25) + 1)
    bc.valueAxis.labels.fontName = "Helvetica"
    bc.valueAxis.labels.fontSize = 7
    bc.barLabelFormat = "%d"
    bc.barLabels.nudge = 5
    bc.barLabels.fontName = "Helvetica-Bold"
    bc.barLabels.fontSize = 7.2
    for i, col in enumerate(bar_colors):
        bc.bars[(0, i)].fillColor = colors.HexColor(col)
        bc.bars[(0, i)].strokeColor = colors.HexColor("#46372E")
        bc.bars[(0, i)].strokeWidth = 0.4
    d.add(bc)
    d.add(String(12, height / 2, y_label, fontName="Helvetica", fontSize=6.8, fillColor=colors.HexColor("#6E5B50")))
    leg = Legend()
    leg.x = width - 105
    leg.y = height - 39
    leg.fontName = "Helvetica"
    leg.fontSize = 6.8
    leg.dx = 7
    leg.dy = 7
    leg.colorNamePairs = [(colors.HexColor(bar_colors[0] if bar_colors else "#A68A76"), y_label)]
    d.add(leg)
    return d


def _make_trend_drawing(title: str, labels: List[str], s1: List[Optional[float]], s2: List[Optional[float]], name1: str, name2: str, width: int = 515, height: int = 155) -> Drawing:
    d = Drawing(width, height)
    d.add(String(width / 2, height - 14, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.8, fillColor=colors.HexColor("#46372E")))

    pts1 = [(i, float(v)) for i, v in enumerate(s1) if v is not None]
    pts2 = [(i, float(v)) for i, v in enumerate(s2) if v is not None]
    series = []
    names = []
    cols = ["#46372E", "#A68A76"]
    if pts1:
        series.append(pts1)
        names.append(name1)
    if pts2:
        series.append(pts2)
        names.append(name2)

    if not series:
        d.add(String(width / 2, height / 2, "Data tren historis belum mencukupi", textAnchor="middle", fontName="Helvetica", fontSize=8, fillColor=colors.HexColor("#6E5B50")))
        return d

    lp = LinePlot()
    lp.x = 42
    lp.y = 34
    lp.width = width - 170
    lp.height = height - 62
    lp.data = series
    lp.xValueAxis.valueMin = 0
    lp.xValueAxis.valueMax = max(1, len(labels) - 1)
    lp.xValueAxis.valueStep = 1
    lp.xValueAxis.labelTextFormat = lambda idx: labels[int(idx)] if 0 <= int(idx) < len(labels) else ""
    lp.xValueAxis.labels.fontName = "Helvetica"
    lp.xValueAxis.labels.fontSize = 6.8
    lp.yValueAxis.labels.fontName = "Helvetica"
    lp.yValueAxis.labels.fontSize = 7

    for i in range(len(series)):
        lp.lines[i].strokeColor = colors.HexColor(cols[i % len(cols)])
        lp.lines[i].strokeWidth = 1.6
        lp.lines[i].symbol = makeMarker("Circle")
        lp.lines[i].symbol.size = 4
    d.add(lp)

    leg = Legend()
    leg.x = width - 118
    leg.y = height - 46
    leg.fontName = "Helvetica"
    leg.fontSize = 7.2
    leg.dx = 8
    leg.dy = 8
    leg.colorNamePairs = [(colors.HexColor(cols[i % len(cols)]), n) for i, n in enumerate(names)]
    d.add(leg)
    return d


def _make_scatter_drawing(title: str, x_values: List[float], y_values: List[float], x_label: str, y_label: str, width: int = 515, height: int = 180) -> Drawing:
    d = Drawing(width, height)
    d.add(String(width / 2, height - 14, title, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.8, fillColor=colors.HexColor("#46372E")))
    if len(x_values) < 2 or len(y_values) < 2:
        d.add(String(width / 2, height / 2, "Data belum mencukupi untuk scatter plot.", textAnchor="middle", fontName="Helvetica", fontSize=8, fillColor=colors.HexColor("#6E5B50")))
        return d
    plot = LinePlot()
    plot.x = 45
    plot.y = 35
    plot.width = width - 75
    plot.height = height - 62
    plot.data = [[(float(x), float(y)) for x, y in zip(x_values, y_values)]]
    plot.xValueAxis.valueMin = min(x_values)
    plot.xValueAxis.valueMax = max(x_values) if max(x_values) > min(x_values) else min(x_values) + 1
    plot.yValueAxis.valueMin = min(y_values)
    plot.yValueAxis.valueMax = max(y_values) if max(y_values) > min(y_values) else min(y_values) + 1
    plot.xValueAxis.labels.fontName = "Helvetica"
    plot.xValueAxis.labels.fontSize = 7
    plot.yValueAxis.labels.fontName = "Helvetica"
    plot.yValueAxis.labels.fontSize = 7
    plot.lines[0].strokeWidth = 0
    plot.lines[0].symbol = makeMarker("Circle")
    plot.lines[0].symbol.size = 4
    plot.lines[0].symbol.fillColor = colors.HexColor("#A68A76")
    d.add(plot)
    d.add(String(width / 2, 10, x_label, textAnchor="middle", fontName="Helvetica", fontSize=7.5, fillColor=colors.HexColor("#6E5B50")))
    d.add(String(8, height / 2, y_label, fontName="Helvetica", fontSize=7.5, fillColor=colors.HexColor("#6E5B50")))
    leg = Legend()
    leg.x = width - 128
    leg.y = height - 38
    leg.fontName = "Helvetica"
    leg.fontSize = 7
    leg.dx = 7
    leg.dy = 7
    leg.colorNamePairs = [(colors.HexColor("#A68A76"), y_label)]
    d.add(leg)
    return d


def generate_pdf_report(
    periode: str,
    balita_df: pd.DataFrame,
    ibu_df: pd.DataFrame,
    rekap: Dict[str, Any],
    dibuat_oleh: str = "Kader Posyandu",
    custom_visualization: Optional[Dict[str, Any]] = None,
) -> io.BytesIO:
    """
    Menghasilkan berkas PDF formal A4 laporan rekapitulasi posyandu lengkap:
    1. Identitas Laporan & Kop Resmi
    2. Ringkasan Eksekutif
    3. Rekapitulasi & Detail Balita (Landscape) + Visualisasi & Interpretasi Balita
    4. Rekapitulasi & Detail Ibu Hamil (Landscape) + Visualisasi & Interpretasi Ibu Hamil
    5. Kesimpulan & Rekomendasi Tindak Lanjut + Lembar Pengesahan
    """
    buf = io.BytesIO()
    balita_df = dedup_exam_df(balita_df)
    ibu_df = dedup_exam_df(ibu_df)
    payload = build_report_payload(balita_df, ibu_df, periode, dibuat_oleh=dibuat_oleh)
    rekap = payload["rekap"]
    identitas = payload["identitas"]
    charts_data = payload["charts"]
    interp = payload["interpretasi"]

    p_w, p_h = A4
    l_w, l_h = landscape(A4)

    doc = BaseDocTemplate(buf, pagesize=A4)
    portrait_frame = Frame(36, 48, p_w - 72, p_h - 108, id="portrait_frame")
    landscape_frame = Frame(36, 48, l_w - 72, l_h - 108, id="landscape_frame")
    doc.addPageTemplates([
        PageTemplate(id="Portrait", frames=[portrait_frame], pagesize=A4),
        PageTemplate(id="Landscape", frames=[landscape_frame], pagesize=landscape(A4)),
    ])

    styles = getSampleStyleSheet()
    style_kop1 = ParagraphStyle(
        "Kop1", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11.5,
        leading=14, alignment=1, textColor=colors.HexColor("#46372E"),
    )
    style_kop2 = ParagraphStyle(
        "Kop2", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10.5,
        leading=13.5, alignment=1, textColor=colors.HexColor("#8C715E"),
    )
    style_sub = ParagraphStyle(
        "KopSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5,
        leading=11.5, alignment=1, textColor=colors.HexColor("#6E5B50"),
    )
    style_sec = ParagraphStyle(
        "SectionHeader", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10,
        leading=13, textColor=colors.HexColor("#46372E"), spaceBefore=6, spaceAfter=4,
    )
    style_body = ParagraphStyle(
        "BodyTextJP", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5,
        leading=12, textColor=colors.HexColor("#333333"), spaceAfter=4,
    )
    style_cell = ParagraphStyle(
        "CellNormal", parent=styles["Normal"], fontName="Helvetica", fontSize=7.6,
        leading=9.8, textColor=colors.HexColor("#333333"),
    )
    style_cell_bold = ParagraphStyle(
        "CellBold", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.6,
        leading=9.8, textColor=colors.HexColor("#46372E"),
    )

    story = []

    # ── 1. COVER LAPORAN ──
    cover_title = ParagraphStyle(
        "ReportCoverTitle", parent=style_kop1, fontSize=19, leading=25,
        textColor=colors.HexColor("#46372E"), spaceAfter=12,
    )
    cover_meta = ParagraphStyle(
        "ReportCoverMeta", parent=style_body, fontSize=11, leading=17,
        alignment=1, textColor=colors.HexColor("#6E5B50"),
    )
    story.append(Spacer(1, 118))
    story.append(Paragraph(escape(identitas["nama_posyandu"]), style_kop2))
    story.append(Spacer(1, 28))
    story.append(Paragraph("LAPORAN POSYANDU DIGITAL<br/>JEJAK TUMBUH", cover_title))
    story.append(HRFlowable(width="58%", thickness=1.8, color=colors.HexColor("#A68A76"), hAlign="CENTER", spaceBefore=8, spaceAfter=18))
    story.append(Paragraph(f"Periode laporan: <b>{escape(identitas['periode'])}</b>", cover_meta))
    story.append(Paragraph(f"Tanggal pembuatan: {escape(identitas['tanggal_pembuatan'])}", cover_meta))
    story.append(Spacer(1, 42))
    story.append(Paragraph(
        "Dokumen ini merupakan hasil rekapitulasi data Posyandu yang tercatat melalui sistem Jejak Tumbuh.",
        cover_meta,
    ))
    story.append(PageBreak())

    # ── 2. IDENTITAS SISTEM & PENDAHULUAN ──
    story.append(Paragraph("1. IDENTITAS JEJAK TUMBUH", style_sec))
    identitas_ringkas = [
        [Paragraph("<b>Nama sistem</b>", style_cell_bold), Paragraph(escape(identitas["nama_posyandu"]), style_cell)],
        [Paragraph("<b>Jenis sistem</b>", style_cell_bold), Paragraph(escape(identitas["jenis_sistem"]), style_cell)],
        [Paragraph("<b>Tujuan</b>", style_cell_bold), Paragraph(escape(identitas["tujuan_sistem"]), style_cell)],
    ]
    if identitas.get("puskesmas"):
        identitas_ringkas.append([
            Paragraph("<b>Puskesmas pembina</b>", style_cell_bold),
            Paragraph(escape(identitas["puskesmas"]), style_cell),
        ])
    identitas_tbl = Table(identitas_ringkas, colWidths=[120, 403])
    identitas_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FAF7F2")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(identitas_tbl)
    story.append(Spacer(1, 10))
    story.append(Paragraph("2. PENDAHULUAN", style_sec))
    story.append(Paragraph(escape(identitas["pendahuluan"]), style_body))
    story.append(Paragraph("3. RINGKASAN EKSEKUTIF", style_sec))

    identitas_tbl = Table([
        [Paragraph("<b>Nama Sistem</b>", style_cell_bold), Paragraph(escape(identitas["nama_posyandu"]), style_cell),
         Paragraph("<b>Periode Laporan</b>", style_cell_bold), Paragraph(escape(identitas["periode"]), style_cell)],
        [Paragraph("<b>Jenis Sistem</b>", style_cell_bold), Paragraph(escape(identitas["jenis_sistem"]), style_cell),
         Paragraph("<b>Waktu Pembuatan</b>", style_cell_bold), Paragraph(escape(identitas["waktu_pembuatan"]), style_cell)],
        [Paragraph("<b>Kategori Laporan</b>", style_cell_bold), Paragraph(escape(identitas["kategori"]), style_cell),
         Paragraph("<b>Total Pemeriksaan</b>", style_cell_bold), Paragraph(f"{identitas['total_pemeriksaan']} pemeriksaan ({identitas['total_balita']} Balita, {identitas['total_ibu']} Ibu Hamil)", style_cell)],
    ], colWidths=[95, 166, 95, 167])
    identitas_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FAF7F2")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(identitas_tbl)
    story.append(Spacer(1, 10))

    # ── 2. RINGKASAN EKSEKUTIF ──
    story.append(Paragraph("2. RINGKASAN EKSEKUTIF", style_sec))
    data_rekap = [
        [
            Paragraph("<b>Indikator Balita (WHO)</b>", style_cell_bold),
            Paragraph("<b>Jumlah &amp; Persentase</b>", style_cell_bold),
            Paragraph("<b>Indikator Ibu Hamil (ANC)</b>", style_cell_bold),
            Paragraph("<b>Jumlah &amp; Persentase</b>", style_cell_bold),
        ],
        [
            Paragraph("Total Balita Diperiksa", style_cell),
            Paragraph(f"{rekap['total_balita_diperiksa']} anak", style_cell),
            Paragraph("Total Ibu Hamil Diperiksa", style_cell),
            Paragraph(f"{rekap['total_ibu_diperiksa']} ibu", style_cell),
        ],
        [
            Paragraph("Gizi Baik / Normal", style_cell),
            Paragraph(f"{rekap['balita_normal']} ({rekap['balita_normal_pct']}%)", style_cell),
            Paragraph("Indikasi KEK (LILA < 23.5 cm)", style_cell),
            Paragraph(f"{rekap['ibu_kek']} ({rekap['ibu_kek_pct']}%)", style_cell),
        ],
        [
            Paragraph("Gizi Kurang (Underweight)", style_cell),
            Paragraph(f"{rekap['balita_kurang']} ({rekap['balita_kurang_pct']}%)", style_cell),
            Paragraph("Indikasi Anemia (Hb < 11.0 g/dL)", style_cell),
            Paragraph(f"{rekap['ibu_anemia']} ({rekap['ibu_anemia_pct']}%)", style_cell),
        ],
        [
            Paragraph("Indikasi Stunting", style_cell),
            Paragraph(f"<b>{rekap['balita_stunting']} ({rekap['balita_stunting_pct']}%)</b>", style_cell),
            Paragraph("Tekanan Darah Tinggi (>=140/90)", style_cell),
            Paragraph(f"{rekap['ibu_hipertensi']} ({rekap['ibu_hipertensi_pct']}%)", style_cell),
        ],
        [
            Paragraph("Risiko Gizi Lebih", style_cell),
            Paragraph(f"{rekap['balita_lebih']} ({rekap['balita_lebih_pct']}%)", style_cell),
            Paragraph("<b>Ibu Hamil Risiko Tinggi</b>", style_cell_bold),
            Paragraph(f"<b>{rekap['ibu_risiko_tinggi']} ({rekap['ibu_risiko_tinggi_pct']}%)</b>", style_cell_bold),
        ],
    ]
    t_rekap = Table(data_rekap, colWidths=[150, 110, 160, 103], repeatRows=1)
    t_rekap.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8DCCB")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F2")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_rekap)
    story.append(Spacer(1, 10))

    # ── 3. VISUALISASI & INTERPRETASI BALITA ──
    story.append(Paragraph("4. VISUALISASI DAN INTERPRETASI DATA BALITA", style_sec))
    d_bal_pie = _make_pie_drawing(
        "Proporsi Status Gizi Balita",
        charts_data["balita_status"]["labels"],
        charts_data["balita_status"]["values"],
        ["#6B9078", "#D99B66", "#C86D5E", "#A68A76"],
    )
    d_bal_bar = _make_bar_drawing(
        "Perbandingan Jumlah Balita per Status",
        ["Normal", "Kurang", "Stunting", "Lebih"],
        charts_data["balita_status"]["values"],
        ["#6B9078", "#D99B66", "#C86D5E", "#A68A76"],
        y_label="Anak",
    )
    story.append(Table([[d_bal_pie, d_bal_bar]], colWidths=[260, 263]))
    story.append(Paragraph(f"<b>Interpretasi Proporsi:</b> {escape(interp['balita_proporsi'])}", style_body))
    story.append(Paragraph(f"<b>Interpretasi Perbandingan:</b> {escape(interp['balita_perbandingan'])}", style_body))

    if charts_data["balita_trend"].get("available"):
        bt = charts_data["balita_trend"]
        story.append(_make_trend_drawing(
            "Tren Rata-rata Berat (kg) & Tinggi Badan (cm) Balita",
            bt["labels"], bt["avg_berat"], bt["avg_tinggi"], "Berat (kg)", "Tinggi (cm)",
        ))
    story.append(Paragraph(f"<b>Interpretasi Tren:</b> {escape(interp['balita_tren'])}", style_body))

    # ── 4. TABEL DETAIL PEMERIKSAAN BALITA (LANDSCAPE) ──
    story.append(NextPageTemplate("Landscape"))
    story.append(PageBreak())
    story.append(Paragraph("5. REKAPITULASI &amp; TABEL DETAIL PEMERIKSAAN BALITA", style_sec))
    if balita_df.empty:
        story.append(Paragraph("<i>Belum ada data pemeriksaan balita pada periode ini.</i>", style_body))
    else:
        sorted_b = balita_df.sort_values("tanggal_pemeriksaan", ascending=False) if "tanggal_pemeriksaan" in balita_df.columns else balita_df
        balita_rows = [[
            Paragraph("<b>Tanggal</b>", style_cell_bold),
            Paragraph("<b>ID / Nama Balita</b>", style_cell_bold),
            Paragraph("<b>Usia</b>", style_cell_bold),
            Paragraph("<b>BB (kg)</b>", style_cell_bold),
            Paragraph("<b>TB (cm)</b>", style_cell_bold),
            Paragraph("<b>Z-BB/U</b>", style_cell_bold),
            Paragraph("<b>Z-TB/U</b>", style_cell_bold),
            Paragraph("<b>Status Gizi</b>", style_cell_bold),
            Paragraph("<b>Vit A / Imunisasi</b>", style_cell_bold),
            Paragraph("<b>Orang Tua / Dusun</b>", style_cell_bold),
        ]]
        for _, row in sorted_b.iterrows():
            tgl_str = _clean_text(row.get("tanggal_pemeriksaan"))[:10]
            nama_bal = _clean_text(row.get("nama"))
            pid = _clean_text(row.get("id_peserta"))
            ortu = _clean_text(row.get("nama_orang_tua"), "")
            dusun = _clean_text(row.get("alamat_dusun"), "")
            ortu_dusun = f"{ortu}" + (f" ({dusun})" if dusun else "") if ortu else (dusun or "-")
            vit_im = f"{_clean_text(row.get('vitamin_a'))} / {_clean_text(row.get('imunisasi'))}"
            status_gizi_text = _clean_text(row.get("status_gizi"))
            status_color = _status_pdf_color(status_gizi_text)
            balita_rows.append([
                Paragraph(escape(tgl_str), style_cell),
                Paragraph(escape(f"{pid} - {nama_bal}"), style_cell),
                Paragraph(escape(_format_num_str(row.get("usia_bulan"), 1, " bln")), style_cell),
                Paragraph(escape(_format_num_str(row.get("berat_kg"), 2)), style_cell),
                Paragraph(escape(_format_num_str(row.get("tinggi_cm"), 1)), style_cell),
                Paragraph(escape(_format_num_str(row.get("z_bb_u"), 2)), style_cell),
                Paragraph(escape(_format_num_str(row.get("z_tb_u"), 2)), style_cell),
                Paragraph(f"<font color='{status_color}'><b>{escape(status_gizi_text)}</b></font>", style_cell),
                Paragraph(escape(vit_im), style_cell),
                Paragraph(escape(ortu_dusun), style_cell),
            ])
        t_balita = Table(
            balita_rows,
            colWidths=[62, 130, 50, 48, 48, 46, 46, 95, 115, 130],
            repeatRows=1,
        )
        t_balita.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8DCCB")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F2")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(t_balita)

    # ── 5. TABEL DETAIL PEMERIKSAAN IBU HAMIL (LANDSCAPE) ──
    story.append(Spacer(1, 14))
    story.append(Paragraph("6. REKAPITULASI &amp; TABEL DETAIL PEMERIKSAAN IBU HAMIL (ANC)", style_sec))
    if ibu_df.empty:
        story.append(Paragraph("<i>Belum ada data pemeriksaan ibu hamil pada periode ini.</i>", style_body))
    else:
        sorted_i = ibu_df.sort_values("tanggal_pemeriksaan", ascending=False) if "tanggal_pemeriksaan" in ibu_df.columns else ibu_df
        maternal_rows = [[
            Paragraph("<b>Tanggal</b>", style_cell_bold),
            Paragraph("<b>ID / Nama Ibu</b>", style_cell_bold),
            Paragraph("<b>Usia Hamil</b>", style_cell_bold),
            Paragraph("<b>BB (kg)</b>", style_cell_bold),
            Paragraph("<b>LILA (cm)</b>", style_cell_bold),
            Paragraph("<b>TD (mmHg)</b>", style_cell_bold),
            Paragraph("<b>Hb (g/dL)</b>", style_cell_bold),
            Paragraph("<b>KEK / Anemia</b>", style_cell_bold),
            Paragraph("<b>Tingkat Risiko</b>", style_cell_bold),
            Paragraph("<b>Dusun / Catatan</b>", style_cell_bold),
        ]]
        for _, row in sorted_i.iterrows():
            tgl_str = _clean_text(row.get("tanggal_pemeriksaan"))[:10]
            pid = _clean_text(row.get("id_peserta"))
            nama_ibu = _clean_text(row.get("nama"))
            kek = _clean_text(row.get("status_kek"))
            anemia = _clean_text(row.get("status_anemia"))
            risiko_text = _clean_text(row.get("risiko"))
            risiko_color = _status_pdf_color(risiko_text)
            dusun_cat = _clean_text(row.get("alamat_dusun"))
            cat = _clean_text(row.get("catatan"), "")
            if cat and cat != "-":
                dusun_cat = f"{dusun_cat} — {cat[:45]}"
            maternal_rows.append([
                Paragraph(escape(tgl_str), style_cell),
                Paragraph(escape(f"{pid} - {nama_ibu}"), style_cell),
                Paragraph(escape(_format_num_str(row.get("usia_kehamilan_minggu"), 0, " mgg")), style_cell),
                Paragraph(escape(_format_num_str(row.get("berat_kg"), 2)), style_cell),
                Paragraph(escape(_format_num_str(row.get("lila_cm"), 1)), style_cell),
                Paragraph(escape(_format_bp(row.get("sistol"), row.get("diastol"))), style_cell),
                Paragraph(escape(_format_num_str(row.get("hb_gdl"), 1)), style_cell),
                Paragraph(escape(f"{kek} / {anemia}"), style_cell),
                Paragraph(f"<font color='{risiko_color}'><b>{escape(risiko_text)}</b></font>", style_cell),
                Paragraph(escape(dusun_cat), style_cell),
            ])
        maternal_table = Table(
            maternal_rows,
            colWidths=[62, 125, 56, 48, 52, 60, 52, 85, 95, 135],
            repeatRows=1,
        )
        maternal_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8DCCB")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F2")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(maternal_table)

    # ── 6. VISUALISASI IBU HAMIL, KESIMPULAN & REKOMENDASI (PORTRAIT) ──
    story.append(NextPageTemplate("Portrait"))
    story.append(PageBreak())
    story.append(Paragraph("7. VISUALISASI DAN INTERPRETASI DATA IBU HAMIL", style_sec))
    d_ibu_bar = _make_bar_drawing(
        "Faktor Risiko Ibu Hamil (ANC)",
        ["KEK", "Anemia", "Hipertensi", "Risiko Tinggi"],
        charts_data["ibu_risiko"]["values"],
        ["#D99B66", "#E3B284", "#C86D5E", "#9E5045"],
        y_label="Kasus",
    )
    d_ibu_pie = _make_pie_drawing(
        "Proporsi Kondisi Kesehatan Ibu Hamil",
        charts_data["ibu_kondisi"]["labels"],
        charts_data["ibu_kondisi"]["values"],
        ["#6B9078", "#D99B66", "#C86D5E"],
    )
    story.append(Table([[d_ibu_bar, d_ibu_pie]], colWidths=[263, 260]))
    story.append(Paragraph(f"<b>Interpretasi Faktor Risiko:</b> {escape(interp['ibu_risiko_bar'])}", style_body))
    story.append(Paragraph(f"<b>Interpretasi Kondisi Maternal:</b> {escape(interp['ibu_kondisi_pie'])}", style_body))

    if charts_data["ibu_trend"].get("available"):
        it = charts_data["ibu_trend"]
        story.append(_make_trend_drawing(
            "Tren Rata-rata Berat (kg) & Hb (g/dL) Ibu Hamil",
            it["labels"], it["avg_berat"], it["avg_hb"], "Berat (kg)", "Hb (g/dL)",
        ))
    story.append(Paragraph(f"<b>Interpretasi Tren:</b> {escape(interp['ibu_tren'])}", style_body))

    story.append(Spacer(1, 8))
    story.append(Paragraph("8. KESIMPULAN DAN PENUTUP", style_sec))
    for item in payload["kesimpulan"]:
        story.append(Paragraph(f"&bull; {escape(item)}", style_body))

    story.append(Spacer(1, 6))
    story.append(Paragraph("9. CATATAN TINDAK LANJUT", style_sec))
    for idx_rec, item in enumerate(payload["rekomendasi"], start=1):
        story.append(Paragraph(f"{idx_rec}. {escape(item)}", style_body))

    if custom_visualization:
        story.append(NextPageTemplate("Portrait"))
        story.append(PageBreak())
        story.append(Paragraph("10. VISUALISASI PILIHAN KADER", style_sec))
        if not custom_visualization.get("available"):
            story.append(Paragraph(escape(custom_visualization.get("message") or "Data belum mencukupi untuk divisualisasikan."), style_body))
        else:
            title = (
                f"{custom_visualization['dataset_label']}: {custom_visualization['x_label']}"
                + (f" dibanding {custom_visualization['y_label']}" if custom_visualization.get("y_key") else "")
            )
            if custom_visualization["chart_type"] == "scatter":
                drawing = _make_scatter_drawing(
                    title,
                    custom_visualization["x_values"],
                    custom_visualization["y_values"],
                    custom_visualization["x_label"],
                    custom_visualization["y_label"],
                )
            elif custom_visualization["chart_type"] == "line":
                drawing = _make_trend_drawing(
                    title,
                    custom_visualization["labels"],
                    custom_visualization["y_values"],
                    [None] * len(custom_visualization["y_values"]),
                    custom_visualization["y_label"],
                    "",
                )
            else:
                drawing = _make_bar_drawing(
                    title,
                    custom_visualization["labels"],
                    custom_visualization["values"],
                    ["#A68A76"] * len(custom_visualization["values"]),
                    y_label=custom_visualization["y_label"] or "Jumlah",
                )
            story.append(drawing)
            story.append(Spacer(1, 8))
            story.append(Paragraph(f"<b>Interpretasi:</b> {escape(custom_visualization['interpretation'])}", style_body))

    story.append(Spacer(1, 16))

    # ── LEMBAR PENGESAHAN TANDA TANGAN ──
    ttd_data = [
        [
            Paragraph("Mengetahui,<br/><b>Bidan Desa / Koordinator Puskesmas</b>", style_kop2),
            Paragraph("Dilaporkan oleh,<br/><b>Kader Posyandu Digital</b>", style_kop2),
        ],
        [Spacer(1, 34), Spacer(1, 34)],
        [
            Paragraph("____________________________<br/>NIP. .....................................", style_sub),
            Paragraph(f"<b>{escape(_clean_text(dibuat_oleh, 'Kader Posyandu'))}</b><br/>Posyandu Digital Jejak Tumbuh", style_sub),
        ],
    ]
    t_ttd = Table(ttd_data, colWidths=[260, 260])
    t_ttd.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(KeepTogether([t_ttd]))

    logo_path = Path(__file__).resolve().parent.parent / "frontend" / "static" / "img" / "logo.jpeg"

    def make_canvas(*args, **kwargs):
        return _NumberedPosyanduCanvas(*args, logo_path=logo_path, periode=str(periode), **kwargs)

    doc.build(story, canvasmaker=make_canvas)
    buf.seek(0)
    return buf
