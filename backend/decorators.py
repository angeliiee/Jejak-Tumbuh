"""
Decorator autentikasi dan hak akses berbasis peran (RBAC).
"""
from functools import wraps
from typing import List
from flask import flash, redirect, session, url_for


def role_home_endpoint(role: str) -> str:
    """Mengembalikan endpoint dashboard sesuai peran pengguna."""
    if role == "Kader":
        return "kader.kader_dashboard"
    if role == "Orang Tua Balita":
        return "peserta.ortu_dashboard"
    if role == "Ibu Hamil":
        return "peserta.ibu_dashboard"
    return "auth.landing"


def login_required(f):
    """Memastikan pengguna sudah masuk ke sesi aktif."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan masuk terlebih dahulu untuk mengakses halaman ini.", "danger")
            return redirect(url_for("auth.landing"))
        return f(*args, **kwargs)

    return decorated_function


def role_required(allowed_roles: List[str]):
    """Membatasi akses route hanya untuk peran tertentu."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Silakan masuk terlebih dahulu.", "danger")
                return redirect(url_for("auth.landing"))
            role = session.get("user_role")
            if role not in allowed_roles:
                flash(
                    f"Akses ditolak. Halaman ini khusus untuk {', '.join(allowed_roles)}.",
                    "danger",
                )
                return redirect(url_for(role_home_endpoint(role)))
            return f(*args, **kwargs)

        return decorated_function

    return decorator
