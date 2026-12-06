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
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import Config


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


def _dedup_exam_df(df: pd.DataFrame) -> pd.DataFrame:
    """Menghapus duplikasi baris pemeriksaan jika terdapat kombinasi peserta & tanggal identik."""
    if df is None or df.empty:
        return pd.DataFrame()
    if {"id_peserta", "tanggal_pemeriksaan"}.issubset(df.columns):
        deduped = df.copy()
        deduped["_dedup_key"] = (
            deduped["id_peserta"].astype(str).str.strip().str.upper()
            + "|"
            + deduped["tanggal_pemeriksaan"].astype(str).str[:10]
        )
        deduped = deduped.drop_duplicates(subset=["_dedup_key"], keep="first").drop(columns=["_dedup_key"])
        return deduped
    return df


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
) -> io.BytesIO:
    """
    Menghasilkan berkas Excel (.xlsx) resmi laporan posyandu
    dengan sheet ringkasan, detail balita, dan detail ibu hamil.
    """
    wb = openpyxl.Workbook()
    balita_df = _dedup_exam_df(balita_df)
    ibu_df = _dedup_exam_df(ibu_df)
    rekap = rekap or {}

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

    today = date.today()
    tanggal_cetak_str = _format_id_date(today)

    # ── SHEET 1: RINGKASAN LAPORAN ──
    ws1 = wb.active
    ws1.title = "Ringkasan Laporan"
    ws1.views.sheetView[0].showGridLines = False
    ws1.freeze_panes = "A6"

    ws1.append([Config.POSYANDU_INSTITUTION])
    ws1.append([Config.POSYANDU_NAME])
    ws1.append([f"LAPORAN REKAPITULASI PELAYANAN POSYANDU — PERIODE: {periode}"])
    ws1.append([f"Tanggal Pembuatan: {tanggal_cetak_str}  |  Pembina: {Config.POSYANDU_PUSKESMAS}"])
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

    ws1.append(["Indikator Faktor Risiko Maternal", "Jumlah Ibu", "Keterangan Medis"])
    for cell in ws1[ws1.max_row]:
        cell.font = FONT_BOLD
        cell.fill = FILL_SUB
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center")

    ibu_stats = [
        ["Total Ibu Hamil Diperiksa ANC", int(rekap.get("total_ibu_diperiksa", len(ibu_df)) or 0), "Kunjungan terdaftar"],
        ["Kurang Energi Kronis (KEK)", int(rekap.get("ibu_kek", 0) or 0), "LILA < 23.5 cm"],
        ["Anemia Gestasional", int(rekap.get("ibu_anemia", 0) or 0), "Hb < 11.0 g/dL"],
        ["Hipertensi / Preeklamsia", int(rekap.get("ibu_hipertensi", 0) or 0), "TD >= 140/90 mmHg"],
        ["Ibu Hamil Risiko Tinggi", int(rekap.get("ibu_risiko_tinggi", 0) or 0), "Perlu rujukan faskes"],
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

    ws1.column_dimensions["A"].width = 42
    ws1.column_dimensions["B"].width = 18
    ws1.column_dimensions["C"].width = 28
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
        "Imunisasi", "Nama Orang Tua", "Dusun", "Jadwal Berikutnya",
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
        date_cols=(1, 16),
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
        "Status KEK", "Status Anemia", "Tingkat Risiko", "Dusun", "Jadwal Berikutnya",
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
        date_cols=(1, 17),
        numeric_formats={4: "0", 5: "0", 6: "0.00", 7: "0.0", 9: "0.0", 10: "0.0", 11: "0"},
        center_cols=(2, 8, 12, 13, 14),
        status_col=15,
    )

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
        width, height = A4

        # Header halus pada halaman lanjutan (atau logo pada halaman 1)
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

        # Footer garis tipis & nomor halaman
        self.setStrokeColor(colors.HexColor("#DECFC0"))
        self.setLineWidth(0.6)
        self.line(36, 36, width - 36, 36)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#6E5B50"))
        self.drawString(
            36,
            23,
            f"JEJAK TUMBUH · {Config.POSYANDU_PUSKESMAS} · Dicetak {_format_id_date(date.today())}",
        )
        self.drawRightString(width - 36, 23, f"Halaman {page_num} dari {page_count}")
        self.restoreState()


def generate_pdf_report(
    periode: str,
    balita_df: pd.DataFrame,
    ibu_df: pd.DataFrame,
    rekap: Dict[str, Any],
    dibuat_oleh: str = "Kader Posyandu",
) -> io.BytesIO:
    """
    Menghasilkan berkas PDF formal laporan rekapitulasi posyandu
    lengkap dengan Kop resmi, logo, ringkasan statistik, detail pemeriksaan balita & ibu hamil,
    header/footer, nomor halaman, dan area tanda tangan.
    """
    buf = io.BytesIO()
    balita_df = _dedup_exam_df(balita_df)
    ibu_df = _dedup_exam_df(ibu_df)
    rekap = rekap or {}

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=60,
        bottomMargin=48,
    )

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
        leading=13, textColor=colors.HexColor("#46372E"), spaceBefore=4, spaceAfter=4,
    )
    style_cell = ParagraphStyle(
        "CellNormal", parent=styles["Normal"], fontName="Helvetica", fontSize=7.8,
        leading=10, textColor=colors.HexColor("#333333"),
    )
    style_cell_bold = ParagraphStyle(
        "CellBold", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.8,
        leading=10, textColor=colors.HexColor("#46372E"),
    )

    story = []

    # ── KOP SURAT RESMI (Padding simetris memberi ruang logo di kiri tanpa menggeser teks) ──
    kop_table = Table(
        [[
            Paragraph(
                f"{escape(Config.POSYANDU_INSTITUTION)}<br/>"
                f"<font size='11' color='#8C715E'>{escape(Config.POSYANDU_NAME)}</font><br/>"
                f"<font size='8' color='#6E5B50'>{escape(Config.POSYANDU_PUSKESMAS)} · {escape(Config.POSYANDU_ALAMAT)}</font>",
                style_kop1,
            )
        ]],
        colWidths=[523],
    )
    kop_table.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 44),
        ("RIGHTPADDING", (0, 0), (-1, -1), 44),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(kop_table)
    story.append(HRFlowable(width="100%", thickness=1.8, color=colors.HexColor("#46372E"), spaceAfter=3))
    story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#A68A76"), spaceAfter=10))

    # ── JUDUL & IDENTITAS PERIODE ──
    story.append(Paragraph("<b>LAPORAN REKAPITULASI PELAYANAN POSYANDU DIGITAL</b>", style_kop2))
    story.append(
        Paragraph(
            f"Periode Laporan: <b>{escape(str(periode))}</b> &bull; "
            f"Tanggal Pembuatan: <b>{escape(_format_id_date(date.today()))}</b>",
            style_sub,
        )
    )
    story.append(Spacer(1, 12))

    # ── 1. RINGKASAN STATISTIK ──
    story.append(Paragraph("1. RINGKASAN STATISTIK PELAYANAN POSYANDU", style_sec))
    data_rekap = [
        [
            Paragraph("<b>Indikator Balita (WHO)</b>", style_cell_bold),
            Paragraph("<b>Jumlah</b>", style_cell_bold),
            Paragraph("<b>Indikator Ibu Hamil (ANC)</b>", style_cell_bold),
            Paragraph("<b>Jumlah</b>", style_cell_bold),
        ],
        [
            Paragraph("Total Balita Diperiksa", style_cell),
            Paragraph(f"{rekap.get('total_balita_diperiksa', len(balita_df))} anak", style_cell),
            Paragraph("Total Ibu Hamil Diperiksa", style_cell),
            Paragraph(f"{rekap.get('total_ibu_diperiksa', len(ibu_df))} ibu", style_cell),
        ],
        [
            Paragraph("Gizi Baik / Normal", style_cell),
            Paragraph(f"{rekap.get('balita_normal', 0)} ({rekap.get('balita_normal_pct', 0)}%)", style_cell),
            Paragraph("Kurang Energi Kronis (KEK)", style_cell),
            Paragraph(f"{rekap.get('ibu_kek', 0)} kasus", style_cell),
        ],
        [
            Paragraph("Stunting (Pendek / Sgt Pendek)", style_cell),
            Paragraph(f"<b>{rekap.get('balita_stunting', 0)} ({rekap.get('balita_stunting_pct', 0)}%)</b>", style_cell),
            Paragraph("Anemia Gestasional", style_cell),
            Paragraph(f"{rekap.get('ibu_anemia', 0)} kasus", style_cell),
        ],
        [
            Paragraph("Gizi Kurang (Underweight)", style_cell),
            Paragraph(f"{rekap.get('balita_kurang', 0)} ({rekap.get('balita_kurang_pct', 0)}%)", style_cell),
            Paragraph("Hipertensi / Preeklamsia", style_cell),
            Paragraph(f"{rekap.get('ibu_hipertensi', 0)} kasus", style_cell),
        ],
        [
            Paragraph("Risiko Gizi Lebih", style_cell),
            Paragraph(f"{rekap.get('balita_lebih', 0)} ({rekap.get('balita_lebih_pct', 0)}%)", style_cell),
            Paragraph("<b>Ibu Hamil Risiko Tinggi</b>", style_cell_bold),
            Paragraph(f"<b>{rekap.get('ibu_risiko_tinggi', 0)} kasus</b>", style_cell_bold),
        ],
    ]

    t_rekap = Table(data_rekap, colWidths=[155, 105, 165, 98], repeatRows=1)
    t_rekap.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8DCCB")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF7F2")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DECFC0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_rekap)
    story.append(Spacer(1, 14))

    # ── 2. DETAIL PEMERIKSAAN BALITA ──
    story.append(Paragraph("2. DETAIL PEMERIKSAAN BALITA", style_sec))
    if balita_df.empty:
        story.append(Paragraph("<i>Belum ada data pemeriksaan balita pada periode ini.</i>", style_cell))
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
            Paragraph("<b>Orang Tua / Dusun</b>", style_cell_bold),
        ]]
        for _, row in sorted_b.iterrows():
            tgl_str = _clean_text(row.get("tanggal_pemeriksaan"))[:10]
            nama_bal = _clean_text(row.get("nama"))
            pid = _clean_text(row.get("id_peserta"))
            ortu = _clean_text(row.get("nama_orang_tua"), "")
            dusun = _clean_text(row.get("alamat_dusun"), "")
            ortu_dusun = f"{ortu}" + (f" ({dusun})" if dusun else "") if ortu else (dusun or "-")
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
                Paragraph(escape(ortu_dusun), style_cell),
            ])
        t_balita = Table(
            balita_rows,
            colWidths=[54, 108, 42, 42, 42, 42, 42, 72, 79],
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

    story.append(Spacer(1, 14))

    # ── 3. DETAIL PEMERIKSAAN IBU HAMIL ──
    story.append(Paragraph("3. DETAIL PEMERIKSAAN IBU HAMIL (ANC)", style_sec))
    if ibu_df.empty:
        story.append(Paragraph("<i>Belum ada data pemeriksaan ibu hamil pada periode ini.</i>", style_cell))
    else:
        sorted_i = ibu_df.sort_values("tanggal_pemeriksaan", ascending=False) if "tanggal_pemeriksaan" in ibu_df.columns else ibu_df
        maternal_rows = [[
            Paragraph("<b>Tanggal / Peserta</b>", style_cell_bold),
            Paragraph("<b>Usia Hamil</b>", style_cell_bold),
            Paragraph("<b>BB (kg)</b>", style_cell_bold),
            Paragraph("<b>LILA (cm)</b>", style_cell_bold),
            Paragraph("<b>TD (mmHg)</b>", style_cell_bold),
            Paragraph("<b>Hb (g/dL)</b>", style_cell_bold),
            Paragraph("<b>KEK / Anemia</b>", style_cell_bold),
            Paragraph("<b>Tingkat Risiko</b>", style_cell_bold),
        ]]
        for _, row in sorted_i.iterrows():
            tgl_str = _clean_text(row.get("tanggal_pemeriksaan"))[:10]
            pid = _clean_text(row.get("id_peserta"))
            nama_ibu = _clean_text(row.get("nama"))
            kek = _clean_text(row.get("status_kek"))
            anemia = _clean_text(row.get("status_anemia"))
            risiko_text = _clean_text(row.get("risiko"))
            risiko_color = _status_pdf_color(risiko_text)
            maternal_rows.append([
                Paragraph(escape(f"{tgl_str}\n{pid} - {nama_ibu}"), style_cell),
                Paragraph(escape(_format_num_str(row.get("usia_kehamilan_minggu"), 0, " mgg")), style_cell),
                Paragraph(escape(_format_num_str(row.get("berat_kg"), 2)), style_cell),
                Paragraph(escape(_format_num_str(row.get("lila_cm"), 1)), style_cell),
                Paragraph(escape(_format_bp(row.get("sistol"), row.get("diastol"))), style_cell),
                Paragraph(escape(_format_num_str(row.get("hb_gdl"), 1)), style_cell),
                Paragraph(escape(f"{kek} / {anemia}"), style_cell),
                Paragraph(f"<font color='{risiko_color}'><b>{escape(risiko_text)}</b></font>", style_cell),
            ])
        maternal_table = Table(
            maternal_rows,
            colWidths=[125, 55, 45, 48, 55, 48, 72, 75],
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

    story.append(Spacer(1, 20))

    # ── 4. LEMBAR PENGESAHAN TANDA TANGAN ──
    ttd_data = [
        [
            Paragraph("Mengetahui,<br/><b>Bidan Desa / Koordinator Puskesmas</b>", style_kop2),
            Paragraph("Dilaporkan oleh,<br/><b>Kader Posyandu Digital</b>", style_kop2),
        ],
        [Spacer(1, 38), Spacer(1, 38)],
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
