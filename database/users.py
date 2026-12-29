"""
Modul Autentikasi dan Manajemen Pengguna Posyandu Digital
Mendukung Supabase Auth penuh (sign up, sign in, sign out, user session)
serta sinkronisasi profil pengguna ke tabel 'users' PostgreSQL dengan fallback lokal aman.
"""
import uuid
from typing import Optional, Dict, Any, List, Tuple
import pandas as pd
from services import gizi
from .connection import create_auth_client, get_supabase_client, is_connected, load_local_csv, save_local_csv


def normalize_whatsapp(value: Any) -> Optional[str]:
    """Membersihkan nomor WhatsApp ke format internasional 62 dan memvalidasi panjangnya."""
    digits = "".join(char for char in str(value or "") if char.isdigit())
    if digits.startswith("08"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    return digits if 10 <= len(digits) <= 15 else None


def sign_up_user(email: str, password: str, role: str, nama: str, nomor_wa: str = "") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Registrasi mandiri pengguna baru menggunakan Supabase Auth.
    Mengenkripsi password secara aman dan menyimpan profil ke tabel users.
    """
    e_clean = email.strip().lower()
    n_clean = nama.strip()
    if len(password) < 6:
        return False, "Password minimal 6 karakter demi keamanan akun.", None
    if not n_clean:
        return False, "Nama lengkap wajib diisi.", None
    if role not in ["Kader", "Ibu Hamil", "Orang Tua Balita"]:
        return False, "Peran pengguna tidak valid.", None
    wa_clean = normalize_whatsapp(nomor_wa) if str(nomor_wa or "").strip() else ""
    if nomor_wa and not wa_clean:
        return False, "Nomor WhatsApp wajib diisi dengan 10–15 digit yang valid.", None
    if e_clean and ("@" not in e_clean or " " in e_clean):
        return False, "Email tidak valid. Pastikan memasukkan alamat email yang benar.", None
    if not e_clean:
        if not wa_clean:
            return False, "Nomor WhatsApp wajib diisi untuk membuat akun.", None
        e_clean = f"{wa_clean}@users.jejaktumbuh.invalid"
    username = email.strip().split("@")[0].lower() if email.strip() else wa_clean

    client = get_supabase_client()
    auth_client = create_auth_client() or client
    user_id = ""

    if is_connected() and client and auth_client:
        try:
            # 1. Pendaftaran akun autentikasi di Supabase Auth
            auth_res = auth_client.auth.sign_up({
                "email": e_clean,
                "password": password,
                "options": {
                    "data": {
                        "role": role,
                        "nama": n_clean,
                        "username": username,
                        "nomor_wa": wa_clean,
                        "no_wa_norm": wa_clean,
                        "nama_ortu": n_clean.casefold() if role == "Orang Tua Balita" else "",
                    }
                }
            })

            if auth_res.user:
                user_id = str(auth_res.user.id)
                user_record = {
                    "id": user_id,
                    "username": username,
                    "email": e_clean,
                    "role": role,
                    "nama": n_clean,
                    "id_peserta": "",
                    "nomor_wa": wa_clean,
                    "no_wa_norm": wa_clean,
                    "nama_ortu": n_clean.casefold() if role == "Orang Tua Balita" else "",
                }

                # 2. Simpan profil ke tabel public.users
                try:
                    client.table("users").upsert(user_record, on_conflict="id").execute()
                except Exception as insert_err:
                    print(f"[Supabase] Warning on profile upsert: {insert_err}")

                return True, "Registrasi akun berhasil di Supabase! Silakan login untuk melengkapi biodata.", user_record
            else:
                return False, "Gagal membuat akun autentikasi di Supabase.", None
        except Exception as e:
            err_msg = str(e)
            if "already registered" in err_msg.lower() or "unique" in err_msg.lower():
                if not email.strip():
                    return False, "Nomor WhatsApp ini sudah terdaftar. Silakan masuk atau gunakan nomor lain.", None
                return False, "Email ini sudah terdaftar. Silakan login atau gunakan email lain.", None
            print(f"[Supabase] Auth sign_up error: {e}")
            # Fallback ke penyimpanan lokal jika koneksi Supabase terputus
            pass

    # ==========================================
    # FALLBACK ENGINE (LOKAL)
    # ==========================================
    df = load_local_csv("users")
    if not df.empty and "email" in df.columns:
        if (df["email"].astype(str).str.lower() == e_clean).any():
            if not email.strip():
                return False, "Nomor WhatsApp ini sudah terdaftar pada sistem.", None
            return False, "Email ini sudah terdaftar pada sistem.", None
    if not df.empty and "username" in df.columns:
        if (df["username"].astype(str).str.lower() == username.lower()).any():
            return False, "Nomor WhatsApp ini sudah terhubung ke akun lain.", None

    user_id = str(uuid.uuid4())
    pw_hash = gizi.hash_pw(password)
    user_record = {
        "id": user_id,
        "username": username,
        "email": e_clean,
        "password_hash": pw_hash,
        "role": role,
        "nama": n_clean,
        "id_peserta": "",
        "nomor_wa": wa_clean,
        "no_wa_norm": wa_clean,
        "nama_ortu": n_clean.casefold() if role == "Orang Tua Balita" else "",
    }

    new_df = pd.concat([df, pd.DataFrame([user_record])], ignore_index=True)
    if save_local_csv("users", new_df):
        safe_record = dict(user_record)
        safe_record.pop("password_hash", None)
        return True, "Registrasi berhasil! Akun Anda telah aktif.", safe_record

    return False, "Gagal mendaftarkan akun. Silakan coba beberapa saat lagi.", None


def sign_in_user(email_or_username: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Login menggunakan nama terdaftar, dengan kompatibilitas username/email lama.
    Mengembalikan profil akun lengkap pengguna.
    """
    target = str(email_or_username or "").strip()
    target_lower = target.casefold()
    if not target or not password:
        return False, "Nama dan password wajib diisi.", None
    username_target = normalize_whatsapp(target) if "@" not in target else target_lower
    username_target = username_target or target_lower

    client = get_supabase_client()
    auth_client = create_auth_client() or client

    # Coba via Supabase Auth jika online
    if is_connected() and client and auth_client:
        try:
            lookup_email = target_lower if "@" in target_lower else ""
            name_profile = None

            if not lookup_email:
                name_res = client.table("users").select("*").ilike("nama", target).execute()
                name_matches = [
                    record for record in (name_res.data or [])
                    if str(record.get("nama", "")).strip().casefold() == target_lower
                ]
                if len(name_matches) > 1:
                    return False, "Lebih dari satu akun memakai nama ini. Hubungi pengelola Posyandu untuk membedakan akun sebelum masuk.", None
                if name_matches:
                    name_profile = name_matches[0]
                    lookup_email = str(name_profile.get("email", "")).strip().lower()

            # Username tetap didukung untuk akun lama dan akses demo kader.
            if not lookup_email and "@" not in target_lower:
                u_lookup = client.table("users").select("email").eq("username", username_target).limit(1).execute()
                if u_lookup.data:
                    lookup_email = str(u_lookup.data[0].get("email", "")).strip().lower()

            if not lookup_email:
                lookup_email = target_lower

            auth_res = auth_client.auth.sign_in_with_password({
                "email": lookup_email,
                "password": password
            })

            if auth_res.user:
                uid = str(auth_res.user.id)
                # Ambil profil dari tabel users
                prof_res = client.table("users").select("*").eq("id", uid).limit(1).execute()
                if prof_res.data:
                    profile = prof_res.data[0]
                elif name_profile:
                    profile = name_profile
                else:
                    # Buat record default dari metadata jika belum ada
                    meta = auth_res.user.user_metadata or {}
                    profile = {
                        "id": uid,
                        "username": meta.get("username", lookup_email.split("@")[0]),
                        "email": lookup_email,
                        "role": meta.get("role", "Orang Tua Balita"),
                        "nama": meta.get("nama", lookup_email.split("@")[0]),
                        "id_peserta": ""
                    }
                    try:
                        client.table("users").insert(profile).execute()
                    except Exception:
                        pass

                return True, "Login berhasil!", profile
        except Exception as e:
            err_str = str(e).lower()
            if "invalid login credentials" in err_str or "invalid_grant" in err_str:
                return False, "Nama atau password salah. Silakan periksa kembali.", None
            print(f"[Supabase] Sign in error: {e}")

    # Fallback lokal
    df = load_local_csv("users")
    if not df.empty:
        matched = df.iloc[0:0]
        if "nama" in df.columns and "@" not in target_lower:
            name_mask = df["nama"].fillna("").astype(str).str.strip().str.casefold() == target_lower
            name_matches = df[name_mask]
            if len(name_matches) > 1:
                return False, "Lebih dari satu akun memakai nama ini. Hubungi pengelola Posyandu untuk membedakan akun sebelum masuk.", None
            if len(name_matches) == 1:
                matched = name_matches

        if matched.empty and "@" in target_lower and "email" in df.columns:
            matched = df[df["email"].fillna("").astype(str).str.casefold() == target_lower]
        elif matched.empty and "username" in df.columns:
            matched = df[df["username"].fillna("").astype(str).str.casefold().isin({target_lower, str(username_target).casefold()})]

        if not matched.empty:
            stored_hash = matched.iloc[0].get("password_hash", "")
            if stored_hash == gizi.hash_pw(password):
                user_safe = matched.iloc[0].fillna("").to_dict()
                user_safe.pop("password_hash", None)
                return True, "Login berhasil!", user_safe

    return False, "Akun tidak ditemukan atau nama/password salah.", None


def sign_out_user() -> bool:
    """Mengakhiri session pengguna di Supabase tanpa mengganggu koneksi pengguna lain."""
    auth_client = create_auth_client()
    if is_connected() and auth_client:
        try:
            auth_client.auth.sign_out()
            return True
        except Exception as e:
            print(f"[Supabase] Sign out error: {e}")
    return True


def get_user_profile_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Mengambil profil pengguna berdasarkan User ID (UUID)."""
    if not user_id:
        return None
    client = get_supabase_client()
    if is_connected() and client:
        try:
            res = client.table("users").select("*").eq("id", user_id).limit(1).execute()
            if res.data and len(res.data) > 0:
                return res.data[0]
        except Exception as e:
            print(f"[Supabase] Error get profile: {e}")

    df = load_local_csv("users")
    if not df.empty and "id" in df.columns:
        match = df[df["id"].astype(str) == str(user_id)]
        if not match.empty:
            return match.iloc[0].fillna("").to_dict()
    return None


def update_user_profile(user_id: str, updates: Dict[str, Any]) -> Tuple[bool, str]:
    """Memperbarui informasi profil pengguna (misalnya id_peserta setelah mengisi biodata)."""
    if not user_id:
        return False, "User ID tidak valid."

    client = get_supabase_client()
    if is_connected() and client:
        try:
            client.table("users").update(updates).eq("id", user_id).execute()
            return True, "Profil berhasil diperbarui."
        except Exception as e:
            print(f"[Supabase] Error update profile: {e}")

    df = load_local_csv("users")
    if not df.empty and "id" in df.columns:
        idx = df[df["id"].astype(str) == str(user_id)].index
        if len(idx) > 0:
            for k, v in updates.items():
                if k in df.columns:
                    df.loc[idx, k] = v
                else:
                    df[k] = ""
                    df.loc[idx, k] = v
            save_local_csv("users", df)
            return True, "Profil berhasil diperbarui secara lokal."
    return False, "Gagal memperbarui profil pengguna."


def get_users() -> pd.DataFrame:
    """Mengambil daftar akun pengguna untuk monitoring administrasi."""
    client = get_supabase_client()
    if is_connected() and client:
        try:
            res = client.table("users").select("id,username,email,role,nama,id_peserta,created_at").execute()
            if res.data:
                return pd.DataFrame(res.data)
        except Exception as e:
            print(f"[Supabase] Error get_users: {e}")

    df = load_local_csv("users")
    if not df.empty:
        cols = [c for c in ["id", "username", "email", "role", "nama", "id_peserta", "created_at"] if c in df.columns]
        return df[cols]
    return pd.DataFrame(columns=["id", "username", "email", "role", "nama", "id_peserta"])


# Kompatibilitas fungsi terdahulu
def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    return get_user_profile_by_id(username) or sign_in_user(username, "")[2]


def authenticate_user(username: str, password_plain: str) -> Optional[Dict[str, Any]]:
    sukses, _, profile = sign_in_user(username, password_plain)
    return profile if sukses else None


def create_user(username: str, password_plain: str, role: str, nama: str,
                id_peserta: str = "", email: str = "") -> Tuple[bool, str]:
    target_email = email.strip() or f"{username.strip().lower()}@posyandu.id"
    sukses, msg, _ = sign_up_user(target_email, password_plain, role, nama)
    return sukses, msg
