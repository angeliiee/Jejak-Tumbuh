"""Biodata akun peserta dan relasi peserta yang dimiliki akun."""
from datetime import date
from typing import Any, Dict, Optional, Tuple

import pandas as pd

from .connection import get_supabase_client, is_connected, load_local_csv, save_local_csv
from .peserta import get_children_by_parent_user_id, get_peserta_by_id, get_peserta_by_user_id
from .users import get_user_profile_by_id, update_user_profile


def _user_for_identity(user_id: str, role: str) -> Optional[Dict[str, Any]]:
    profile = get_user_profile_by_id(user_id)
    if profile and str(profile.get("role", "")) == role:
        return profile
    if is_connected():
        client = get_supabase_client()
        if client:
            try:
                result = client.table("users").select("*").eq("username", str(user_id)).eq("role", role).limit(1).execute()
                if result.data:
                    return result.data[0]
            except Exception:
                return None
        return None
    users = load_local_csv("users")
    if users.empty or "username" not in users.columns:
        return None
    match = users[
        users["username"].fillna("").astype(str).str.casefold().eq(str(user_id).casefold())
        & users["role"].fillna("").astype(str).eq(role)
    ]
    return match.iloc[0].fillna("").to_dict() if not match.empty else None


def _parent_records(user_id: str):
    if is_connected():
        client = get_supabase_client()
        if not client:
            return []
        try:
            result = client.table("orang_tua").select("*").eq("user_id", user_id).execute()
            return result.data or []
        except Exception:
            return []
    parents = load_local_csv("orang_tua")
    if parents.empty or "user_id" not in parents.columns:
        return []
    return parents[parents["user_id"].fillna("").astype(str).eq(str(user_id))].fillna("").to_dict("records")


def get_self_profile(user_id: str, role: str) -> Optional[Dict[str, Any]]:
    """Ambil profil peserta hanya dari relasi user_id akun yang sedang masuk."""
    if not user_id or role not in {"Orang Tua Balita", "Ibu Hamil"}:
        return None
    account = _user_for_identity(user_id, role)
    if not account:
        return None

    if role == "Ibu Hamil":
        participant = get_peserta_by_user_id(user_id)
        account_pid = str(account.get("id_peserta", "")).strip()
        if not participant and account_pid:
            candidate = get_peserta_by_id(account_pid)
            if candidate and candidate.get("jenis_peserta") == "Ibu Hamil":
                owner_id = str(candidate.get("user_id", "")).strip()
                if not owner_id or owner_id == str(user_id):
                    participant = candidate
        if not participant:
            return None
        return {
            "role": role,
            "nama": participant.get("nama") or account.get("nama", ""),
            "alamat_dusun": participant.get("alamat_dusun") or account.get("alamat_dusun", ""),
            "alamat_lengkap": participant.get("alamat_lengkap", ""),
            "usia_ibu_tahun": participant.get("usia_ibu_tahun", ""),
            "tanggal_lahir": participant.get("tanggal_lahir", "") or "",
            "id_peserta": participant.get("id_peserta", ""),
        }

    kids_df = get_children_by_parent_user_id(user_id)
    parents = _parent_records(user_id)
    is_demo_parent = (
        str(account.get("role", "")) == "Orang Tua Balita"
        and (
            str(account.get("username", "")).strip().casefold() == "ort001"
            or str(account.get("id_peserta", "")).strip().upper() == "ORT001"
        )
    )
    if kids_df.empty and is_demo_parent:
        demo_kid = get_peserta_by_id("BLT001")
        if demo_kid and str(demo_kid.get("id_orang_tua", "")).strip().upper() == "ORT001":
            kids_df = pd.DataFrame([demo_kid])
    if kids_df.empty and not parents:
        return None
    parent = parents[0] if parents else {}
    kids = []
    if not kids_df.empty:
        for _, kid in kids_df.iterrows():
            kids.append({
                "id_peserta": str(kid.get("id_peserta", "")),
                "nama": str(kid.get("nama", "")),
                "tanggal_lahir": str(kid.get("tanggal_lahir", "") or "")[:10],
                "usia_bulan": kid.get("usia_bulan", ""),
            })
    return {
        "role": role,
        "nama": parent.get("nama_ibu") or parent.get("nama_ayah") or parent.get("nama_wali") or account.get("nama") or parent.get("nama_ortu", ""),
        "alamat_dusun": parent.get("alamat_dusun") or account.get("alamat_dusun", ""),
        "alamat_lengkap": parent.get("alamat_lengkap", ""),
        "kids": kids,
    }


def update_self_profile(user_id: str, role: str, values: Dict[str, Any]) -> Tuple[bool, str]:
    """Perbarui biodata sesuai relasi pemilik; tidak menerima ID peserta asing."""
    current = get_self_profile(user_id, role)
    if not current:
        return False, "Profil peserta yang terhubung ke akun ini tidak ditemukan."

    name = str(values.get("nama", "")).strip()
    dusun = str(values.get("alamat_dusun", "")).strip()
    address = str(values.get("alamat_lengkap", "")).strip()
    if not name or dusun not in {"Melati", "Mawar", "Kenanga", "Anggrek"}:
        return False, "Nama wajib diisi dan dusun harus dipilih dari daftar."
    client = get_supabase_client() if is_connected() else None

    if role == "Ibu Hamil":
        participant_id = str(current.get("id_peserta", "")).strip()
        try:
            age = int(values.get("usia_ibu_tahun", ""))
            if not 10 <= age <= 60:
                raise ValueError
        except (TypeError, ValueError):
            return False, "Usia ibu harus berada di antara 10 dan 60 tahun."
        dob = str(values.get("tanggal_lahir", "")).strip() or None
        if dob:
            try:
                birth_date = date.fromisoformat(dob)
                if birth_date > date.today():
                    raise ValueError
                today = date.today()
                age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
                if not 10 <= age <= 60:
                    return False, "Tanggal lahir menghasilkan usia ibu di luar rentang 10–60 tahun."
            except ValueError:
                return False, "Tanggal lahir ibu tidak valid."
        update = {
            "nama": name,
            "alamat_dusun": dusun,
            "alamat_lengkap": address,
            "usia_ibu_tahun": age,
            "tanggal_lahir": dob,
        }
        if client:
            try:
                query = client.table("peserta").update(update).eq("id_peserta", participant_id).eq("jenis_peserta", "Ibu Hamil")
                owner = client.table("peserta").select("user_id").eq("id_peserta", participant_id).limit(1).execute()
                owner_id = str((owner.data or [{}])[0].get("user_id", "")).strip()
                if owner_id and owner_id != str(user_id):
                    return False, "Perubahan ditolak: profil bukan milik akun ini."
                if owner_id:
                    query = query.eq("user_id", user_id)
                result = query.select("id_peserta").execute()
                if not result.data:
                    return False, "Profil ibu hamil tidak dapat diperbarui oleh akun ini."
            except Exception as exc:
                return False, f"Gagal menyimpan biodata kehamilan: {exc}"
        else:
            records = load_local_csv("peserta")
            if records.empty or "id_peserta" not in records.columns:
                return False, "Data peserta tidak tersedia."
            mask = records["id_peserta"].fillna("").astype(str).eq(participant_id)
            mask &= records["jenis_peserta"].fillna("").astype(str).eq("Ibu Hamil")
            if "user_id" in records.columns:
                owner_ids = records.loc[mask, "user_id"].fillna("").astype(str)
                if any(value and value != str(user_id) for value in owner_ids):
                    return False, "Perubahan ditolak: profil bukan milik akun ini."
            if not mask.any():
                return False, "Profil ibu hamil tidak ditemukan."
            for column, value in update.items():
                if column not in records.columns:
                    records[column] = ""
                records.loc[mask, column] = value or ""
            if not save_local_csv("peserta", records):
                return False, "Gagal menyimpan biodata kehamilan."
        user_ok, user_message = update_user_profile(user_id, {"nama": name, "alamat_dusun": dusun})
        if not user_ok:
            return False, user_message
        return True, "Biodata ibu hamil berhasil diperbarui."

    kids = current.get("kids", [])
    owned_ids = {str(kid.get("id_peserta", "")).strip() for kid in kids}
    selected_id = str(values.get("id_peserta", "")).strip()
    if selected_id not in owned_ids:
        return False, "Pilih balita yang terhubung ke akun Anda."
    dob = str(values.get("tanggal_lahir", "")).strip()
    try:
        birth_date = date.fromisoformat(dob)
        if birth_date > date.today():
            raise ValueError
        today = date.today()
        age_months = max(0, (today.year - birth_date.year) * 12 + today.month - birth_date.month - (today.day < birth_date.day))
    except ValueError:
        return False, "Tanggal lahir balita tidak valid."

    parent_ids = {str(parent.get("id_orang_tua", "")).strip() for parent in _parent_records(user_id)}
    account = _user_for_identity(user_id, role) or {}
    if (
        str(account.get("username", "")).strip().casefold() == "ort001"
        or str(account.get("id_peserta", "")).strip().upper() == "ORT001"
    ):
        parent_ids.add("ORT001")
    parent_update = {"nama_ortu": name, "alamat_dusun": dusun, "alamat_lengkap": address}
    child_update = {
        "nama_orang_tua": name,
        "nama_ortu": name.casefold(),
        "alamat_dusun": dusun,
        "alamat_lengkap": address,
    }
    if client:
        try:
            for parent_id in parent_ids:
                if parent_id:
                    client.table("orang_tua").update(parent_update).eq("id_orang_tua", parent_id).eq("user_id", user_id).execute()
            for child in kids:
                child_id = str(child.get("id_peserta", ""))
                update = dict(child_update)
                if child_id == selected_id:
                    update.update({"tanggal_lahir": dob, "usia_bulan": age_months})
                query = client.table("peserta").update(update).eq("id_peserta", child_id).eq("jenis_peserta", "Balita")
                owner_check = client.table("peserta").select("user_id,id_orang_tua").eq("id_peserta", child_id).limit(1).execute()
                owner_row = (owner_check.data or [{}])[0]
                if str(owner_row.get("user_id") or "") == str(user_id):
                    query = query.eq("user_id", user_id)
                elif str(owner_row.get("id_orang_tua") or "") in parent_ids:
                    query = query.eq("id_orang_tua", owner_row.get("id_orang_tua"))
                else:
                    continue
                result = query.select("id_peserta").execute()
                if not result.data:
                    return False, "Sebagian data balita tidak dapat diperbarui oleh akun ini."
        except Exception as exc:
            return False, f"Gagal menyinkronkan biodata orang tua dan balita: {exc}"
    else:
        children_df = load_local_csv("peserta")
        parents_df = load_local_csv("orang_tua")
        if children_df.empty or "id_peserta" not in children_df.columns:
            return False, "Data balita milik akun ini tidak tersedia."
        mask = children_df["id_peserta"].fillna("").astype(str).isin(owned_ids)
        if "user_id" in children_df.columns and "id_orang_tua" in children_df.columns:
            mask &= (
                children_df["user_id"].fillna("").astype(str).eq(str(user_id))
                | children_df["id_orang_tua"].fillna("").astype(str).isin(parent_ids)
            )
        if not mask.any():
            return False, "Perubahan ditolak: data balita bukan milik akun ini."
        for column, value in child_update.items():
            if column not in children_df.columns:
                children_df[column] = ""
            children_df.loc[mask, column] = value
        chosen = mask & children_df["id_peserta"].fillna("").astype(str).eq(selected_id)
        children_df.loc[chosen, "tanggal_lahir"] = dob
        children_df.loc[chosen, "usia_bulan"] = age_months
        if not save_local_csv("peserta", children_df):
            return False, "Gagal menyimpan data balita."
        if not parents_df.empty and "user_id" in parents_df.columns:
            parent_mask = parents_df["user_id"].fillna("").astype(str).eq(str(user_id))
            for column, value in parent_update.items():
                if column not in parents_df.columns:
                    parents_df[column] = ""
                parents_df.loc[parent_mask, column] = value
            if not save_local_csv("orang_tua", parents_df):
                return False, "Data balita tersimpan, tetapi biodata orang tua gagal disinkronkan."
    user_ok, user_message = update_user_profile(user_id, {"nama": name, "nama_ortu": name, "alamat_dusun": dusun})
    if not user_ok:
        return False, user_message
    return True, "Biodata orang tua dan data balita berhasil diperbarui."
