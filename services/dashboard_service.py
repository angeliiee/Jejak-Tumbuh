"""
Layanan penyiapan metrik, data grafik interaktif, dan riwayat dashboard
untuk peran Kader, Orang Tua Balita, dan Ibu Hamil.
"""
from datetime import date
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from services import gizi


def df_to_clean_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Mengonversi DataFrame menjadi list of dicts tanpa nilai NaN/None atau Pandas4Warning."""
    if df is None or df.empty:
        return []
    obj_df = df.astype(object)
    obj_df = obj_df.where(pd.notna(obj_df), "")
    return obj_df.to_dict(orient="records")


def chart_number(value: Any) -> Optional[float]:
    """Konversi nilai pemeriksaan ke angka JSON yang aman; nilai kosong tetap None."""
    try:
        number = float(value)
        return number if np.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def chart_text(value: Any) -> str:
    """Konversi nilai teks secara aman tanpa menghasilkan string 'nan'."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass
    return str(value)


def build_kader_dashboard_data(
    b_df: pd.DataFrame,
    i_df: pd.DataFrame,
    all_peserta: pd.DataFrame,
) -> Dict[str, Any]:
    """Menyusun metrik ringkasan, data grafik, dan 10 riwayat pemeriksaan balita terbaru."""
    total_balita = (
        int((all_peserta["jenis_peserta"] == "Balita").sum())
        if not all_peserta.empty and "jenis_peserta" in all_peserta.columns
        else 0
    )
    total_ibu = (
        int((all_peserta["jenis_peserta"] == "Ibu Hamil").sum())
        if not all_peserta.empty and "jenis_peserta" in all_peserta.columns
        else 0
    )

    pem_balita_count = len(b_df)
    pem_ibu_count = len(i_df)
    stunting_count = (
        int(b_df["status_gizi"].astype(str).str.contains("Stunting|Sangat|Pendek", case=False, na=False).sum())
        if not b_df.empty and "status_gizi" in b_df.columns
        else 0
    )
    ibu_risiko_count = (
        int(i_df["risiko"].astype(str).str.strip().str.casefold().eq("risiko tinggi").sum())
        if not i_df.empty and "risiko" in i_df.columns
        else 0
    )

    metrics = {
        "total_balita": total_balita,
        "total_ibu": total_ibu,
        "pemeriksaan_balita_count": pem_balita_count,
        "pemeriksaan_ibu_count": pem_ibu_count,
        "balita_stunting_count": stunting_count,
        "ibu_risiko_tinggi_count": ibu_risiko_count,
    }

    # Chart 1: Distribusi Status Gizi Balita (WHO) — case-insensitive
    chart_gizi_labels = ["Normal", "Gizi Kurang", "Stunting", "Risiko Gizi Lebih"]
    chart_gizi_values = [0, 0, 0, 0]
    if not b_df.empty and "status_gizi" in b_df.columns:
        sg_norm = b_df["status_gizi"].astype(str).str.strip().str.casefold()
        chart_gizi_values[0] = int(sg_norm.eq("normal").sum())
        chart_gizi_values[1] = int(sg_norm.str.contains("kurang", na=False).sum())
        chart_gizi_values[2] = int(sg_norm.str.contains("stunting|sangat|pendek", na=False).sum())
        chart_gizi_values[3] = int(sg_norm.str.contains("lebih", na=False).sum())

    # Chart 2: Skrining Risiko Ibu Hamil
    chart_risiko_labels = ["Risiko Rendah", "Perlu Pemantauan", "Risiko Tinggi"]
    chart_risiko_values = [0, 0, 0]
    if not i_df.empty and "risiko" in i_df.columns:
        r_norm = i_df["risiko"].astype(str).str.strip().str.casefold()
        chart_risiko_values[0] = int(r_norm.eq("risiko rendah").sum())
        chart_risiko_values[1] = int(r_norm.eq("perlu pemantauan").sum())
        chart_risiko_values[2] = int(r_norm.eq("risiko tinggi").sum())

    # Chart 3: Tren Bulanan Kunjungan Pemeriksaan (Area Chart dari data aktual)
    trend_labels: List[str] = []
    trend_balita: List[int] = []
    trend_ibu: List[int] = []
    bal_by_period = (
        b_df.dropna(subset=["periode"]).groupby("periode").size().to_dict()
        if not b_df.empty and "periode" in b_df.columns
        else {}
    )
    ibu_by_period = (
        i_df.dropna(subset=["periode"]).groupby("periode").size().to_dict()
        if not i_df.empty and "periode" in i_df.columns
        else {}
    )
    all_periods = sorted(set(bal_by_period.keys()) | set(ibu_by_period.keys()))
    all_periods = [p for p in all_periods if p and p != "NaT"][-12:]
    for period in all_periods:
        trend_labels.append(str(period))
        trend_balita.append(int(bal_by_period.get(period, 0)))
        trend_ibu.append(int(ibu_by_period.get(period, 0)))

    # Chart 4: Sebaran Peserta per Dusun (Bar Chart dari data aktual)
    dusun_labels: List[str] = []
    dusun_balita: List[int] = []
    dusun_ibu: List[int] = []
    if not all_peserta.empty and "alamat_dusun" in all_peserta.columns:
        clean_dusun = all_peserta.copy()
        clean_dusun["alamat_dusun"] = clean_dusun["alamat_dusun"].fillna("Lainnya").astype(str).str.strip()
        clean_dusun.loc[clean_dusun["alamat_dusun"] == "", "alamat_dusun"] = "Lainnya"
        dusun_names = sorted(clean_dusun["alamat_dusun"].unique().tolist())
        for dusun in dusun_names:
            subset = clean_dusun[clean_dusun["alamat_dusun"] == dusun]
            dusun_labels.append(dusun)
            dusun_balita.append(int((subset["jenis_peserta"] == "Balita").sum()))
            dusun_ibu.append(int((subset["jenis_peserta"] == "Ibu Hamil").sum()))

    # 10 Riwayat balita terbaru
    recent_balita: List[Dict[str, Any]] = []
    if not b_df.empty:
        sort_b = b_df.sort_values("tanggal_pemeriksaan", ascending=False).head(10)
        for _, row in sort_b.iterrows():
            tgl_raw = chart_text(row.get("tanggal_pemeriksaan", ""))[:10]
            recent_balita.append({
                "id_peserta": chart_text(row.get("id_peserta", "")),
                "nama": chart_text(row.get("nama", "")),
                "tanggal_str": tgl_raw,
                "usia_bulan": chart_number(row.get("usia_bulan")) or "-",
                "berat_kg": chart_number(row.get("berat_kg")) or "-",
                "tinggi_cm": chart_number(row.get("tinggi_cm")) or "-",
                "z_bb_u": chart_number(row.get("z_bb_u")),
                "z_tb_u": chart_number(row.get("z_tb_u")),
                "status_gizi": chart_text(row.get("status_gizi", "Normal")) or "Normal",
                "alamat_dusun": chart_text(row.get("alamat_dusun", "")),
            })

    return {
        "metrics": metrics,
        "chart_gizi_labels": chart_gizi_labels,
        "chart_gizi_values": chart_gizi_values,
        "chart_risiko_labels": chart_risiko_labels,
        "chart_risiko_values": chart_risiko_values,
        "chart_trend": {
            "labels": trend_labels,
            "balita": trend_balita,
            "ibu": trend_ibu,
        },
        "chart_dusun": {
            "labels": dusun_labels,
            "balita": dusun_balita,
            "ibu": dusun_ibu,
        },
        "recent_balita": recent_balita,
    }


def build_kms_chart_payload(hist_df: pd.DataFrame, sex: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]:
    """Menyusun data grafik KMS & Z-score balita untuk dashboard orang tua."""
    latest_exam: Dict[str, Any] = {}
    exam_history: List[Dict[str, Any]] = []

    if not hist_df.empty:
        sorted_desc = hist_df.sort_values("tanggal_pemeriksaan", ascending=False).copy()
        sorted_desc["tanggal_str"] = (
            pd.to_datetime(sorted_desc["tanggal_pemeriksaan"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
            .fillna("-")
        )
        exam_history = df_to_clean_records(sorted_desc)
        latest_exam = exam_history[0]

    if not hist_df.empty and "tanggal_pemeriksaan" in hist_df.columns:
        chart_history = hist_df.copy()
        chart_history["tanggal_iso"] = pd.to_datetime(
            chart_history["tanggal_pemeriksaan"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        chart_history = chart_history.dropna(subset=["tanggal_iso"]).sort_values("tanggal_iso")
    else:
        chart_history = pd.DataFrame()

    chart_records = []
    for _, row in chart_history.iterrows():
        chart_records.append({
            "date": str(row.get("tanggal_iso", "")),
            "age": chart_number(row.get("usia_bulan")),
            "weight": chart_number(row.get("berat_kg")),
            "height": chart_number(row.get("tinggi_cm")),
            "z_weight": chart_number(row.get("z_bb_u")),
            "z_height": chart_number(row.get("z_tb_u")),
            "status": chart_text(row.get("status_gizi", "")),
        })

    references = {}
    for metric, kind in (("weight", "bb"), ("height", "tb")):
        who_df = gizi.get_who_growth_curves(sex, kind)
        references[metric] = {
            "ages": [int(value) for value in who_df["usia_bulan"].tolist()],
            "minus_2sd": [float(value) for value in who_df["minus_2sd"].tolist()],
            "median": [float(value) for value in who_df["median"].tolist()],
            "plus_2sd": [float(value) for value in who_df["plus_2sd"].tolist()],
        }

    return {"references": references, "records": chart_records}, exam_history, latest_exam


def _clean_int_display(val: Any) -> Any:
    """Mengubah angka float bulat (mis. 140.0) menjadi int untuk tampilan tabel."""
    num = chart_number(val)
    if num is None:
        return ""
    return int(round(num))


def build_ibu_chart_payload(hist_df: pd.DataFrame) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]:
    """Menyusun data grafik ANC & riwayat pemeriksaan ibu hamil."""
    latest_exam: Dict[str, Any] = {}
    exam_history: List[Dict[str, Any]] = []
    chart_ibu_data: Dict[str, Any] = {"records": []}

    if not hist_df.empty:
        sorted_desc = hist_df.sort_values("tanggal_pemeriksaan", ascending=False).copy()
        sorted_desc["tanggal_str"] = (
            pd.to_datetime(sorted_desc["tanggal_pemeriksaan"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
            .fillna("-")
        )
        exam_history = df_to_clean_records(sorted_desc)
        for rec in exam_history:
            for int_col in ("usia_kehamilan_minggu", "sistol", "diastol", "djj_bpm"):
                if rec.get(int_col) not in ("", None):
                    rec[int_col] = _clean_int_display(rec[int_col])
        latest_exam = exam_history[0]

        chart_history = sorted_desc.copy()
        chart_history["tanggal_iso"] = pd.to_datetime(
            chart_history["tanggal_pemeriksaan"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        chart_history = chart_history.dropna(subset=["tanggal_iso"]).sort_values("tanggal_iso")
        chart_ibu_data["records"] = [
            {
                "date": str(row.get("tanggal_iso", "")),
                "week": chart_number(row.get("usia_kehamilan_minggu")),
                "weight": chart_number(row.get("berat_kg")),
                "lila": chart_number(row.get("lila_cm")),
                "hb": chart_number(row.get("hb_gdl")),
                "systolic": chart_number(row.get("sistol")),
                "diastolic": chart_number(row.get("diastol")),
                "status_kek": chart_text(row.get("status_kek", "")),
                "status_anemia": chart_text(row.get("status_anemia", "")),
                "status_hipertensi": chart_text(row.get("status_hipertensi", "")),
                "risiko": chart_text(row.get("risiko", "")),
            }
            for _, row in chart_history.iterrows()
        ]

    return chart_ibu_data, exam_history, latest_exam


def collect_calendar_events(
    frame: pd.DataFrame,
    label: str,
    participant_ids: set,
    participant_names: Dict[str, str],
    today: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """Mengumpulkan agenda kunjungan berikutnya dari DataFrame pemeriksaan."""
    if frame.empty or "id_peserta" not in frame or "jadwal_berikutnya" not in frame:
        return []
    ref_today = today or date.today()
    norm_ids = {str(pid).strip().upper() for pid in participant_ids if pid}
    norm_names = {str(k).strip().upper(): v for k, v in (participant_names or {}).items() if k}
    scoped = frame[frame["id_peserta"].astype(str).str.strip().str.upper().isin(norm_ids)]
    rows = []
    seen_keys = set()
    for record in scoped.to_dict(orient="records"):
        scheduled = pd.to_datetime(record.get("jadwal_berikutnya"), errors="coerce")
        if pd.isna(scheduled):
            continue
        pid_raw = str(record.get("id_peserta", "")).strip()
        pid_key = pid_raw.upper()
        event_key = (scheduled.date(), pid_key, label)
        if event_key in seen_keys:
            continue
        seen_keys.add(event_key)
        rows.append({
            "date": scheduled.date(),
            "id_peserta": pid_raw,
            "name": chart_text(record.get("nama")) or norm_names.get(pid_key) or participant_names.get(pid_raw) or "Peserta Posyandu",
            "type": label,
            "location": chart_text(record.get("alamat_dusun")) or "Posyandu",
            "status": "Terjadwal" if scheduled.date() >= ref_today else "Terlewat",
        })
    return rows
