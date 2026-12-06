"""
Modul Pengelolaan Data Pemeriksaan Balita dan Ibu Hamil Posyandu Digital
Menghitung parameter antropometri standar WHO, risiko maternal, dan sinkronisasi Supabase.
"""
from datetime import date, timedelta
import math
import re
from typing import Optional, Dict, Any, Tuple
import numpy as np
import pandas as pd
from services import gizi
from .connection import (
    get_db_status,
    get_supabase_client,
    is_connected,
    load_local_csv,
    save_local_csv,
)
from .peserta import get_all_peserta, get_peserta_by_id


def get_pemeriksaan_balita(require_supabase: bool = False) -> pd.DataFrame:
    """
    Mengambil data pemeriksaan balita dan menggabungkannya
    dengan data peserta (tanpa ketergantungan nomor telepon).
    """
    client = get_supabase_client()
    connected = is_connected()
    b_df = pd.DataFrame()
    if require_supabase and (not connected or not client):
        raise RuntimeError("Supabase tidak tersedia untuk mengambil data pemeriksaan balita.")
    if connected and client:
        try:
            res = client.table("pemeriksaan_balita").select("*").order("tanggal_pemeriksaan").execute()
            if res.data:
                b_df = pd.DataFrame(res.data)
        except Exception as e:
            print(f"[Supabase] Error get_pemeriksaan_balita: {e}")
            if require_supabase:
                raise

    if connected and client:
        if b_df.empty:
            return pd.DataFrame(columns=[
                "id_peserta", "tanggal_pemeriksaan", "usia_bulan", "berat_kg", "tinggi_cm",
                "lingkar_kepala_cm", "vitamin_a", "imunisasi", "z_bb_u", "z_tb_u", "status_gizi",
                "jadwal_berikutnya", "catatan", "nama", "jenis_kelamin", "alamat_dusun",
                "tanggal_lahir", "id_orang_tua", "nama_orang_tua", "email", "bulan", "tahun", "periode"
            ])
    else:
        b_df = load_local_csv("pemeriksaan_balita")

    if b_df.empty:
        return pd.DataFrame(columns=[
            "id_peserta", "tanggal_pemeriksaan", "usia_bulan", "berat_kg", "tinggi_cm",
            "lingkar_kepala_cm", "vitamin_a", "imunisasi", "z_bb_u", "z_tb_u", "status_gizi",
            "jadwal_berikutnya", "catatan", "nama", "jenis_kelamin", "alamat_dusun",
            "tanggal_lahir", "id_orang_tua", "nama_orang_tua", "email", "bulan", "tahun", "periode"
        ])

    b_df["tanggal_pemeriksaan"] = pd.to_datetime(b_df["tanggal_pemeriksaan"], errors="coerce")
    for col in ["usia_bulan", "berat_kg", "tinggi_cm", "lingkar_kepala_cm", "z_bb_u", "z_tb_u"]:
        if col in b_df.columns:
            b_df[col] = pd.to_numeric(b_df[col], errors="coerce")

    p = get_all_peserta()
    if not p.empty and "id_peserta" in p.columns:
        p = p.drop_duplicates(subset=["id_peserta"], keep="first")
        cols_to_merge = [c for c in ["id_peserta", "nama", "jenis_kelamin", "alamat_dusun", "email",
                                     "tanggal_lahir", "id_orang_tua", "nama_orang_tua"] if c in p.columns]
        b_df = b_df.merge(p[cols_to_merge], on="id_peserta", how="left")

    # Kolom waktu derivatif
    b_df["bulan"] = b_df["tanggal_pemeriksaan"].dt.month
    b_df["tahun"] = b_df["tanggal_pemeriksaan"].dt.year
    b_df["periode"] = b_df["tanggal_pemeriksaan"].dt.strftime("%Y-%m")

    return b_df


def get_pemeriksaan_ibu(require_supabase: bool = False) -> pd.DataFrame:
    """
    Mengambil data pemeriksaan ibu hamil beserta klasifikasi trimester
    dan gabungan data peserta (tanpa nomor telepon).
    """
    client = get_supabase_client()
    connected = is_connected()
    i_df = pd.DataFrame()
    if require_supabase and (not connected or not client):
        raise RuntimeError("Supabase tidak tersedia untuk mengambil data pemeriksaan ibu hamil.")
    if connected and client:
        try:
            res = client.table("pemeriksaan_ibu_hamil").select("*").order("tanggal_pemeriksaan").execute()
            if res.data:
                i_df = pd.DataFrame(res.data)
        except Exception as e:
            print(f"[Supabase] Error get_pemeriksaan_ibu: {e}")
            if require_supabase:
                raise

    if connected and client:
        if i_df.empty:
            return pd.DataFrame(columns=[
                "id_peserta", "tanggal_pemeriksaan", "usia_kehamilan_minggu", "berat_kg", "lila_cm",
                "sistol", "diastol", "hb_gdl", "tfu_cm", "djj_bpm", "tablet_fe", "status_kek",
                "status_anemia", "status_hipertensi", "risiko", "jadwal_berikutnya", "hpl", "catatan",
                "nama", "alamat_dusun", "email", "trimester", "bulan", "tahun", "periode"
            ])
    else:
        i_df = load_local_csv("pemeriksaan_ibu_hamil")

    if i_df.empty:
        return pd.DataFrame(columns=[
            "id_peserta", "tanggal_pemeriksaan", "usia_kehamilan_minggu", "berat_kg", "lila_cm",
            "sistol", "diastol", "hb_gdl", "tfu_cm", "djj_bpm", "tablet_fe", "status_kek",
            "status_anemia", "status_hipertensi", "risiko", "jadwal_berikutnya", "hpl", "catatan",
            "nama", "alamat_dusun", "email", "trimester", "bulan", "tahun", "periode"
        ])

    i_df["tanggal_pemeriksaan"] = pd.to_datetime(i_df["tanggal_pemeriksaan"], errors="coerce")
    for col in ["usia_kehamilan_minggu", "berat_kg", "lila_cm", "sistol", "diastol", "hb_gdl", "tfu_cm", "djj_bpm"]:
        if col in i_df.columns:
            i_df[col] = pd.to_numeric(i_df[col], errors="coerce")

    p = get_all_peserta()
    if not p.empty and "id_peserta" in p.columns:
        p = p.drop_duplicates(subset=["id_peserta"], keep="first")
        cols_to_merge = [c for c in ["id_peserta", "nama", "usia_ibu_tahun", "alamat_dusun", "email"] if c in p.columns]
        i_df = i_df.merge(p[cols_to_merge], on="id_peserta", how="left")

    if "usia_kehamilan_minggu" in i_df.columns:
        i_df["trimester"] = pd.cut(
            i_df["usia_kehamilan_minggu"],
            [0, 13, 27, 45],
            labels=["Trimester 1", "Trimester 2", "Trimester 3"]
        ).astype(str)

    i_df["bulan"] = i_df["tanggal_pemeriksaan"].dt.month
    i_df["tahun"] = i_df["tanggal_pemeriksaan"].dt.year
    i_df["periode"] = i_df["tanggal_pemeriksaan"].dt.strftime("%Y-%m")

    return i_df


def get_pemeriksaan_by_peserta(id_peserta: str) -> pd.DataFrame:
    """Mengambil riwayat pemeriksaan spesifik untuk satu peserta (Balita atau Ibu Hamil)."""
    if not id_peserta:
        return pd.DataFrame()
    pid = id_peserta.strip().upper()
    if pid.startswith("BLT"):
        df = get_pemeriksaan_balita()
    elif pid.startswith("IBU"):
        df = get_pemeriksaan_ibu()
    else:
        info = get_peserta_by_id(pid)
        if info and info.get("jenis_peserta") == "Balita":
            df = get_pemeriksaan_balita()
        else:
            df = get_pemeriksaan_ibu()

    if df.empty or "id_peserta" not in df.columns:
        return pd.DataFrame()

    match = df[df["id_peserta"].astype(str).str.upper() == pid]
    if match.empty:
        return pd.DataFrame()

    return match.sort_values("tanggal_pemeriksaan", ascending=False)


def get_latest_pemeriksaan(df: pd.DataFrame) -> pd.DataFrame:
    """Mengambil pemeriksaan terakhir per peserta."""
    if df.empty or "id_peserta" not in df.columns or "tanggal_pemeriksaan" not in df.columns:
        return pd.DataFrame()
    return df.sort_values("tanggal_pemeriksaan").groupby("id_peserta", as_index=False).tail(1)


def _parse_measurement(
    data: Dict[str, Any],
    field: str,
    label: str,
    minimum: float,
    maximum: float,
    integer: bool = False,
    optional: bool = False
) -> Tuple[Optional[float], str]:
    raw_value = data.get(field)
    if raw_value is None or str(raw_value).strip() == "":
        if optional:
            return None, ""
        return None, f"{label} wajib diisi."

    raw_text = str(raw_value).strip()
    if not re.fullmatch(r"\d+(?:\.\d+)?", raw_text):
        return None, f"{label} harus berupa angka."
    try:
        value = float(raw_text)
    except (TypeError, ValueError):
        return None, f"{label} harus berupa angka."

    if not math.isfinite(value) or not minimum <= value <= maximum:
        return None, f"{label} harus bernilai antara {minimum:g} dan {maximum:g}."
    if integer and not value.is_integer():
        return None, f"{label} harus berupa bilangan bulat."
    return (int(value) if integer else value), ""


def add_pemeriksaan_balita(data: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """Menyimpan pemeriksaan balita baru dan menghitung Z-score WHO secara akurat."""
    pid = str(data.get("id_peserta") or "").strip().upper()
    peserta_info = get_peserta_by_id(pid)
    if not peserta_info:
        return False, f"Peserta {pid} tidak ditemukan.", {}
    if peserta_info.get("jenis_peserta") != "Balita":
        return False, f"Peserta {pid} bukan peserta balita.", {}

    bb, error = _parse_measurement(data, "berat_kg", "Berat badan", 0.5, 50)
    if error:
        return False, error, {}
    tb, error = _parse_measurement(data, "tinggi_cm", "Tinggi badan", 20, 150)
    if error:
        return False, error, {}
    lk, error = _parse_measurement(
        data, "lingkar_kepala_cm", "Lingkar kepala", 20, 80, optional=True
    )
    if error:
        return False, error, {}
    try:
        tgl = pd.to_datetime(data.get("tanggal_pemeriksaan", date.today()), errors="raise").date()
    except (TypeError, ValueError):
        return False, "Tanggal pemeriksaan tidak valid.", {}
    if tgl > date.today():
        return False, "Tanggal pemeriksaan tidak boleh di masa depan.", {}

    vitamin_a = str(data.get("vitamin_a") or "Tidak").strip()
    imunisasi = str(data.get("imunisasi") or "Lengkap sesuai usia").strip()
    if vitamin_a not in {"Ya", "Tidak"}:
        return False, "Pilihan pemberian vitamin A tidak valid.", {}
    if imunisasi not in {"Lengkap sesuai usia", "Belum lengkap"}:
        return False, "Status imunisasi tidak valid.", {}

    # Hitung usia bulan saat pemeriksaan secara aman jika tanggal_lahir kosong/NaT
    raw_dob = peserta_info.get("tanggal_lahir")
    parsed_dob = pd.to_datetime(raw_dob, errors="coerce") if raw_dob not in (None, "") else pd.NaT
    if not pd.isna(parsed_dob):
        tgl_lahir = parsed_dob.date()
        age = round(max(0.0, (tgl.year - tgl_lahir.year) * 12 + tgl.month - tgl_lahir.month + (tgl.day - tgl_lahir.day) / 30.4), 1)
    else:
        fallback_age = data.get("usia_bulan") if data.get("usia_bulan") not in (None, "") else peserta_info.get("usia_bulan", 0.0)
        try:
            age = round(max(0.0, float(fallback_age or 0.0)), 1)
        except (TypeError, ValueError):
            age = 0.0

    sex = peserta_info.get("jenis_kelamin", "Laki-laki")
    zb = gizi.zscore(sex, "bb", age, bb)
    zt = gizi.zscore(sex, "tb", age, tb)
    status = gizi.status_gizi(zb, zt)
    raw_next = str(data.get("jadwal_berikutnya") or "").strip()
    if raw_next:
        try:
            next_date = date.fromisoformat(raw_next[:10])
        except ValueError:
            return False, "Format jadwal kunjungan berikutnya tidak valid.", {}
        if next_date < tgl:
            return False, "Jadwal kunjungan berikutnya tidak boleh sebelum tanggal pemeriksaan.", {}
    else:
        next_date = tgl + timedelta(days=28)

    row = {
        "id_peserta": pid,
        "tanggal_pemeriksaan": str(tgl),
        "usia_bulan": age,
        "berat_kg": bb,
        "tinggi_cm": tb,
        "lingkar_kepala_cm": lk,
        "vitamin_a": vitamin_a,
        "imunisasi": imunisasi,
        "z_bb_u": zb,
        "z_tb_u": zt,
        "status_gizi": status,
        "jadwal_berikutnya": str(next_date),
        "catatan": data.get("catatan", "")
    }

    client = get_supabase_client()
    if is_connected() and client:
        try:
            existing = (client.table("pemeriksaan_balita")
                        .select("id")
                        .eq("id_peserta", pid)
                        .eq("tanggal_pemeriksaan", str(tgl))
                        .limit(1)
                        .execute())
            if existing.data:
                return False, f"Pemeriksaan balita {pid} pada tanggal {tgl} sudah tersimpan.", {}
            result = client.table("pemeriksaan_balita").insert(row).select("*").execute()
            if not result.data:
                return False, "Supabase tidak mengembalikan data pemeriksaan balita yang tersimpan.", {}
            return True, f"Pemeriksaan balita {pid} berhasil disimpan di Supabase.", row
        except Exception as e:
            print(f"[Supabase] Error add_pemeriksaan_balita: {e}")
            return False, f"Gagal menyimpan pemeriksaan balita ke Supabase: {e}", {}

    if get_db_status().get("status") != "offline_local":
        return False, "Supabase belum terhubung. Pemeriksaan balita tidak disimpan.", {}

    local_df = load_local_csv("pemeriksaan_balita")
    if not local_df.empty and {"id_peserta", "tanggal_pemeriksaan"}.issubset(local_df.columns):
        dup = local_df[
            (local_df["id_peserta"].astype(str).str.upper() == pid)
            & (local_df["tanggal_pemeriksaan"].astype(str).str[:10] == str(tgl))
        ]
        if not dup.empty:
            return False, f"Pemeriksaan balita {pid} pada tanggal {tgl} sudah tersimpan.", {}
    new_df = pd.concat([local_df, pd.DataFrame([row])], ignore_index=True)
    if save_local_csv("pemeriksaan_balita", new_df):
        return True, f"Pemeriksaan balita {pid} berhasil disimpan secara lokal.", row
    return False, "Gagal menyimpan pemeriksaan balita secara lokal.", {}


def add_pemeriksaan_ibu(data: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    """Menyimpan pemeriksaan ibu hamil baru dan menghitung faktor risiko maternal."""
    pid = str(data.get("id_peserta") or "").strip().upper()
    peserta_info = get_peserta_by_id(pid)
    if not peserta_info:
        return False, f"Peserta {pid} tidak ditemukan.", {}
    if peserta_info.get("jenis_peserta") != "Ibu Hamil":
        return False, f"Peserta {pid} bukan peserta ibu hamil.", {}

    try:
        tgl = pd.to_datetime(data.get("tanggal_pemeriksaan", date.today()), errors="raise").date()
    except (TypeError, ValueError):
        return False, "Tanggal pemeriksaan tidak valid.", {}
    if tgl > date.today():
        return False, "Tanggal pemeriksaan tidak boleh di masa depan.", {}

    measurements = [
        ("usia_kehamilan_minggu", "Usia kehamilan", 1, 45, True, False),
        ("berat_kg", "Berat badan", 20, 300, False, False),
        ("lila_cm", "LILA", 5, 80, False, False),
        ("sistol", "Tekanan sistolik", 50, 300, True, False),
        ("diastol", "Tekanan diastolik", 30, 200, True, False),
        ("hb_gdl", "Hemoglobin", 3, 25, False, False),
        ("tfu_cm", "TFU", 1, 60, False, True),
        ("djj_bpm", "DJJ", 50, 250, True, True),
    ]
    values = {}
    for field, label, minimum, maximum, integer, optional in measurements:
        value, error = _parse_measurement(
            data, field, label, minimum, maximum, integer=integer, optional=optional
        )
        if error:
            return False, error, {}
        values[field] = value

    w = int(values["usia_kehamilan_minggu"])
    bb = float(values["berat_kg"])
    lila = float(values["lila_cm"])
    hb = float(values["hb_gdl"])
    sis = int(values["sistol"])
    dia = int(values["diastol"])
    if dia >= sis:
        return False, "Tekanan diastolik harus lebih rendah dari tekanan sistolik.", {}
    tfu = values["tfu_cm"]
    djj = values["djj_bpm"]
    fe = str(data.get("tablet_fe") or "").strip()
    if fe not in {"Diberikan", "Belum diberikan"}:
        return False, "Status pemberian tablet Fe tidak valid.", {}

    kek, an, hip, r = gizi.risiko_ibu(sis, dia, hb, lila)
    raw_next = str(data.get("jadwal_berikutnya") or "").strip()
    if raw_next:
        try:
            next_date = date.fromisoformat(raw_next[:10])
        except ValueError:
            return False, "Format jadwal kontrol berikutnya tidak valid.", {}
        if next_date < tgl:
            return False, "Jadwal kontrol berikutnya tidak boleh sebelum tanggal pemeriksaan.", {}
    else:
        next_date = tgl + timedelta(days=14 if r == "Risiko tinggi" else 28)
    hpl_date = tgl + timedelta(days=max(0, 40 - w) * 7)

    row = {
        "id_peserta": pid,
        "tanggal_pemeriksaan": str(tgl),
        "usia_kehamilan_minggu": w,
        "berat_kg": bb,
        "lila_cm": lila,
        "sistol": sis,
        "diastol": dia,
        "hb_gdl": hb,
        "tfu_cm": tfu,
        "djj_bpm": djj,
        "tablet_fe": fe,
        "status_kek": kek,
        "status_anemia": an,
        "status_hipertensi": hip,
        "risiko": r,
        "jadwal_berikutnya": str(next_date),
        "hpl": str(hpl_date),
        "catatan": data.get("catatan", "")
    }

    client = get_supabase_client()
    if is_connected() and client:
        try:
            existing = (client.table("pemeriksaan_ibu_hamil")
                        .select("id")
                        .eq("id_peserta", pid)
                        .eq("tanggal_pemeriksaan", str(tgl))
                        .limit(1)
                        .execute())
            if existing.data:
                return False, f"Pemeriksaan ibu hamil {pid} pada tanggal {tgl} sudah tersimpan.", {}
            result = client.table("pemeriksaan_ibu_hamil").insert(row).select("*").execute()
            if not result.data:
                return False, "Supabase tidak mengembalikan data pemeriksaan ibu hamil yang tersimpan.", {}
            return True, f"Pemeriksaan ibu hamil {pid} berhasil disimpan di Supabase.", row
        except Exception as e:
            print(f"[Supabase] Error add_pemeriksaan_ibu: {e}")
            return False, f"Gagal menyimpan pemeriksaan ibu hamil ke Supabase: {e}", {}

    if get_db_status().get("status") != "offline_local":
        return False, "Supabase belum terhubung. Pemeriksaan ibu hamil tidak disimpan.", {}

    local_df = load_local_csv("pemeriksaan_ibu_hamil")
    if not local_df.empty and {"id_peserta", "tanggal_pemeriksaan"}.issubset(local_df.columns):
        dup = local_df[
            (local_df["id_peserta"].astype(str).str.upper() == pid)
            & (local_df["tanggal_pemeriksaan"].astype(str).str[:10] == str(tgl))
        ]
        if not dup.empty:
            return False, f"Pemeriksaan ibu hamil {pid} pada tanggal {tgl} sudah tersimpan.", {}
    new_df = pd.concat([local_df, pd.DataFrame([row])], ignore_index=True)
    if save_local_csv("pemeriksaan_ibu_hamil", new_df):
        return True, f"Pemeriksaan ibu hamil {pid} berhasil disimpan secara lokal.", row
    return False, "Gagal menyimpan pemeriksaan ibu hamil secara lokal.", {}
