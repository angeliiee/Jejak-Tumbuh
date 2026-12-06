"""
Layanan rekapitulasi laporan, filter periode, dan validasi sumber data laporan.
"""
from typing import Any, Dict, Optional, Tuple
import pandas as pd

from config import BULAN_INDONESIA
import database


def calculate_rekap_stats(b_df: pd.DataFrame, i_df: pd.DataFrame) -> Dict[str, Any]:
    """Menghitung ringkasan statistik rekapitulasi Posyandu dari DataFrame balita & ibu hamil."""
    tot_bal = len(b_df)
    tot_ibu = len(i_df)

    def exact_count(frame: pd.DataFrame, column: str, expected: str) -> int:
        if frame.empty or column not in frame.columns:
            return 0
        return int(frame[column].astype(str).str.strip().str.casefold().eq(expected.casefold()).sum())

    def contains_count(frame: pd.DataFrame, column: str, pattern: str) -> int:
        if frame.empty or column not in frame.columns:
            return 0
        return int(frame[column].astype(str).str.contains(pattern, case=False, na=False).sum())

    bal_normal = exact_count(b_df, "status_gizi", "normal")
    bal_kurang = contains_count(b_df, "status_gizi", "kurang")
    bal_stunt = contains_count(b_df, "status_gizi", "stunting|sangat|pendek")
    bal_lebih = contains_count(b_df, "status_gizi", "lebih")

    ibu_kek = exact_count(i_df, "status_kek", "KEK")
    ibu_anemia = exact_count(i_df, "status_anemia", "Anemia")
    ibu_hip = exact_count(i_df, "status_hipertensi", "Hipertensi")
    ibu_risiko = exact_count(i_df, "risiko", "Risiko tinggi")
    ibu_pantau = exact_count(i_df, "risiko", "Perlu pemantauan")
    ibu_rendah = exact_count(i_df, "risiko", "Risiko rendah")

    def pct(val: int, tot: int) -> float:
        return round((val / tot * 100), 1) if tot > 0 else 0.0

    return {
        "total_balita_diperiksa": tot_bal,
        "balita_normal": bal_normal,
        "balita_normal_pct": pct(bal_normal, tot_bal),
        "balita_kurang": bal_kurang,
        "balita_kurang_pct": pct(bal_kurang, tot_bal),
        "balita_stunting": bal_stunt,
        "balita_stunting_pct": pct(bal_stunt, tot_bal),
        "balita_lebih": bal_lebih,
        "balita_lebih_pct": pct(bal_lebih, tot_bal),
        "total_ibu_diperiksa": tot_ibu,
        "ibu_kek": ibu_kek,
        "ibu_anemia": ibu_anemia,
        "ibu_hipertensi": ibu_hip,
        "ibu_risiko_tinggi": ibu_risiko,
        "ibu_perlu_pemantauan": ibu_pantau,
        "ibu_risiko_rendah": ibu_rendah,
    }


def _ensure_period_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Memastikan kolom bulan dan tahun tersedia jika hanya ada tanggal_pemeriksaan."""
    if df is None or df.empty:
        return df
    if ("bulan" not in df.columns or "tahun" not in df.columns) and "tanggal_pemeriksaan" in df.columns:
        df = df.copy()
        parsed = pd.to_datetime(df["tanggal_pemeriksaan"], errors="coerce")
        if "bulan" not in df.columns:
            df["bulan"] = parsed.dt.month
        if "tahun" not in df.columns:
            df["tahun"] = parsed.dt.year
    return df


def filter_frames_by_period(
    b_df: pd.DataFrame,
    i_df: pd.DataFrame,
    sel_bulan: str = "",
    sel_tahun: str = "",
    underscore: bool = False,
) -> Tuple[pd.DataFrame, pd.DataFrame, str, Optional[int], Optional[int]]:
    """Memfilter DataFrame balita & ibu hamil berdasarkan bulan/tahun serta membentuk label periode."""
    b_df = _ensure_period_columns(b_df)
    i_df = _ensure_period_columns(i_df)
    b_num: Optional[int] = None
    yr_num: Optional[int] = None
    bulan_dict = dict(BULAN_INDONESIA)

    parts = []
    if sel_bulan and str(sel_bulan).strip().isdigit():
        candidate = int(str(sel_bulan).strip())
        if 1 <= candidate <= 12:
            b_num = candidate
            if not b_df.empty and "bulan" in b_df.columns:
                b_df = b_df[b_df["bulan"] == b_num]
            if not i_df.empty and "bulan" in i_df.columns:
                i_df = i_df[i_df["bulan"] == b_num]
            parts.append(bulan_dict.get(b_num, f"Bulan {b_num}"))

    if sel_tahun and str(sel_tahun).strip().isdigit():
        candidate_yr = int(str(sel_tahun).strip())
        if 2000 <= candidate_yr <= 2100:
            yr_num = candidate_yr
            if not b_df.empty and "tahun" in b_df.columns:
                b_df = b_df[b_df["tahun"] == yr_num]
            if not i_df.empty and "tahun" in i_df.columns:
                i_df = i_df[i_df["tahun"] == yr_num]
            if not parts:
                parts.append(f"Tahun {yr_num}")
            else:
                parts.append(str(yr_num))

    if not parts:
        label = "Semua_Periode" if underscore else "Semua Periode"
    else:
        joined = " ".join(parts)
        label = joined.replace(" ", "_") if underscore else joined

    return b_df, i_df, label, b_num, yr_num


def report_requires_supabase() -> bool:
    """Menggunakan CSV lokal hanya jika konfigurasi Supabase memang kosong (offline_local)."""
    status = database.get_db_status()
    if status.get("status") == "offline_local":
        return False
    if not status.get("is_supabase"):
        detail = status.get("error") or status.get("mode_label") or "koneksi Supabase gagal"
        raise RuntimeError(detail)
    return True


def format_report_error(exc: Exception) -> str:
    """Merapikan pesan error Supabase agar mudah dipahami petugas Posyandu."""
    err_text = str(exc)
    err_lower = err_text.lower()
    if "pgrst205" in err_lower or "could not find the table" in err_lower or "schema cache" in err_lower:
        return "Tabel database belum tersedia di Supabase (PGRST205). Jalankan database/schema.sql di Supabase SQL Editor."
    return err_text
