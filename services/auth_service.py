"""
Layanan autentikasi dan validasi pendaftaran pengguna mandiri Posyandu Digital.
"""
import re
from datetime import date, datetime
from typing import Any, Dict, Optional, Tuple

import database
from database.users import normalize_whatsapp


def parse_registration_payload(form_data: Dict[str, Any]) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Memvalidasi dan menyusun payload registrasi mandiri Ibu Hamil atau Orang Tua Balita."""
    role = str(form_data.get("role", "Orang Tua Balita")).strip()
    nama = str(form_data.get("nama", "")).strip()
    email = str(form_data.get("email", "")).strip().lower()
    pw = str(form_data.get("password", ""))
    pw_conf = str(form_data.get("password_confirm", ""))

    if role not in {"Ibu Hamil", "Orang Tua Balita"}:
        return False, "Peran pendaftaran tidak valid.", None

    if not nama or not pw:
        return False, "Seluruh kolom bertanda bintang wajib diisi.", None

    if not email or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return False, "Email aktif wajib diisi dengan format yang valid.", None

    nomor_wa_input = str(form_data.get("nomor_wa", "")).strip()
    nomor_wa = normalize_whatsapp(nomor_wa_input) if nomor_wa_input else ""
    if nomor_wa_input and not nomor_wa:
        return False, "Nomor WhatsApp opsional harus berisi 10–15 digit yang valid.", None

    if len(pw) < 6:
        return False, "Kata sandi minimal 6 karakter.", None

    if pw != pw_conf:
        return False, "Konfirmasi kata sandi tidak cocok. Silakan ulangi.", None

    alamat = str(form_data.get("alamat", "")).strip()
    rt = str(form_data.get("rt", "")).strip()
    rw = str(form_data.get("rw", "")).strip()
    dusun = str(form_data.get("alamat_dusun", "")).strip()
    if not alamat or not rt or not rw or not dusun:
        return False, "Alamat, RT, RW, dan dusun wajib dilengkapi.", None
    alamat_lengkap = f"{alamat}, RT {rt}, RW {rw}, Dusun {dusun}"

    if role == "Ibu Hamil":
        nama_suami = str(form_data.get("nama_suami", "")).strip()
        try:
            usia_ibu = int(form_data.get("usia_ibu_tahun", ""))
            usia_kehamilan = int(form_data.get("usia_kehamilan_minggu", ""))
        except (TypeError, ValueError):
            return False, "Usia ibu dan usia kandungan harus berupa angka.", None
        if not nama_suami or not 10 <= usia_ibu <= 60 or not 1 <= usia_kehamilan <= 45:
            return (
                False,
                "Lengkapi nama pendamping, usia ibu (10–60 tahun), dan usia kandungan (1–45 minggu).",
                None,
            )
        biodata = {
            "nama": nama,
            "nama_suami": nama_suami,
            "usia_ibu_tahun": usia_ibu,
            "usia_kehamilan_minggu": usia_kehamilan,
            "alamat_dusun": dusun,
            "alamat_lengkap": alamat_lengkap,
            "email": email,
        }
    else:
        nama_balita = str(form_data.get("nama_balita", "")).strip()
        tanggal_lahir = str(form_data.get("tanggal_lahir", "")).strip()
        jenis_kelamin = str(form_data.get("jenis_kelamin", "")).strip()
        try:
            tanggal_lahir_obj = datetime.strptime(tanggal_lahir, "%Y-%m-%d").date()
        except ValueError:
            return False, "Tanggal lahir balita tidak valid.", None
        if tanggal_lahir_obj > date.today() or not nama_balita or jenis_kelamin not in {"Laki-laki", "Perempuan"}:
            return False, "Lengkapi nama, tanggal lahir, dan jenis kelamin balita dengan benar.", None
        usia_bulan = max(
            0.0,
            (date.today().year - tanggal_lahir_obj.year) * 12
            + date.today().month - tanggal_lahir_obj.month
            + (date.today().day - tanggal_lahir_obj.day) / 30.4375,
        )
        if usia_bulan > 60:
            return False, "Usia balita maksimal 60 bulan (5 tahun).", None
        biodata = {
            "nama_orang_tua": nama,
            "nama_ortu": nama.strip().casefold(),
            "no_wa_norm": nomor_wa,
            "nama_balita": nama_balita,
            "tanggal_lahir": tanggal_lahir,
            "usia_bulan": round(usia_bulan, 1),
            "jenis_kelamin": jenis_kelamin,
            "alamat_dusun": dusun,
            "alamat_lengkap": alamat_lengkap,
            "email": email,
        }

    return True, "", {
        "role": role, "nama": nama, "email": email, "password": pw,
        "nomor_wa": nomor_wa, "biodata": biodata,
    }


def register_participant_account(form_data: Dict[str, Any]) -> Tuple[bool, str]:
    """Mendaftarkan akun pengguna baru sekaligus menyimpan biodata peserta."""
    valid, err_msg, parsed = parse_registration_payload(form_data)
    if not valid or not parsed:
        return False, err_msg

    role = parsed["role"]
    users = database.get_users()
    if users is not None and not users.empty and "nama" in users.columns:
        registered_names = users["nama"].fillna("").astype(str).str.strip().str.casefold()
        if parsed["nama"].casefold() in set(registered_names[registered_names != ""]):
            return False, "Nama tersebut sudah terdaftar. Gunakan nama lengkap yang berbeda agar akun dapat dibedakan saat masuk."

    sukses, pesan, new_user = database.sign_up_user(
        parsed["email"], parsed["password"], role, parsed["nama"], parsed["nomor_wa"]
    )
    if not sukses:
        return False, pesan or "Gagal melakukan pendaftaran. Silakan coba lagi."

    user_id = (new_user or {}).get("id")
    if not user_id:
        return (
            False,
            "Akun berhasil dibuat, tetapi ID pengguna tidak tersedia untuk menyimpan biodata. Hubungi pengelola.",
        )

    parsed["biodata"]["email"] = ""

    if role == "Ibu Hamil":
        biodata_ok, biodata_message, _ = database.save_ibu_biodata(user_id, parsed["biodata"])
    else:
        biodata_ok, biodata_message, _ = database.save_ortu_and_balita_biodata(user_id, parsed["biodata"])

    if biodata_ok:
        return True, f"Pendaftaran berhasil. {biodata_message} Silakan masuk menggunakan nama terdaftar dan kata sandi."
    return False, f"Akun berhasil dibuat, tetapi biodata belum tersimpan: {biodata_message}"
