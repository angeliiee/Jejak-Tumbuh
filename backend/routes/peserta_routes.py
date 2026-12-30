"""
Blueprint Route Peserta: Dashboard Orang Tua Balita & Dashboard Ibu Hamil.
"""
from datetime import date, datetime
from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
import pandas as pd
import re

from backend.decorators import login_required, role_required
import database
from database.users import change_local_user_password, get_user_profile_by_identity, normalize_whatsapp
from services.dashboard_service import (
    build_ibu_chart_payload,
    build_kms_chart_payload,
    chart_number,
    df_to_clean_records,
)

peserta_bp = Blueprint("peserta", __name__)


@peserta_bp.route("/profile", methods=["GET", "POST"])
@login_required
@role_required(["Orang Tua Balita", "Ibu Hamil"])
def self_profile_api():
    """Baca/perbarui hanya biodata dan password akun peserta yang sedang login."""
    user_id = str(session.get("user_id", ""))
    role = str(session.get("user_role", ""))
    if request.method == "GET":
        profile = database.get_self_profile(user_id, role)
        if not profile:
            return jsonify({"success": False, "message": "Profil peserta akun ini belum tersedia."}), 404
        return jsonify({"success": True, "profile": profile})

    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action", "biodata"))
    if action == "password":
        old_password = str(payload.get("password_lama", ""))
        new_password = str(payload.get("password_baru", ""))
        confirmation = str(payload.get("konfirmasi_password", ""))
        if new_password != confirmation:
            return jsonify({"success": False, "message": "Konfirmasi password baru tidak cocok."}), 400
        success, message = database.change_user_password(user_id, old_password, new_password)
        return jsonify({"success": success, "message": message}), (200 if success else 400)

    if action != "biodata":
        return jsonify({"success": False, "message": "Permintaan profil tidak dikenal."}), 400
    values = {
        "nama": str(payload.get("nama", "")).strip(),
        "alamat_dusun": str(payload.get("alamat_dusun", "")).strip(),
        "alamat_lengkap": str(payload.get("alamat_lengkap", "")).strip(),
    }
    if role == "Orang Tua Balita":
        values.update({
            "id_peserta": str(payload.get("id_peserta", "")).strip(),
            "tanggal_lahir": str(payload.get("tanggal_lahir", "")).strip(),
        })
    else:
        values.update({
            "usia_ibu_tahun": payload.get("usia_ibu_tahun", ""),
            "tanggal_lahir": str(payload.get("tanggal_lahir", "")).strip(),
        })
    success, message = database.update_self_profile(user_id, role, values)
    if success:
        session["user_name"] = values["nama"]
        session["alamat_dusun"] = values["alamat_dusun"]
        if role == "Ibu Hamil":
            session["usia_ibu_tahun"] = values["usia_ibu_tahun"]
    profile = database.get_self_profile(user_id, role) if success else None
    return jsonify({"success": success, "message": message, "profile": profile}), (200 if success else 400)


@peserta_bp.route("/profile/kader", methods=["GET", "POST"])
@login_required
@role_required(["Kader"])
def kader_self_profile_api():
    """Baca/perbarui nama dan nomor WhatsApp akun Kader yang sedang login."""
    user_id = str(session.get("user_id", ""))
    username = str(session.get("user_username") or session.get("username") or user_id).strip()
    email = str(session.get("user_email", "")).strip()
    if not user_id and not username and not email:
        return jsonify({"success": False, "message": "Sesi login tidak ditemukan."}), 401

    account = get_user_profile_by_identity(user_id=user_id, username=username, email=email) or {}
    if account and str(account.get("role", "Kader")) != "Kader":
        account = {}
    is_demo_account = username.casefold() == "kader1" or user_id.casefold() == "kader1"
    profile_username = str(account.get("username") or username or (email.split("@", 1)[0] if email else "") or ("kader1" if is_demo_account else user_id))
    profile_email = str(account.get("email") or email or ("kader1@posyandu.id" if is_demo_account else ""))
    profile_name = str(account.get("nama") or session.get("user_name") or ("Kader Citra Wijaya" if is_demo_account else profile_username or "Kader Posyandu"))
    profile_phone = str(account.get("no_wa_norm") or account.get("nomor_wa") or session.get("no_wa_norm", "") or "62895325477877")
    identity_label = " · ".join(value for value in (profile_username, profile_email) if value)

    if request.method == "GET":
        return jsonify({"success": True, "profile": {
            "nama": profile_name,
            "username": profile_username,
            "email": profile_email,
            "identity_label": identity_label,
            "no_wa_norm": profile_phone,
        }})

    payload = request.get_json(silent=True) or {}
    name = str(payload.get("nama", "")).strip()
    phone_input = str(payload.get("nomor_wa", "")).strip()
    phone = normalize_whatsapp(phone_input)
    if not name or len(name) > 150:
        return jsonify({"success": False, "message": "Nama wajib diisi (maksimal 150 karakter)."}), 400
    if not phone or not re.fullmatch(r"[+\d\s().-]+", phone_input) or not (10 <= len(phone) <= 15):
        return jsonify({"success": False, "message": "Nomor WhatsApp tidak valid. Gunakan nomor aktif dengan 10–15 digit."}), 400

    old_password = str(payload.get("password_lama", ""))
    new_password = str(payload.get("password_baru", ""))
    confirmation = str(payload.get("konfirmasi_password", ""))
    password_values = (old_password, new_password, confirmation)
    password_change = any(password_values)
    if password_change and not all(password_values):
        return jsonify({"success": False, "message": "Isi password lama, password baru, dan konfirmasi password untuk mengganti password."}), 400
    if password_change and new_password != confirmation:
        return jsonify({"success": False, "message": "Konfirmasi password baru tidak cocok."}), 400
    if password_change and len(new_password) < 6:
        return jsonify({"success": False, "message": "Password baru minimal 6 karakter."}), 400

    profile_identity = str(account.get("id") or account.get("username") or account.get("email") or profile_username or user_id)
    success, message = database.update_user_profile(profile_identity, {
        "nama": name,
        "nomor_wa": phone,
        "no_wa_norm": phone,
    })
    if not success and is_demo_account:
        return jsonify({"success": False, "message": "Data akun demo Kader tidak dapat disimpan pada penyimpanan aktif."}), 400
    if not success:
        return jsonify({"success": False, "message": message}), 400

    if password_change:
        if account.get("__source") == "local":
            password_ok, password_message = change_local_user_password(
                profile_identity, profile_username, profile_email, old_password, new_password,
            )
        else:
            password_ok, password_message = database.change_user_password(profile_identity, old_password, new_password)
            if not password_ok and account.get("__source") == "session":
                password_ok, password_message = change_local_user_password(
                    profile_identity, profile_username, profile_email, old_password, new_password,
                )
        if not password_ok:
            return jsonify({"success": False, "message": password_message}), 400

    session["user_name"] = name
    session["user_username"] = profile_username
    session["user_email"] = profile_email
    session["no_wa_norm"] = phone
    return jsonify({"success": True, "message": "Profil Kader berhasil diperbarui.", "profile": {
        "nama": name,
        "username": profile_username,
        "email": profile_email,
        "identity_label": identity_label,
        "no_wa_norm": phone,
    }})


def _is_demo_ortu_account(account):
    """Cocokkan identitas akun demo bawaan secara eksplisit."""
    if str(session.get("user_role", "")).strip() != "Orang Tua Balita":
        return False
    username = str(account.get("username", "")).strip().casefold()
    participant_id = str(account.get("id_peserta") or session.get("id_peserta", "")).strip().upper()
    session_user = str(session.get("user_id", "")).strip().casefold()
    return username == "ort001" or (not username and (participant_id == "ORT001" or session_user == "ort001"))


def _demo_ortu_exam_history():
    """Riwayat fallback milik BLT001 untuk demo saat data pemeriksaan kosong."""
    return pd.DataFrame([
        {
            "id_peserta": "BLT001", "tanggal_pemeriksaan": "2026-06-30", "usia_bulan": 18.0,
            "berat_kg": 10.5, "tinggi_cm": 80.2, "z_bb_u": 0.2, "z_tb_u": 0.1,
            "status_gizi": "Normal", "jadwal_berikutnya": "2026-07-28", "imunisasi": "Lengkap sesuai usia",
        },
        {
            "id_peserta": "BLT001", "tanggal_pemeriksaan": "2026-08-28", "usia_bulan": 20.0,
            "berat_kg": 10.9, "tinggi_cm": 82.8, "z_bb_u": 0.1, "z_tb_u": 0.2,
            "status_gizi": "Normal", "jadwal_berikutnya": "2026-09-25", "imunisasi": "Lengkap sesuai usia",
        },
        {
            "id_peserta": "BLT001", "tanggal_pemeriksaan": "2026-10-25", "usia_bulan": 22.0,
            "berat_kg": 11.3, "tinggi_cm": 85.1, "z_bb_u": 0.2, "z_tb_u": 0.3,
            "status_gizi": "Normal", "jadwal_berikutnya": "2026-11-22", "imunisasi": "Lengkap sesuai usia",
        },
        {
            "id_peserta": "BLT001", "tanggal_pemeriksaan": "2026-12-20", "usia_bulan": 24.0,
            "berat_kg": 11.7, "tinggi_cm": 87.0, "z_bb_u": 0.3, "z_tb_u": 0.2,
            "status_gizi": "Normal", "jadwal_berikutnya": "2027-01-17", "imunisasi": "Lengkap sesuai usia",
        },
    ])


@peserta_bp.route("/ortu/dashboard")
@login_required
@role_required(["Orang Tua Balita"])
def ortu_dashboard():
    """Dashboard tumbuh kembang anak balita bagi orang tua."""
    user_id = session.get("user_id", "")
    selected_kid_id = request.args.get("anak", "").strip().upper()
    account = database.get_user_profile_by_id(str(user_id)) or {}
    parent_name = str(account.get("nama") or session.get("user_name") or "Orang Tua").strip()
    is_demo_ortu = _is_demo_ortu_account(account)

    if is_demo_ortu:
        demo_child = database.get_peserta_by_id("BLT001")
        if demo_child and str(demo_child.get("jenis_peserta", "")).strip() == "Balita" and str(demo_child.get("id_orang_tua", "")).strip().upper() == "ORT001":
            kids_df = pd.DataFrame([demo_child])
        else:
            kids_df = pd.DataFrame()
    else:
        kids_df = database.get_children_by_parent_user_id(user_id)
    if not kids_df.empty and "jenis_peserta" in kids_df.columns:
        kids_df = kids_df[kids_df["jenis_peserta"].astype(str).str.strip() == "Balita"]

    kids = df_to_clean_records(kids_df)

    current_kid = None
    latest_exam = {}
    exam_history = []
    chart_kms_data = None
    saran_pertumbuhan = None

    if kids:
        current_kid = next(
            (k for k in kids if str(k.get("id_peserta", "")).upper() == selected_kid_id),
            kids[0],
        )
        k_id = current_kid.get("id_peserta", "")
        hist_df = database.get_pemeriksaan_by_peserta(k_id)
        if is_demo_ortu and str(k_id).strip().upper() == "BLT001" and hist_df.empty:
            hist_df = _demo_ortu_exam_history()
        sex = current_kid.get("jenis_kelamin", "Perempuan")
        chart_kms_data, exam_history, latest_exam = build_kms_chart_payload(hist_df, sex)

        usia_saran = chart_number(latest_exam.get("usia_bulan")) or chart_number(current_kid.get("usia_bulan"))
        if usia_saran is not None:
            saran_pertumbuhan = database.get_saran_pertumbuhan(
                usia_bulan=usia_saran,
                status_gizi=str(latest_exam.get("status_gizi") or "Normal"),
                z_bb=chart_number(latest_exam.get("z_bb_u")) or 0.0,
                z_tb=chart_number(latest_exam.get("z_tb_u")) or 0.0,
            )

    return render_template(
        "dashboard_ortu.html",
        active_page="dashboard",
        parent_name=parent_name,
        parent_biodata={
            "nama_balita": account.get("nama_balita_daftar", ""),
            "tanggal_lahir": account.get("tanggal_lahir_balita", ""),
            "jenis_kelamin": account.get("jenis_kelamin_balita", ""),
            "dusun": account.get("alamat_dusun", ""),
        },
        kids=kids,
        current_kid=current_kid,
        latest_exam=latest_exam,
        exam_history=exam_history,
        chart_kms_data=chart_kms_data,
        saran_pertumbuhan=saran_pertumbuhan,
    )


@peserta_bp.route("/ortu/anak/tambah", methods=["POST"])
@login_required
@role_required(["Orang Tua Balita"])
def tambah_anak_ortu():
    """Menambahkan data balita baru di bawah akun Orang Tua yang sedang masuk."""
    user_id = str(session.get("user_id", ""))
    id_orang_tua = str(session.get("id_peserta", ""))
    nama_balita = request.form.get("nama_balita", "").strip()
    tanggal_lahir = request.form.get("tanggal_lahir", "").strip()
    jenis_kelamin = request.form.get("jenis_kelamin", "").strip()

    try:
        lahir = datetime.strptime(tanggal_lahir, "%Y-%m-%d").date()
    except ValueError:
        flash("Tanggal lahir balita tidak valid.", "danger")
        return redirect(url_for("peserta.ortu_dashboard"))

    if not nama_balita or lahir > date.today() or jenis_kelamin not in {"Laki-laki", "Perempuan"}:
        flash("Lengkapi nama balita, tanggal lahir, dan jenis kelamin dengan benar.", "danger")
        return redirect(url_for("peserta.ortu_dashboard"))

    usia_bulan = max(
        0.0,
        (date.today().year - lahir.year) * 12
        + date.today().month - lahir.month
        + (date.today().day - lahir.day) / 30.4375,
    )
    if usia_bulan > 60:
        flash("Usia balita maksimal 60 bulan (5 tahun).", "danger")
        return redirect(url_for("peserta.ortu_dashboard"))

    nama_ortu = str(session.get("nama_ortu") or session.get("user_name", "")).strip().casefold()
    kids_df = database.get_children_by_parent_user_id(user_id)
    dusun = "Melati"
    alamat = ""
    if not kids_df.empty:
        first = kids_df.iloc[0]
        dusun = str(first.get("alamat_dusun") or "Melati")
        alamat = str(first.get("alamat_lengkap") or "")
        if not id_orang_tua:
            id_orang_tua = str(first.get("id_orang_tua") or "")

    sukses, pesan, new_id = database.add_additional_child(
        user_id=user_id,
        id_orang_tua=id_orang_tua,
        data={
            "nama_balita": nama_balita,
            "tanggal_lahir": tanggal_lahir,
            "usia_bulan": round(usia_bulan, 1),
            "jenis_kelamin": jenis_kelamin,
            "nama_orang_tua": session.get("user_name", ""),
            "nama_ortu": nama_ortu,
            "no_wa_norm": session.get("no_wa_norm", ""),
            "alamat_dusun": dusun,
            "alamat_lengkap": alamat,
            "email": session.get("user_email", ""),
        },
    )
    flash(pesan, "success" if sukses else "danger")
    if sukses and new_id:
        return redirect(url_for("peserta.ortu_dashboard", anak=new_id))
    return redirect(url_for("peserta.ortu_dashboard"))


@peserta_bp.route("/ibu/dashboard")
@login_required
@role_required(["Ibu Hamil"])
def ibu_dashboard():
    """Dashboard kesehatan kehamilan & Buku KIA Digital."""
    user_id = session.get("user_id", "")
    id_peserta = session.get("id_peserta", "")

    ibu_data = database.get_peserta_by_user_id(user_id)
    if not ibu_data and id_peserta:
        ibu_data = database.get_peserta_by_id(id_peserta)

    latest_exam = {}
    exam_history = []
    chart_ibu_data = {"records": []}

    if ibu_data:
        i_id = ibu_data.get("id_peserta", "")
        hist_df = database.get_pemeriksaan_by_peserta(i_id)
        chart_ibu_data, exam_history, latest_exam = build_ibu_chart_payload(hist_df)

    return render_template(
        "dashboard_ibu.html",
        active_page="dashboard",
        ibu_data=ibu_data,
        latest_exam=latest_exam,
        exam_history=exam_history,
        chart_ibu_data=chart_ibu_data,
    )
