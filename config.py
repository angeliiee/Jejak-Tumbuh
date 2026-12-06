"""
Konfigurasi Terpusat Aplikasi JEJAK TUMBUH — Posyandu Digital.
Seluruh kredensial dan pengaturan diambil dari environment variables (.env).
"""
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent

load_dotenv(APP_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

BULAN_INDONESIA = [
    (1, "Januari"), (2, "Februari"), (3, "Maret"), (4, "April"),
    (5, "Mei"), (6, "Juni"), (7, "Juli"), (8, "Agustus"),
    (9, "September"), (10, "Oktober"), (11, "November"), (12, "Desember"),
]


class Config:
    """Konfigurasi standar aplikasi Flask Jejak Tumbuh."""

    APP_NAME = "JEJAK TUMBUH"
    APP_TAGLINE = "Posyandu Digital Terintegrasi"
    APP_VERSION = "6.0"

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    TEMPLATES_AUTO_RELOAD = os.environ.get("FLASK_DEBUG", "0") == "1"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

    FRONTEND_DIR = APP_DIR / "frontend"
    TEMPLATE_FOLDER = str(FRONTEND_DIR / "templates")
    STATIC_FOLDER = str(FRONTEND_DIR / "static")

    # Identitas Posyandu untuk Kop Laporan Resmi (PDF & Excel)
    POSYANDU_NAME = os.environ.get("POSYANDU_NAME", "POSYANDU MAWAR — JEJAK TUMBUH")
    POSYANDU_INSTITUTION = os.environ.get(
        "POSYANDU_INSTITUTION",
        "PEMERINTAH KABUPATEN / KOTA — DINAS KESEHATAN",
    )
    POSYANDU_PUSKESMAS = os.environ.get("POSYANDU_PUSKESMAS", "Puskesmas Pembina Wilayah")
    POSYANDU_ALAMAT = os.environ.get(
        "POSYANDU_ALAMAT",
        "Sistem Integrasi Standar Pertumbuhan WHO & Pemantauan Maternal Kemenkes RI",
    )

    TAHUN_OPTIONS = [2024, 2025, 2026, 2027]
