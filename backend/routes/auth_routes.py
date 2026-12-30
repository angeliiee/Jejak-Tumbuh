"""
Blueprint Autentikasi, Landing Page, dan Panduan Umum.
"""
import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from backend.decorators import role_home_endpoint
import database
from frontend.components.posyandu_animation import get_posyandu_animation_svg
from services.auth_service import register_participant_account

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
@auth_bp.route("/landing")
def landing():
    """Halaman Landing Page & Autentikasi."""
    if "user_id" in session:
        return redirect(url_for(role_home_endpoint(session.get("user_role", ""))))
    return render_template(
        "landing.html",
        posyandu_art=get_posyandu_animation_svg(is_dark=False, focus_characters=True),
    )


@auth_bp.route("/index")
def index():
    return redirect(url_for("auth.landing"))


@auth_bp.route("/login", methods=["POST"])
def login():
    """Proses login pengguna (termasuk 1-klik akun demo)."""
    target = request.form.get("nama", request.form.get("username_or_email", "")).strip()
    password = request.form.get("password", "")

    if not target or not password:
        flash("Nama terdaftar dan kata sandi wajib diisi.", "danger")
        return redirect(url_for("auth.landing"))

    sukses, pesan, user_prof = database.sign_in_user(target, password)

    if sukses and user_prof:
        session.clear()
        session["user_id"] = str(user_prof.get("id") or user_prof.get("username") or target)
        session["user_username"] = user_prof.get("username") or (target if "@" not in target else "")
        session["user_name"] = user_prof.get("nama") or target
        session["user_role"] = user_prof.get("role") or "Kader"
        session["user_email"] = user_prof.get("email") or ""
        session["id_peserta"] = user_prof.get("id_peserta") or ""
        session["no_wa_norm"] = user_prof.get("no_wa_norm") or user_prof.get("nomor_wa") or ""
        session["nama_ortu"] = user_prof.get("nama_ortu") or ""

        flash(
            f"Selamat datang, {session['user_name']}! Berhasil masuk sebagai {session['user_role']}.",
            "success",
        )
        return redirect(url_for(role_home_endpoint(session["user_role"])))

    flash(pesan or "Login gagal. Periksa kembali nama dan kata sandi Anda.", "danger")
    return redirect(url_for("auth.landing"))


@auth_bp.route("/register", methods=["POST"])
def register():
    """Proses pendaftaran akun pengguna baru mandiri."""
    email = request.form.get("email", "").strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        flash("Email aktif wajib diisi dengan format yang valid.", "danger")
        return redirect(url_for("auth.landing"))
    sukses, pesan = register_participant_account(request.form)
    flash(pesan, "success" if sukses else "danger")
    return redirect(url_for("auth.landing"))


@auth_bp.route("/logout")
def logout():
    """Keluar dari sesi aplikasi."""
    database.sign_out_user()
    session.clear()
    flash("Anda telah berhasil keluar dari sistem.", "success")
    return redirect(url_for("auth.landing"))


@auth_bp.route("/panduan")
def panduan_view():
    """Panduan penggunaan aplikasi untuk pengguna masuk maupun pengunjung."""
    return render_template("panduan.html", active_page="panduan")
