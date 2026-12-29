"""
Modul Pengelolaan Data Peserta Posyandu Digital
Mencakup pendaftaran mandiri (onboarding biodata), pendaftaran oleh kader,
pencarian, pembaruan, dan relasi langsung dengan user ID akun Supabase.
"""
from datetime import date
from typing import Optional, Dict, Any, Tuple, List
import pandas as pd
from .connection import get_db_status, get_supabase_client, is_connected, load_local_csv, save_local_csv
from .users import normalize_whatsapp, update_user_profile


def get_all_peserta() -> pd.DataFrame:
    """Mengambil seluruh data peserta (Balita & Ibu Hamil)."""
    client = get_supabase_client()
    if is_connected() and client:
        try:
            res = client.table("peserta").select("*").order("id_peserta").execute()
            return pd.DataFrame(res.data or [])
        except Exception as e:
            print(f"[Supabase] Error get_all_peserta: {e}")
            return pd.DataFrame()

    return load_local_csv("peserta")


def get_peserta_by_id(id_peserta: str) -> Optional[Dict[str, Any]]:
    """Mencari data peserta spesifik berdasarkan ID peserta."""
    if not id_peserta:
        return None
    pid = id_peserta.strip().upper()

    client = get_supabase_client()
    if is_connected() and client:
        try:
            res = client.table("peserta").select("*").eq("id_peserta", pid).limit(1).execute()
            if res.data and len(res.data) > 0:
                return res.data[0]
        except Exception as e:
            print(f"[Supabase] Error get_peserta_by_id: {e}")
        return None

    df = get_all_peserta()
    if not df.empty and "id_peserta" in df.columns:
        match = df[df["id_peserta"].astype(str).str.upper() == pid]
        if len(match) > 0:
            return match.iloc[0].fillna("").to_dict()
    return None


def get_peserta_by_user_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Mencari peserta yang terhubung dengan akun user ID tertentu (khusus Ibu Hamil)."""
    if not user_id:
        return None
    client = get_supabase_client()
    if is_connected() and client:
        try:
            res = client.table("peserta").select("*").eq("user_id", user_id).limit(1).execute()
            if res.data and len(res.data) > 0:
                return res.data[0]
        except Exception as e:
            print(f"[Supabase] Error get_peserta_by_user_id: {e}")
        return None

    df = get_all_peserta()
    if not df.empty and "user_id" in df.columns:
        match = df[df["user_id"].astype(str) == str(user_id)]
        if not match.empty:
            return match.iloc[0].fillna("").to_dict()
    return None


def get_children_by_parent_user_id(user_id: str) -> pd.DataFrame:
    """Ambil balita yang punya owner user ID atau relasi orang tua milik akun tersebut."""
    uid = str(user_id or "").strip()
    if not uid:
        return pd.DataFrame()

    def normalize_name(value: Any) -> str:
        if value is None:
            return ""
        try:
            if pd.isna(value):
                return ""
        except (TypeError, ValueError):
            pass
        return str(value or "").strip().casefold()

    def first_name(record: Dict[str, Any], fields: Tuple[str, ...]) -> str:
        for field in fields:
            value = normalize_name(record.get(field))
            if value:
                return value
        return ""

    def child_matches_parent(child: Dict[str, Any], parent: Dict[str, Any]) -> bool:
        child_name = first_name(child, ("nama_ortu", "nama_orang_tua"))
        parent_name = first_name(parent, ("nama_ortu", "nama_ibu", "nama_ayah", "nama_wali"))
        # ID relasi saja tidak cukup bila dua data dengan ID yang sama memiliki
        # nama orang tua yang bertentangan (misalnya record seed yang tertimpa).
        return not child_name or not parent_name or child_name == parent_name

    client = get_supabase_client()
    if is_connected() and client:
        try:
            direct_res = client.table("peserta").select("*").eq("jenis_peserta", "Balita").eq("user_id", uid).execute()
            direct_rows = direct_res.data or []
            parent_res = client.table("orang_tua").select("*").eq("user_id", uid).execute()
            parents = parent_res.data or []
            parent_ids = {
                str(parent.get("id_orang_tua", "")).strip().upper()
                for parent in parents if parent.get("id_orang_tua")
            }
            linked_rows = []
            if parent_ids:
                linked_res = client.table("peserta").select("*").eq("jenis_peserta", "Balita").in_("id_orang_tua", list(parent_ids)).execute()
                parent_by_id = {str(parent.get("id_orang_tua", "")).strip().upper(): parent for parent in parents}
                linked_rows = [
                    child for child in (linked_res.data or [])
                    if child_matches_parent(child, parent_by_id.get(str(child.get("id_orang_tua", "")).strip().upper(), {}))
                ]
            rows = direct_rows + linked_rows
            result = pd.DataFrame(rows)
            if "id_peserta" in result.columns:
                result = result.drop_duplicates(subset=["id_peserta"])
            return result
        except Exception as e:
            print(f"[Supabase] Error get_children_by_parent_user_id: {e}")
            # Online errors never widen the query to global participant data.
            return pd.DataFrame()

    participants = get_all_peserta()
    if participants is None or participants.empty or "jenis_peserta" not in participants.columns:
        return pd.DataFrame()
    participants = participants[participants["jenis_peserta"].astype(str).str.strip() == "Balita"]
    parents_df = load_local_csv("orang_tua")
    parents = parents_df.fillna("").to_dict("records") if not parents_df.empty else []
    parents_by_id = {
        str(parent.get("id_orang_tua", "")).strip().upper(): parent
        for parent in parents
        if str(parent.get("user_id", "")).strip() == uid and str(parent.get("id_orang_tua", "")).strip()
    }
    direct_mask = participants.get("user_id", pd.Series(index=participants.index, dtype=str)).fillna("").astype(str).str.strip() == uid
    linked_mask = participants.get("id_orang_tua", pd.Series(index=participants.index, dtype=str)).fillna("").astype(str).str.strip().str.upper().isin(set(parents_by_id))
    direct = participants[direct_mask]
    linked = participants[linked_mask]
    if not linked.empty:
        linked = linked[
            linked.apply(
                lambda child: child_matches_parent(
                    child.to_dict(),
                    parents_by_id.get(str(child.get("id_orang_tua", "")).strip().upper(), {}),
                ),
                axis=1,
            )
        ]
    result = pd.concat([direct, linked], ignore_index=True)
    if "id_peserta" in result.columns:
        result = result.drop_duplicates(subset=["id_peserta"])
    return result


def search_peserta(query: str = "", jenis: str = "Semua") -> pd.DataFrame:
    """Mencari peserta berdasarkan kata kunci nama atau ID dan filter jenis."""
    df = get_all_peserta()
    if df.empty:
        return pd.DataFrame()

    if jenis in ["Balita", "Ibu Hamil"]:
        df = df[df["jenis_peserta"] == jenis]

    if query and query.strip():
        q = query.strip()
        mask = (
            df["nama"].astype(str).str.contains(q, case=False, na=False) |
            df["id_peserta"].astype(str).str.contains(q, case=False, na=False)
        )
        if "nama_orang_tua" in df.columns:
            mask = mask | df["nama_orang_tua"].astype(str).str.contains(q, case=False, na=False)
        df = df[mask]

    return df


def generate_next_id(prefix: str) -> str:
    """Menghasilkan ID urut baru berdasarkan prefix (contoh: BLT001, IBU001, ORT001)."""
    df = get_all_peserta()
    max_num = 0
    if not df.empty and "id_peserta" in df.columns:
        matches = df[df["id_peserta"].astype(str).str.startswith(prefix)]
        if not matches.empty:
            nums = pd.to_numeric(matches["id_peserta"].astype(str).str[len(prefix):], errors="coerce")
            max_num = int(nums.max()) if pd.notna(nums.max()) else 0

    if prefix == "ORT":
        client = get_supabase_client()
        if is_connected() and client:
            try:
                ortu_res = client.table("orang_tua").select("id_orang_tua").execute()
                if ortu_res.data:
                    ortu_df_sup = pd.DataFrame(ortu_res.data)
                    matches_o = ortu_df_sup[ortu_df_sup["id_orang_tua"].astype(str).str.startswith("ORT")]
                    if not matches_o.empty:
                        nums = pd.to_numeric(matches_o["id_orang_tua"].astype(str).str[3:], errors="coerce")
                        if pd.notna(nums.max()):
                            max_num = max(max_num, int(nums.max()))
            except Exception:
                pass
        else:
            ortu_df = load_local_csv("orang_tua")
            if not ortu_df.empty and "id_orang_tua" in ortu_df.columns:
                matches_o = ortu_df[ortu_df["id_orang_tua"].astype(str).str.startswith("ORT")]
                if not matches_o.empty:
                    nums = pd.to_numeric(matches_o["id_orang_tua"].astype(str).str[3:], errors="coerce")
                    if pd.notna(nums.max()):
                        max_num = max(max_num, int(nums.max()))

    return f"{prefix}{max_num + 1:03d}"


# ====================================================================
# ONBOARDING BIODATA MANDIRI (USER REGISTRATION FLOW)
# ====================================================================
def save_ibu_biodata(user_id: str, data: Dict[str, Any]) -> Tuple[bool, str, str]:
    """Menyimpan pengisian biodata mandiri pertama kali oleh Ibu Hamil."""
    nama_ibu = data.get("nama", "").strip()
    if not nama_ibu:
        return False, "Nama lengkap ibu hamil wajib diisi.", ""

    new_pid = generate_next_id("IBU")
    today = date.today().isoformat()

    record = {
        "id_peserta": new_pid,
        "user_id": user_id,
        "jenis_peserta": "Ibu Hamil",
        "nama": nama_ibu,
        "email": data.get("email", "").strip(),
        "tanggal_lahir": None,
        "usia_bulan": None,
        "jenis_kelamin": "Perempuan",
        "nama_orang_tua": data.get("nama_suami", "").strip(),
        "id_orang_tua": None,
        "usia_ibu_tahun": int(data.get("usia_ibu_tahun", 28)),
        "usia_kehamilan_minggu": int(data.get("usia_kehamilan_minggu", 12)),
        "alamat_dusun": data.get("alamat_dusun", "Melati"),
        "alamat_lengkap": data.get("alamat_lengkap", ""),
        "status": "Terdaftar",
        "tanggal_daftar": today
    }

    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("peserta").insert(record).execute()
            update_user_profile(user_id, {
                "id_peserta": new_pid,
                "nama": nama_ibu,
                "alamat_dusun": record["alamat_dusun"]
            })
            return True, f"Biodata kehamilan berhasil disimpan! ID Peserta Anda: {new_pid}", new_pid
        except Exception as e:
            print(f"[Supabase] Error save_ibu_biodata: {e}")

    # Fallback lokal
    df = load_local_csv("peserta")
    new_df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    save_local_csv("peserta", new_df)
    update_user_profile(user_id, {
        "id_peserta": new_pid,
        "nama": nama_ibu,
        "alamat_dusun": record["alamat_dusun"]
    })
    return True, f"Biodata kehamilan berhasil disimpan! ID Peserta Anda: {new_pid}", new_pid


def save_ortu_and_balita_biodata(user_id: str, data: Dict[str, Any]) -> Tuple[bool, str, str]:
    """Menyimpan pengisian biodata orang tua dan balita pertama kali."""
    nama_ortu = data.get("nama_orang_tua", "").strip()
    nama_balita = data.get("nama_balita", "").strip()

    if not nama_ortu:
        return False, "Nama orang tua wajib diisi.", ""
    if not nama_balita:
        return False, "Nama balita wajib diisi.", ""

    ortu_id = generate_next_id("ORT")
    balita_id = generate_next_id("BLT")
    today = date.today().isoformat()
    dusun = data.get("alamat_dusun", "Melati")
    alamat = data.get("alamat_lengkap", "")
    email = data.get("email", "")
    no_wa_norm = normalize_whatsapp(data.get("no_wa_norm") or data.get("nomor_wa", "")) or ""
    nama_ortu_norm = str(data.get("nama_ortu") or nama_ortu).strip().casefold()

    # 1. Simpan profil orang tua
    ortu_record = {
        "id_orang_tua": ortu_id,
        "user_id": user_id,
        "nama_ortu": nama_ortu_norm,
        "no_wa_norm": no_wa_norm,
        "nama_ayah": nama_ortu,
        "email": email,
        "alamat_dusun": dusun,
        "alamat_lengkap": alamat
    }

    # 2. Simpan profil balita pertama
    tgl_lahir = data.get("tanggal_lahir", today)
    usia_bln = float(data.get("usia_bulan", 0.0))
    balita_record = {
        "id_peserta": balita_id,
        "user_id": user_id,
        "jenis_peserta": "Balita",
        "nama": nama_balita,
        "email": email,
        "tanggal_lahir": str(tgl_lahir),
        "usia_bulan": usia_bln,
        "jenis_kelamin": data.get("jenis_kelamin", "Laki-laki"),
        "id_orang_tua": ortu_id,
        "nama_orang_tua": nama_ortu,
        "nama_ortu": nama_ortu_norm,
        "no_wa_norm": no_wa_norm,
        "alamat_dusun": dusun,
        "alamat_lengkap": alamat,
        "status": "Terdaftar",
        "tanggal_daftar": today
    }

    update_user_profile(user_id, {
        "id_peserta": ortu_id,
        "nama": nama_ortu,
        "nama_ortu": nama_ortu_norm,
        "alamat_dusun": dusun,
        "no_wa_norm": no_wa_norm,
        "nama_balita_daftar": nama_balita,
        "tanggal_lahir_balita": str(tgl_lahir),
        "jenis_kelamin_balita": data.get("jenis_kelamin", ""),
    })

    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("orang_tua").insert(ortu_record).execute()
            client.table("peserta").insert(balita_record).execute()
            return True, f"Biodata berhasil disimpan! Data si kecil terdaftar dengan ID: {balita_id}", balita_id
        except Exception as e:
            print(f"[Supabase] Error save_ortu_biodata: {e}")

    # Fallback lokal
    df_o = load_local_csv("orang_tua")
    save_local_csv("orang_tua", pd.concat([df_o, pd.DataFrame([ortu_record])], ignore_index=True))

    df_p = load_local_csv("peserta")
    save_local_csv("peserta", pd.concat([df_p, pd.DataFrame([balita_record])], ignore_index=True))

    return True, f"Biodata berhasil disimpan! Data si kecil terdaftar dengan ID: {balita_id}", balita_id


def add_additional_child(user_id: str, id_orang_tua: str, data: Dict[str, Any]) -> Tuple[bool, str, str]:
    """Menambahkan balita berikutnya untuk orang tua yang sudah terdaftar."""
    nama_balita = data.get("nama_balita", "").strip()
    if not nama_balita:
        return False, "Nama balita wajib diisi.", ""

    balita_id = generate_next_id("BLT")
    today = date.today().isoformat()
    tgl_lahir = data.get("tanggal_lahir", today)
    no_wa_norm = normalize_whatsapp(data.get("no_wa_norm") or data.get("nomor_wa", "")) or ""
    nama_ortu_norm = str(data.get("nama_ortu") or data.get("nama_orang_tua", "")).strip().casefold()

    balita_record = {
        "id_peserta": balita_id,
        "user_id": user_id,
        "jenis_peserta": "Balita",
        "nama": nama_balita,
        "email": data.get("email", ""),
        "tanggal_lahir": str(tgl_lahir),
        "usia_bulan": float(data.get("usia_bulan", 0.0)),
        "jenis_kelamin": data.get("jenis_kelamin", "Laki-laki"),
        "id_orang_tua": id_orang_tua,
        "nama_orang_tua": data.get("nama_orang_tua", ""),
        "nama_ortu": nama_ortu_norm,
        "no_wa_norm": no_wa_norm,
        "alamat_dusun": data.get("alamat_dusun", "Melati"),
        "alamat_lengkap": data.get("alamat_lengkap", ""),
        "status": "Terdaftar",
        "tanggal_daftar": today
    }

    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("peserta").insert(balita_record).execute()
            return True, f"Balita baru berhasil ditambahkan dengan ID {balita_id}!", balita_id
        except Exception as e:
            print(f"[Supabase] Error add_additional_child: {e}")

    df_p = load_local_csv("peserta")
    save_local_csv("peserta", pd.concat([df_p, pd.DataFrame([balita_record])], ignore_index=True))
    return True, f"Balita baru berhasil ditambahkan dengan ID {balita_id}!", balita_id


def has_completed_biodata(user: Dict[str, Any]) -> bool:
    """Mengecek apakah pengguna telah melengkapi biodata profilnya."""
    if not user:
        return False

    role = user.get("role", "")
    uid = str(user.get("id", ""))
    pid = user.get("id_peserta", "")

    if role == "Ibu Hamil":
        if pid and pid.startswith("IBU"):
            return True
        p = get_peserta_by_user_id(uid)
        return p is not None

    elif role == "Orang Tua Balita":
        kids = get_children_by_parent_user_id(uid)
        return not kids.empty

    elif role == "Kader":
        # Kader dapat langsung mengakses dashboard
        return True

    return True


# Fungsi pendaftaran oleh Kader
def create_peserta(data: Dict[str, Any]) -> Tuple[bool, str, Optional[str]]:
    """Mendaftarkan peserta baru oleh Kader posyandu."""
    jenis = data.get("jenis_peserta", "").strip()
    nama = data.get("nama", "").strip()
    if jenis not in {"Balita", "Ibu Hamil"}:
        return False, "Jenis peserta tidak valid.", None
    if not nama:
        return False, "Nama peserta wajib diisi.", None

    prefix = "BLT" if jenis == "Balita" else "IBU"
    new_pid = generate_next_id(prefix)
    today = date.today().isoformat()

    record = {
        "id_peserta": new_pid,
        "jenis_peserta": jenis,
        "nama": nama,
        "alamat_dusun": data.get("alamat_dusun", "Melati"),
        "alamat_lengkap": data.get("alamat_lengkap", ""),
        "email": data.get("email", "").strip() or None,
        "status": "Terdaftar",
        "tanggal_daftar": today,
    }

    if jenis == "Balita":
        tgl_lahir = data.get("tanggal_lahir", today)
        record["tanggal_lahir"] = str(tgl_lahir)
        record["usia_bulan"] = float(data.get("usia_bulan", 0))
        record["jenis_kelamin"] = data.get("jenis_kelamin", "Laki-laki")
        record["nama_orang_tua"] = data.get("nama_orang_tua", "").strip()
        # Pendaftaran kader tidak membuat baris orang_tua baru; jaga FK nullable.
        record["id_orang_tua"] = None
    else:
        record["nama_orang_tua"] = data.get("nama_suami", "").strip()
        record["usia_ibu_tahun"] = int(data.get("usia_ibu_tahun", 28))
        record["usia_kehamilan_minggu"] = int(data.get("usia_kehamilan_minggu", 12))
        record["jenis_kelamin"] = "Perempuan"

    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("peserta").insert(record).execute()
            return True, f"Peserta berhasil didaftarkan di Supabase dengan ID {new_pid}.", new_pid
        except Exception as e:
            print(f"[Supabase] Error create_peserta: {e}")
            return False, "Data peserta belum tersimpan di Supabase. Periksa koneksi dan izin tabel, lalu coba lagi.", None

    df = load_local_csv("peserta")
    new_df = pd.concat([df, pd.DataFrame([record])], ignore_index=True)
    if save_local_csv("peserta", new_df):
        return True, f"Peserta berhasil disimpan dengan ID {new_pid}.", new_pid
    return False, "Gagal menyimpan data peserta.", None


def update_peserta(id_peserta: str, data: Dict[str, Any]) -> Tuple[bool, str]:
    """Memperbarui informasi data peserta."""
    pid = id_peserta.strip().upper()
    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("peserta").update(data).eq("id_peserta", pid).execute()
            return True, f"Data peserta {pid} berhasil diperbarui di Supabase."
        except Exception as e:
            print(f"[Supabase] Error update_peserta: {e}")
            return False, f"Gagal memperbarui data peserta {pid} di Supabase: {e}"

    if get_db_status().get("status") != "offline_local":
        return False, "Supabase belum terhubung. Pembaruan data peserta dibatalkan."

    df = load_local_csv("peserta")
    if not df.empty and "id_peserta" in df.columns:
        idx = df[df["id_peserta"].astype(str).str.upper() == pid].index
        if len(idx) > 0:
            for k, v in data.items():
                if k in df.columns:
                    df.loc[idx, k] = v
            save_local_csv("peserta", df)
            return True, f"Data peserta {pid} berhasil diperbarui secara lokal."
    return False, f"Peserta dengan ID {pid} tidak ditemukan."


def delete_peserta(id_peserta: str) -> Tuple[bool, str]:
    """Menghapus peserta beserta riwayat pemeriksaannya."""
    pid = id_peserta.strip().upper()
    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("peserta").delete().eq("id_peserta", pid).execute()
            return True, f"Peserta {pid} berhasil dihapus dari Supabase."
        except Exception as e:
            print(f"[Supabase] Error delete_peserta: {e}")
            return False, f"Gagal menghapus peserta {pid} dari Supabase: {e}"

    if get_db_status().get("status") != "offline_local":
        return False, "Supabase belum terhubung. Penghapusan data peserta dibatalkan."

    df = load_local_csv("peserta")
    if not df.empty and "id_peserta" in df.columns:
        exists_mask = df["id_peserta"].astype(str).str.upper() == pid
        if not exists_mask.any():
            return False, f"Peserta {pid} tidak ditemukan."
        df = df[~exists_mask]
        save_local_csv("peserta", df)
        for exam_tbl in ("pemeriksaan_balita", "pemeriksaan_ibu_hamil"):
            exam_df = load_local_csv(exam_tbl)
            if not exam_df.empty and "id_peserta" in exam_df.columns:
                filtered = exam_df[exam_df["id_peserta"].astype(str).str.upper() != pid]
                if len(filtered) != len(exam_df):
                    save_local_csv(exam_tbl, filtered)
        return True, f"Peserta {pid} berhasil dihapus."
    return False, f"Peserta {pid} tidak ditemukan."
