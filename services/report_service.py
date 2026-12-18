"""
Layanan rekapitulasi laporan, filter periode, analitik visualisasi,
interpretasi otomatis, kesimpulan, rekomendasi, dan validasi sumber data laporan.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

from config import BULAN_INDONESIA, Config
import database


def dedup_exam_df(df: pd.DataFrame) -> pd.DataFrame:
    """Menghapus duplikasi baris pemeriksaan jika terdapat kombinasi peserta & tanggal identik."""
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df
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


def _pct(val: int, tot: int) -> float:
    return round((val / tot * 100), 1) if tot > 0 else 0.0


def _format_id_datetime(dt: datetime) -> str:
    bulan_dict = dict(BULAN_INDONESIA)
    return f"{dt.day} {bulan_dict.get(dt.month, '')} {dt.year}, {dt.strftime('%H:%M')} WIB"


def _format_id_date_str(dt: datetime) -> str:
    bulan_dict = dict(BULAN_INDONESIA)
    return f"{dt.day} {bulan_dict.get(dt.month, '')} {dt.year}"


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    num = _safe_float(val)
    return int(round(num)) if num is not None else None


def _safe_text(val: Any, default: str = "-") -> str:
    if val is None:
        return default
    try:
        if pd.isna(val):
            return default
    except Exception:
        pass
    text = str(val).strip()
    if not text or text.lower() in {"nan", "none", "nat"}:
        return default
    return text


def calculate_rekap_stats(b_df: pd.DataFrame, i_df: pd.DataFrame) -> Dict[str, Any]:
    """Menghitung ringkasan statistik rekapitulasi Posyandu dari DataFrame balita & ibu hamil."""
    b_df = dedup_exam_df(b_df)
    i_df = dedup_exam_df(i_df)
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

    return {
        "total_balita_diperiksa": tot_bal,
        "balita_normal": bal_normal,
        "balita_normal_pct": _pct(bal_normal, tot_bal),
        "balita_kurang": bal_kurang,
        "balita_kurang_pct": _pct(bal_kurang, tot_bal),
        "balita_stunting": bal_stunt,
        "balita_stunting_pct": _pct(bal_stunt, tot_bal),
        "balita_lebih": bal_lebih,
        "balita_lebih_pct": _pct(bal_lebih, tot_bal),
        "total_ibu_diperiksa": tot_ibu,
        "ibu_kek": ibu_kek,
        "ibu_kek_pct": _pct(ibu_kek, tot_ibu),
        "ibu_anemia": ibu_anemia,
        "ibu_anemia_pct": _pct(ibu_anemia, tot_ibu),
        "ibu_hipertensi": ibu_hip,
        "ibu_hipertensi_pct": _pct(ibu_hip, tot_ibu),
        "ibu_risiko_tinggi": ibu_risiko,
        "ibu_risiko_tinggi_pct": _pct(ibu_risiko, tot_ibu),
        "ibu_perlu_pemantauan": ibu_pantau,
        "ibu_perlu_pemantauan_pct": _pct(ibu_pantau, tot_ibu),
        "ibu_risiko_rendah": ibu_rendah,
        "ibu_risiko_rendah_pct": _pct(ibu_rendah, tot_ibu),
        "total_pemeriksaan": tot_bal + tot_ibu,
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


def _build_balita_trend(b_df: pd.DataFrame) -> Dict[str, Any]:
    """Menghitung rata-rata berat & tinggi badan balita per periode tanggal/bulan historis."""
    if b_df.empty or "tanggal_pemeriksaan" not in b_df.columns:
        return {"available": False, "labels": [], "avg_berat": [], "avg_tinggi": [], "counts": []}

    work = b_df.copy()
    work["_dt"] = pd.to_datetime(work["tanggal_pemeriksaan"], errors="coerce")
    work = work.dropna(subset=["_dt"])
    if work.empty:
        return {"available": False, "labels": [], "avg_berat": [], "avg_tinggi": [], "counts": []}

    for col in ("berat_kg", "tinggi_cm"):
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")
        else:
            work[col] = pd.NA

    work["_ym"] = work["_dt"].dt.to_period("M").astype(str)
    grouped = (
        work.groupby("_ym", sort=True)
        .agg(
            avg_berat=("berat_kg", "mean"),
            avg_tinggi=("tinggi_cm", "mean"),
            cnt=("_dt", "count"),
        )
        .reset_index()
    )

    if len(grouped) < 2:
        # Jika hanya 1 bulan, coba kelompokkan per tanggal pemeriksaan
        work["_ymd"] = work["_dt"].dt.strftime("%Y-%m-%d")
        grouped_d = (
            work.groupby("_ymd", sort=True)
            .agg(
                avg_berat=("berat_kg", "mean"),
                avg_tinggi=("tinggi_cm", "mean"),
                cnt=("_dt", "count"),
            )
            .reset_index()
        )
        if len(grouped_d) >= 2:
            grouped = grouped_d.rename(columns={"_ymd": "_ym"})

    if len(grouped) < 2:
        return {"available": False, "labels": [], "avg_berat": [], "avg_tinggi": [], "counts": []}

    return {
        "available": True,
        "labels": grouped["_ym"].tolist(),
        "avg_berat": [round(float(v), 2) if pd.notna(v) else None for v in grouped["avg_berat"]],
        "avg_tinggi": [round(float(v), 1) if pd.notna(v) else None for v in grouped["avg_tinggi"]],
        "counts": [int(c) for c in grouped["cnt"]],
    }


def _build_ibu_trend(i_df: pd.DataFrame) -> Dict[str, Any]:
    """Menghitung rata-rata berat badan dan Hb ibu hamil per periode tanggal/bulan historis."""
    if i_df.empty or "tanggal_pemeriksaan" not in i_df.columns:
        return {"available": False, "labels": [], "avg_berat": [], "avg_hb": [], "avg_lila": [], "counts": []}

    work = i_df.copy()
    work["_dt"] = pd.to_datetime(work["tanggal_pemeriksaan"], errors="coerce")
    work = work.dropna(subset=["_dt"])
    if work.empty:
        return {"available": False, "labels": [], "avg_berat": [], "avg_hb": [], "avg_lila": [], "counts": []}

    for col in ("berat_kg", "hb_gdl", "lila_cm"):
        if col in work.columns:
            work[col] = pd.to_numeric(work[col], errors="coerce")
        else:
            work[col] = pd.NA

    work["_ym"] = work["_dt"].dt.to_period("M").astype(str)
    grouped = (
        work.groupby("_ym", sort=True)
        .agg(
            avg_berat=("berat_kg", "mean"),
            avg_hb=("hb_gdl", "mean"),
            avg_lila=("lila_cm", "mean"),
            cnt=("_dt", "count"),
        )
        .reset_index()
    )

    if len(grouped) < 2:
        work["_ymd"] = work["_dt"].dt.strftime("%Y-%m-%d")
        grouped_d = (
            work.groupby("_ymd", sort=True)
            .agg(
                avg_berat=("berat_kg", "mean"),
                avg_hb=("hb_gdl", "mean"),
                avg_lila=("lila_cm", "mean"),
                cnt=("_dt", "count"),
            )
            .reset_index()
        )
        if len(grouped_d) >= 2:
            grouped = grouped_d.rename(columns={"_ymd": "_ym"})

    if len(grouped) < 2:
        return {"available": False, "labels": [], "avg_berat": [], "avg_hb": [], "avg_lila": [], "counts": []}

    return {
        "available": True,
        "labels": grouped["_ym"].tolist(),
        "avg_berat": [round(float(v), 2) if pd.notna(v) else None for v in grouped["avg_berat"]],
        "avg_hb": [round(float(v), 2) if pd.notna(v) else None for v in grouped["avg_hb"]],
        "avg_lila": [round(float(v), 1) if pd.notna(v) else None for v in grouped["avg_lila"]],
        "counts": [int(c) for c in grouped["cnt"]],
    }


VISUAL_FIELDS = {
    "balita": {
        "tanggal_pemeriksaan": ("Tanggal pemeriksaan", "date"),
        "usia_bulan": ("Usia (bulan)", "numeric"),
        "berat_kg": ("Berat badan (kg)", "numeric"),
        "tinggi_cm": ("Tinggi badan (cm)", "numeric"),
        "lingkar_kepala_cm": ("Lingkar kepala (cm)", "numeric"),
        "z_bb_u": ("Z-score BB/U", "numeric"),
        "z_tb_u": ("Z-score TB/U", "numeric"),
        "status_gizi": ("Status gizi", "category"),
        "jenis_kelamin": ("Jenis kelamin", "category"),
        "vitamin_a": ("Vitamin A", "category"),
        "imunisasi": ("Status imunisasi", "category"),
    },
    "ibu": {
        "tanggal_pemeriksaan": ("Tanggal pemeriksaan", "date"),
        "usia_ibu_tahun": ("Usia ibu (tahun)", "numeric"),
        "usia_kehamilan_minggu": ("Usia kehamilan (minggu)", "numeric"),
        "berat_kg": ("Berat badan (kg)", "numeric"),
        "lila_cm": ("LILA (cm)", "numeric"),
        "hb_gdl": ("Hemoglobin (g/dL)", "numeric"),
        "sistol": ("Tekanan sistolik (mmHg)", "numeric"),
        "diastol": ("Tekanan diastolik (mmHg)", "numeric"),
        "status_kek": ("Status KEK", "category"),
        "status_anemia": ("Status anemia", "category"),
        "status_hipertensi": ("Status hipertensi", "category"),
        "risiko": ("Tingkat risiko", "category"),
        "tablet_fe": ("Tablet Fe", "category"),
    },
}


def build_custom_visualization(
    balita_df: pd.DataFrame,
    ibu_df: pd.DataFrame,
    dataset: str = "balita",
    x_key: str = "",
    y_key: str = "",
) -> Dict[str, Any]:
    """Membuat visualisasi pilihan dari satu populasi dan kolom yang benar-benar tersedia."""
    dataset = dataset if dataset in VISUAL_FIELDS else "balita"
    fields = VISUAL_FIELDS[dataset]
    frame = dedup_exam_df(balita_df if dataset == "balita" else ibu_df)
    x_key = x_key if x_key in fields else ""
    y_key = y_key if y_key in fields and y_key != x_key else ""
    result: Dict[str, Any] = {
        "available": False,
        "dataset": dataset,
        "dataset_label": "Balita" if dataset == "balita" else "Ibu Hamil",
        "x_key": x_key,
        "y_key": y_key,
        "x_label": fields.get(x_key, ("", ""))[0],
        "y_label": fields.get(y_key, ("", ""))[0],
        "chart_type": "",
        "labels": [],
        "x_values": [],
        "y_values": [],
        "values": [],
        "interpretation": "",
        "message": "",
    }

    def unavailable(message: str) -> Dict[str, Any]:
        result["message"] = message
        result["interpretation"] = message
        return result

    if not x_key:
        return unavailable("Pilih variabel sumbu X untuk membuat visualisasi.")
    if frame is None or frame.empty or x_key not in frame.columns:
        return unavailable("Data variabel terpilih belum tersedia pada periode ini.")

    x_type = fields[x_key][1]
    if y_key and y_key not in frame.columns:
        return unavailable("Data variabel pembanding belum tersedia pada periode ini.")
    y_type = fields[y_key][1] if y_key else ""

    work = frame[[x_key] + ([y_key] if y_key else [])].copy()
    if x_type == "date":
        work[x_key] = pd.to_datetime(work[x_key], errors="coerce")
    elif x_type == "numeric":
        work[x_key] = pd.to_numeric(work[x_key], errors="coerce")
    if y_key and y_type == "numeric":
        work[y_key] = pd.to_numeric(work[y_key], errors="coerce")
    work = work.dropna(subset=[x_key] + ([y_key] if y_key and y_type == "numeric" else []))
    if work.empty:
        return unavailable("Belum tersedia data yang cukup dan valid untuk variabel terpilih.")

    if x_type == "numeric" and y_type == "numeric":
        work = work.dropna(subset=[y_key])
        if len(work) < 2:
            return unavailable("Perbandingan numerik memerlukan sedikitnya dua pemeriksaan dengan nilai lengkap.")
        xv = [float(v) for v in work[x_key].tolist()]
        yv = [float(v) for v in work[y_key].tolist()]
        corr = work[x_key].corr(work[y_key])
        if pd.isna(corr):
            interp = "Terdapat cukup data untuk membandingkan kedua variabel, tetapi pola korelasi belum dapat dihitung karena nilainya tidak bervariasi."
        else:
            arah = "positif" if corr > 0.1 else ("negatif" if corr < -0.1 else "lemah atau tidak tampak")
            interp = (
                f"Dari {len(work)} pemeriksaan, hubungan linear antara {fields[x_key][0]} dan {fields[y_key][0]} "
                f"terlihat {arah} (korelasi {corr:.2f}). Korelasi ini tidak menunjukkan hubungan sebab-akibat."
            )
        result.update(available=True, chart_type="scatter", x_values=xv, y_values=yv, interpretation=interp)
        return result

    if x_type == "date":
        if y_key and y_type != "numeric":
            return unavailable("Grafik waktu memerlukan variabel numerik pada sumbu Y.")
        period_grouping = work[x_key].dt.to_period("M").nunique() > 1
        if period_grouping:
            date_labels = work[x_key].dt.to_period("M").astype(str)
            date_caption = "bulan"
        else:
            date_labels = work[x_key].dt.strftime("%Y-%m-%d")
            date_caption = "tanggal pemeriksaan"
        if y_key:
            grouped = work.groupby(date_labels, sort=True)[y_key].mean()
            y_name = fields[y_key][0]
            unit = y_name
        else:
            grouped = work.groupby(date_labels, sort=True).size()
            y_name = "Jumlah pemeriksaan"
            unit = "pemeriksaan"
            result["y_label"] = y_name
        if len(grouped) < 2:
            return unavailable("Grafik perkembangan memerlukan sedikitnya dua tanggal pemeriksaan yang berbeda.")
        labels = [str(label) for label in grouped.index]
        vals = [round(float(value), 2) for value in grouped.tolist()]
        delta = vals[-1] - vals[0]
        trend = "meningkat" if delta > 0 else ("menurun" if delta < 0 else "stabil")
        result.update(
            available=True,
            chart_type="line",
            labels=labels,
            x_values=labels,
            y_values=vals,
            interpretation=(
                f"Rata-rata {unit} {trend} dari {vals[0]:g} menjadi {vals[-1]:g} "
                f"antara {labels[0]} dan {labels[-1]} ({date_caption})."
            ),
        )
        return result

    if x_type == "category":
        work[x_key] = work[x_key].fillna("Belum diisi").astype(str).str.strip().replace("", "Belum diisi")
        if y_key:
            if y_type != "numeric":
                return unavailable("Pilih variabel numerik pada sumbu Y untuk membandingkan nilai menurut kategori.")
            work = work.dropna(subset=[y_key])
            grouped = work.groupby(x_key, sort=True)[y_key].mean().sort_values(ascending=False)
            if grouped.empty:
                return unavailable("Belum tersedia pasangan data kategori dan nilai numerik yang lengkap.")
            labels = [str(label) for label in grouped.index]
            vals = [round(float(value), 2) for value in grouped.tolist()]
            interp = (
                f"Rata-rata {fields[y_key][0]} tertinggi tercatat pada kategori {labels[0]} ({vals[0]:g}); "
                f"terendah pada kategori {labels[-1]} ({vals[-1]:g}). Perbandingan ini bersifat deskriptif."
            )
            y_label = f"Rata-rata {fields[y_key][0]}"
            result["y_label"] = y_label
        else:
            grouped = work[x_key].value_counts().sort_values(ascending=False)
            labels = [str(label) for label in grouped.index]
            vals = [int(value) for value in grouped.tolist()]
            total = sum(vals)
            interp = (
                f"Kategori terbanyak adalah {labels[0]} ({vals[0]} dari {total}; {vals[0] / total * 100:.1f}%), "
                f"sedangkan paling sedikit {labels[-1]} ({vals[-1]} dari {total}; {vals[-1] / total * 100:.1f}%)."
            )
        result.update(available=True, chart_type="bar", labels=labels, values=vals, interpretation=interp)
        return result

    return unavailable("Pasangan variabel tersebut tidak sesuai untuk jenis visualisasi yang tersedia.")


def _build_interpretations(
    rekap: Dict[str, Any],
    balita_trend: Dict[str, Any],
    ibu_trend: Dict[str, Any],
    periode_label: str,
) -> Dict[str, str]:
    """Menyusun interpretasi otomatis berbasis angka aktual untuk setiap grafik."""
    tot_bal = int(rekap.get("total_balita_diperiksa", 0) or 0)
    tot_ibu = int(rekap.get("total_ibu_diperiksa", 0) or 0)

    # 1. Interpretasi Proporsi & Perbandingan Status Gizi Balita
    if tot_bal == 0:
        interp_bal_proporsi = (
            f"Pada periode {periode_label}, belum terdapat catatan pemeriksaan balita yang tersimpan "
            "sehingga proporsi status gizi belum dapat ditampilkan."
        )
        interp_bal_bar = (
            f"Belum ada data pemeriksaan balita pada periode {periode_label} untuk dibandingkan antar kategori status gizi."
        )
    else:
        bal_cats = [
            ("Gizi Normal", int(rekap.get("balita_normal", 0)), float(rekap.get("balita_normal_pct", 0))),
            ("Gizi Kurang", int(rekap.get("balita_kurang", 0)), float(rekap.get("balita_kurang_pct", 0))),
            ("Indikasi Stunting", int(rekap.get("balita_stunting", 0)), float(rekap.get("balita_stunting_pct", 0))),
            ("Risiko Gizi Lebih", int(rekap.get("balita_lebih", 0)), float(rekap.get("balita_lebih_pct", 0))),
        ]
        tertinggi = max(bal_cats, key=lambda x: x[1])
        non_zero = [c for c in bal_cats if c[1] > 0]
        terendah = min(non_zero if non_zero else bal_cats, key=lambda x: x[1])

        perlu_perhatian = []
        if rekap.get("balita_kurang", 0) > 0:
            perlu_perhatian.append(f"Gizi Kurang sebanyak {rekap['balita_kurang']} balita ({rekap['balita_kurang_pct']}%)")
        if rekap.get("balita_stunting", 0) > 0:
            perlu_perhatian.append(f"indikasi Stunting sebanyak {rekap['balita_stunting']} balita ({rekap['balita_stunting_pct']}%)")
        if rekap.get("balita_lebih", 0) > 0:
            perlu_perhatian.append(f"Risiko Gizi Lebih sebanyak {rekap['balita_lebih']} balita ({rekap['balita_lebih_pct']}%)")

        catatan_perhatian = (
            " Namun, masih terdapat peserta pada kategori " + ", ".join(perlu_perhatian) + " yang memerlukan pemantauan lanjutan."
            if perlu_perhatian
            else " Seluruh balita yang diperiksa menunjukkan hasil pengukuran dalam kategori normal."
        )
        interp_bal_proporsi = (
            f"Dari total {tot_bal} pemeriksaan balita pada periode {periode_label}, proporsi terbesar berada pada kategori "
            f"{tertinggi[0]} sebanyak {tertinggi[1]} anak ({tertinggi[2]}%).{catatan_perhatian}"
        )
        interp_bal_bar = (
            f"Perbandingan jumlah balita menunjukkan kategori tertinggi adalah {tertinggi[0]} ({tertinggi[1]} anak; {tertinggi[2]}%), "
            f"sedangkan kategori terendah yang tercatat adalah {terendah[0]} ({terendah[1]} anak; {terendah[2]}%)."
        )

    # 2. Interpretasi Tren Balita
    if not balita_trend.get("available"):
        interp_bal_tren = (
            "Grafik perkembangan rata-rata berat dan tinggi badan balita memerlukan minimal dua titik waktu pemeriksaan "
            "historis yang berbeda untuk membaca kecenderungan perubahan."
        )
    else:
        labels = balita_trend["labels"]
        bb_vals = [v for v in balita_trend["avg_berat"] if v is not None]
        tb_vals = [v for v in balita_trend["avg_tinggi"] if v is not None]
        bb_desc = ""
        tb_desc = ""
        if len(bb_vals) >= 2:
            diff_bb = round(bb_vals[-1] - bb_vals[0], 2)
            arah_bb = "meningkat" if diff_bb > 0 else ("menurun" if diff_bb < 0 else "stabil")
            bb_desc = f"rata-rata berat badan {arah_bb} dari {bb_vals[0]:.2f} kg menjadi {bb_vals[-1]:.2f} kg"
        if len(tb_vals) >= 2:
            diff_tb = round(tb_vals[-1] - tb_vals[0], 1)
            arah_tb = "meningkat" if diff_tb > 0 else ("menurun" if diff_tb < 0 else "stabil")
            tb_desc = f"rata-rata tinggi badan {arah_tb} dari {tb_vals[0]:.1f} cm menjadi {tb_vals[-1]:.1f} cm"
        gabung = " dan ".join([x for x in (bb_desc, tb_desc) if x])
        interp_bal_tren = (
            f"Berdasarkan {len(labels)} titik waktu pencatatan ({labels[0]} hingga {labels[-1]}), "
            f"{gabung or 'data perkembangan antropometri tercatat pada periode tersebut'}."
        )

    # 3. Interpretasi Faktor Risiko & Kondisi Ibu Hamil
    if tot_ibu == 0:
        interp_ibu_bar = (
            f"Pada periode {periode_label}, belum terdapat catatan pemeriksaan ANC ibu hamil sehingga perbandingan "
            "faktor risiko maternal belum dapat ditampilkan."
        )
        interp_ibu_pie = (
            f"Belum ada data pemeriksaan ibu hamil pada periode {periode_label} untuk menampilkan proporsi kategori risiko."
        )
    else:
        ibu_factors = [
            ("Indikasi KEK", int(rekap.get("ibu_kek", 0)), float(rekap.get("ibu_kek_pct", 0))),
            ("Indikasi Anemia", int(rekap.get("ibu_anemia", 0)), float(rekap.get("ibu_anemia_pct", 0))),
            ("Tekanan Darah Tinggi", int(rekap.get("ibu_hipertensi", 0)), float(rekap.get("ibu_hipertensi_pct", 0))),
            ("Risiko Tinggi Gabungan", int(rekap.get("ibu_risiko_tinggi", 0)), float(rekap.get("ibu_risiko_tinggi_pct", 0))),
        ]
        max_f = max(ibu_factors, key=lambda x: x[1])
        non_zero_f = [f for f in ibu_factors if f[1] > 0]
        if not non_zero_f:
            interp_ibu_bar = (
                f"Dari {tot_ibu} pemeriksaan ANC pada periode {periode_label}, tidak ditemukan catatan faktor risiko "
                "KEK, anemia, maupun tekanan darah tinggi."
            )
        else:
            min_f = min(non_zero_f, key=lambda x: x[1])
            interp_ibu_bar = (
                f"Dari {tot_ibu} pemeriksaan ANC pada periode {periode_label}, faktor risiko yang paling banyak tercatat "
                f"adalah {max_f[0]} sebanyak {max_f[1]} kasus ({max_f[2]}%), sedangkan temuan terendah yang tercatat adalah "
                f"{min_f[0]} sebanyak {min_f[1]} kasus ({min_f[2]}%)."
            )

        kondisi_cats = [
            ("Risiko Rendah", int(rekap.get("ibu_risiko_rendah", 0)), float(rekap.get("ibu_risiko_rendah_pct", 0))),
            ("Perlu Pemantauan", int(rekap.get("ibu_perlu_pemantauan", 0)), float(rekap.get("ibu_perlu_pemantauan_pct", 0))),
            ("Risiko Tinggi", int(rekap.get("ibu_risiko_tinggi", 0)), float(rekap.get("ibu_risiko_tinggi_pct", 0))),
        ]
        max_k = max(kondisi_cats, key=lambda x: x[1])
        interp_ibu_pie = (
            f"Proporsi kondisi kesehatan maternal didominasi oleh kategori {max_k[0]} sebanyak {max_k[1]} ibu hamil ({max_k[2]}%). "
            f"Kategori Perlu Pemantauan tercatat sebanyak {rekap.get('ibu_perlu_pemantauan', 0)} ({rekap.get('ibu_perlu_pemantauan_pct', 0)}%) "
            f"dan Risiko Tinggi sebanyak {rekap.get('ibu_risiko_tinggi', 0)} ({rekap.get('ibu_risiko_tinggi_pct', 0)}%)."
        )

    # 4. Interpretasi Tren Ibu Hamil
    if not ibu_trend.get("available"):
        interp_ibu_tren = (
            "Grafik perkembangan hasil pemeriksaan ANC ibu hamil memerlukan minimal dua titik waktu pemeriksaan "
            "historis yang berbeda untuk menampilkan kecenderungan data."
        )
    else:
        labels_i = ibu_trend["labels"]
        hb_vals = [v for v in ibu_trend["avg_hb"] if v is not None]
        bb_vals = [v for v in ibu_trend["avg_berat"] if v is not None]
        parts_i = []
        if len(bb_vals) >= 2:
            diff_b = round(bb_vals[-1] - bb_vals[0], 2)
            arah_b = "meningkat" if diff_b > 0 else ("menurun" if diff_b < 0 else "stabil")
            parts_i.append(f"rata-rata berat badan ibu {arah_b} dari {bb_vals[0]:.2f} kg menjadi {bb_vals[-1]:.2f} kg")
        if len(hb_vals) >= 2:
            diff_h = round(hb_vals[-1] - hb_vals[0], 2)
            arah_h = "meningkat" if diff_h > 0 else ("menurun" if diff_h < 0 else "stabil")
            parts_i.append(f"rata-rata kadar Hb {arah_h} dari {hb_vals[0]:.2f} g/dL menjadi {hb_vals[-1]:.2f} g/dL")
        interp_ibu_tren = (
            f"Selama {len(labels_i)} titik waktu pemeriksaan ({labels_i[0]} hingga {labels_i[-1]}), "
            + (" dan ".join(parts_i) if parts_i else "data pengukuran ANC tercatat secara berkelanjutan")
            + "."
        )

    return {
        "balita_proporsi": interp_bal_proporsi,
        "balita_perbandingan": interp_bal_bar,
        "balita_tren": interp_bal_tren,
        "ibu_risiko_bar": interp_ibu_bar,
        "ibu_kondisi_pie": interp_ibu_pie,
        "ibu_tren": interp_ibu_tren,
    }


def _build_conclusions_and_recommendations(
    rekap: Dict[str, Any],
    periode_label: str,
) -> Tuple[List[str], List[str]]:
    """Menyusun kesimpulan dan rekomendasi tindak lanjut yang relevan dan non-diagnostik."""
    tot_bal = int(rekap.get("total_balita_diperiksa", 0) or 0)
    tot_ibu = int(rekap.get("total_ibu_diperiksa", 0) or 0)

    kesimpulan: List[str] = []
    rekomendasi: List[str] = []

    if tot_bal == 0 and tot_ibu == 0:
        kesimpulan.append(
            f"Pada periode {periode_label}, belum terdapat catatan pemeriksaan balita maupun ibu hamil di sistem."
        )
        rekomendasi.append(
            "Melakukan pencatatan hasil penimbangan balita dan pemeriksaan ANC ibu hamil secara berkala setiap jadwal Posyandu."
        )
        return kesimpulan, rekomendasi

    if tot_bal > 0:
        kesimpulan.append(
            f"Pada layanan balita periode {periode_label}, tercatat {tot_bal} pemeriksaan dengan {rekap['balita_normal']} anak "
            f"({rekap['balita_normal_pct']}%) berada pada kategori gizi normal, {rekap['balita_kurang']} anak ({rekap['balita_kurang_pct']}%) "
            f"terindikasi gizi kurang, {rekap['balita_stunting']} anak ({rekap['balita_stunting_pct']}%) terindikasi stunting, dan "
            f"{rekap['balita_lebih']} anak ({rekap['balita_lebih_pct']}%) memiliki risiko gizi lebih."
        )
    else:
        kesimpulan.append(f"Pada periode {periode_label}, belum terdapat data pemeriksaan balita yang tercatat.")

    if tot_ibu > 0:
        kesimpulan.append(
            f"Pada layanan ibu hamil (ANC) periode {periode_label}, tercatat {tot_ibu} pemeriksaan dengan temuan faktor risiko berupa "
            f"indikasi KEK sebanyak {rekap['ibu_kek']} kasus ({rekap['ibu_kek_pct']}%), indikasi anemia sebanyak {rekap['ibu_anemia']} kasus "
            f"({rekap['ibu_anemia_pct']}%), tekanan darah tinggi sebanyak {rekap['ibu_hipertensi']} kasus ({rekap['ibu_hipertensi_pct']}%), "
            f"serta kategori risiko tinggi sebanyak {rekap['ibu_risiko_tinggi']} kasus ({rekap['ibu_risiko_tinggi_pct']}%)."
        )
    else:
        kesimpulan.append(f"Pada periode {periode_label}, belum terdapat data pemeriksaan ANC ibu hamil yang tercatat.")

    # Rekomendasi berbasis data aktual
    if rekap.get("balita_stunting", 0) > 0 or rekap.get("balita_kurang", 0) > 0:
        rekomendasi.append(
            "Melakukan pemantauan pertumbuhan bulanan secara ketat terhadap balita dengan indikasi stunting dan gizi kurang, "
            "serta berkoordinasi dengan petugas gizi Puskesmas untuk pendampingan lanjutan."
        )
        rekomendasi.append(
            "Memberikan edukasi gizi seimbang, praktik pemberian MP-ASI kaya protein hewani, serta pemantauan asupan kepada orang tua balita."
        )
    if rekap.get("balita_lebih", 0) > 0:
        rekomendasi.append(
            "Memberikan konseling pola makan seimbang dan aktivitas fisik sesuai usia bagi orang tua balita dengan indikasi risiko gizi lebih."
        )
    if tot_bal > 0 and rekap.get("balita_stunting", 0) == 0 and rekap.get("balita_kurang", 0) == 0 and rekap.get("balita_lebih", 0) == 0:
        rekomendasi.append(
            "Mempertahankan capaian status gizi normal balita melalui penimbangan rutin bulanan, pemberian Vitamin A, dan kelengkapan imunisasi."
        )

    if rekap.get("ibu_kek", 0) > 0 or rekap.get("ibu_anemia", 0) > 0:
        rekomendasi.append(
            "Melakukan pemantauan konsumsi Tablet Tambah Darah (Fe) serta edukasi pemenuhan energi dan protein bagi ibu hamil dengan indikasi KEK atau anemia."
        )
    if rekap.get("ibu_hipertensi", 0) > 0 or rekap.get("ibu_risiko_tinggi", 0) > 0:
        rekomendasi.append(
            "Menjadwalkan pemantauan ANC lebih intensif dan melakukan rujukan atau konsultasi dengan Bidan Desa maupun Puskesmas Pembina sesuai prosedur."
        )
    if tot_ibu > 0 and rekap.get("ibu_kek", 0) == 0 and rekap.get("ibu_anemia", 0) == 0 and rekap.get("ibu_hipertensi", 0) == 0 and rekap.get("ibu_risiko_tinggi", 0) == 0:
        rekomendasi.append(
            "Melanjutkan pemantauan kehamilan rutin (ANC) setiap bulan dan kepatuhan konsumsi Tablet Tambah Darah (Fe) bagi seluruh ibu hamil."
        )

    return kesimpulan, rekomendasi


def build_report_payload(
    b_df: pd.DataFrame,
    i_df: pd.DataFrame,
    periode_label: str,
    dibuat_oleh: str = "Kader Posyandu",
) -> Dict[str, Any]:
    """Menyusun paket data laporan lengkap (identitas, rekap, tabel, grafik, interpretasi, kesimpulan, rekomendasi)."""
    b_clean = dedup_exam_df(b_df)
    i_clean = dedup_exam_df(i_df)
    rekap = calculate_rekap_stats(b_clean, i_clean)
    now = datetime.now()

    identitas = {
        "nama_posyandu": Config.POSYANDU_NAME,
        "institusi": Config.POSYANDU_INSTITUTION,
        "puskesmas": Config.POSYANDU_PUSKESMAS,
        "alamat": Config.POSYANDU_ALAMAT,
        "jenis_sistem": "Sistem Informasi Posyandu Digital",
        "tujuan_sistem": (
            "Membantu pencatatan, pemantauan, dan penyajian informasi peserta Posyandu "
            "melalui data pemeriksaan yang tercatat di sistem."
        ),
        "periode": periode_label,
        "tanggal_pembuatan": _format_id_date_str(now),
        "waktu_pembuatan": _format_id_datetime(now),
        "kategori": "Rekapitulasi Pemeriksaan Balita (WHO) & Ibu Hamil (ANC Kemenkes RI)",
        "total_pemeriksaan": rekap["total_pemeriksaan"],
        "total_balita": rekap["total_balita_diperiksa"],
        "total_ibu": rekap["total_ibu_diperiksa"],
        "dibuat_oleh": dibuat_oleh or "Kader Posyandu",
    }
    identitas["pendahuluan"] = (
        f"Laporan ini menyajikan rekapitulasi data pemeriksaan Posyandu yang tercatat "
        f"dalam sistem Jejak Tumbuh untuk periode {periode_label}. Penyusunan laporan "
        f"bertujuan membantu pemantauan dan evaluasi pencatatan layanan. Ruang lingkup "
        f"mencakup {rekap['total_balita_diperiksa']} pemeriksaan balita dan "
        f"{rekap['total_ibu_diperiksa']} pemeriksaan ibu hamil, dengan ringkasan indikator, "
        f"rincian pemeriksaan, serta visualisasi berdasarkan data yang tersedia."
    )

    balita_rows: List[Dict[str, Any]] = []
    if not b_clean.empty:
        sorted_b = (
            b_clean.sort_values("tanggal_pemeriksaan", ascending=False)
            if "tanggal_pemeriksaan" in b_clean.columns
            else b_clean
        )
        for _, r in sorted_b.iterrows():
            balita_rows.append({
                "tanggal_pemeriksaan": _safe_text(r.get("tanggal_pemeriksaan"))[:10],
                "id_peserta": _safe_text(r.get("id_peserta")),
                "nama": _safe_text(r.get("nama")),
                "jenis_kelamin": _safe_text(r.get("jenis_kelamin")),
                "usia_bulan": _safe_float(r.get("usia_bulan")),
                "berat_kg": _safe_float(r.get("berat_kg")),
                "tinggi_cm": _safe_float(r.get("tinggi_cm")),
                "lingkar_kepala_cm": _safe_float(r.get("lingkar_kepala_cm")),
                "z_bb_u": _safe_float(r.get("z_bb_u")),
                "z_tb_u": _safe_float(r.get("z_tb_u")),
                "status_gizi": _safe_text(r.get("status_gizi")),
                "vitamin_a": _safe_text(r.get("vitamin_a")),
                "imunisasi": _safe_text(r.get("imunisasi")),
                "nama_orang_tua": _safe_text(r.get("nama_orang_tua")),
                "alamat_dusun": _safe_text(r.get("alamat_dusun")),
                "catatan": _safe_text(r.get("catatan")),
            })

    ibu_rows: List[Dict[str, Any]] = []
    if not i_clean.empty:
        sorted_i = (
            i_clean.sort_values("tanggal_pemeriksaan", ascending=False)
            if "tanggal_pemeriksaan" in i_clean.columns
            else i_clean
        )
        for _, r in sorted_i.iterrows():
            sistol = _safe_int(r.get("sistol"))
            diastol = _safe_int(r.get("diastol"))
            bp = f"{sistol}/{diastol}" if sistol is not None and diastol is not None else "-"
            ibu_rows.append({
                "tanggal_pemeriksaan": _safe_text(r.get("tanggal_pemeriksaan"))[:10],
                "id_peserta": _safe_text(r.get("id_peserta")),
                "nama": _safe_text(r.get("nama")),
                "usia_ibu_tahun": _safe_int(r.get("usia_ibu_tahun")),
                "usia_kehamilan_minggu": _safe_int(r.get("usia_kehamilan_minggu")),
                "berat_kg": _safe_float(r.get("berat_kg")),
                "lila_cm": _safe_float(r.get("lila_cm")),
                "tekanan_darah": bp,
                "hb_gdl": _safe_float(r.get("hb_gdl")),
                "status_kek": _safe_text(r.get("status_kek")),
                "status_anemia": _safe_text(r.get("status_anemia")),
                "status_hipertensi": _safe_text(r.get("status_hipertensi")),
                "risiko": _safe_text(r.get("risiko")),
                "tablet_fe": _safe_text(r.get("tablet_fe")),
                "alamat_dusun": _safe_text(r.get("alamat_dusun")),
                "catatan": _safe_text(r.get("catatan")),
            })

    balita_trend = _build_balita_trend(b_clean)
    ibu_trend = _build_ibu_trend(i_clean)
    interpretasi = _build_interpretations(rekap, balita_trend, ibu_trend, periode_label)
    kesimpulan, rekomendasi = _build_conclusions_and_recommendations(rekap, periode_label)

    charts = {
        "balita_status": {
            "labels": ["Gizi Normal", "Gizi Kurang", "Stunting", "Risiko Gizi Lebih"],
            "values": [
                rekap["balita_normal"],
                rekap["balita_kurang"],
                rekap["balita_stunting"],
                rekap["balita_lebih"],
            ],
        },
        "balita_trend": balita_trend,
        "ibu_risiko": {
            "labels": ["KEK", "Anemia", "Hipertensi", "Risiko Tinggi"],
            "values": [
                rekap["ibu_kek"],
                rekap["ibu_anemia"],
                rekap["ibu_hipertensi"],
                rekap["ibu_risiko_tinggi"],
            ],
        },
        "ibu_kondisi": {
            "labels": ["Risiko Rendah", "Perlu Pemantauan", "Risiko Tinggi"],
            "values": [
                rekap["ibu_risiko_rendah"],
                rekap["ibu_perlu_pemantauan"],
                rekap["ibu_risiko_tinggi"],
            ],
        },
        "ibu_trend": ibu_trend,
    }

    return {
        "identitas": identitas,
        "rekap": rekap,
        "balita_rows": balita_rows,
        "ibu_rows": ibu_rows,
        "charts": charts,
        "interpretasi": interpretasi,
        "kesimpulan": kesimpulan,
        "rekomendasi": rekomendasi,
    }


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
