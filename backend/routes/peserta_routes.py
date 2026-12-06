"""
Blueprint Route Peserta: Dashboard Orang Tua Balita & Dashboard Ibu Hamil.
"""
from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from backend.decorators import login_required, role_required
import database
from services.dashboard_service import (
    build_ibu_chart_payload,
    build_kms_chart_payload,
    chart_number,
    df_to_clean_records,
)

peserta_bp = Blueprint("peserta", __name__)


@peserta_bp.route("/ortu/dashboard")
@login_required
@role_required(["Orang Tua Balita"])
def ortu_dashboard():
    """Dashboard tumbuh kembang anak balita bagi orang tua."""
    user_id = session.get("user_id", "")
    id_peserta = session.get("id_peserta", "")
    selected_kid_id = request.args.get("anak", "").strip().upper()

    kids_df = database.get_children_by_parent_user_id(user_id)
    if kids_df.empty and id_peserta:
        all_p = database.get_all_peserta()
        if not all_p.empty and "id_orang_tua" in all_p.columns:
            mask = all_p["id_orang_tua"].astype(str).str.upper() == id_peserta.upper()
            if "jenis_peserta" in all_p.columns:
                mask = mask & (all_p["jenis_peserta"] == "Balita")
            kids_df = all_p[mask]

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
