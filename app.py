"""
====================================================================
JEJAK TUMBUH — POSYANDU DIGITAL (v6.0)
Main Flask Application Entry Point (App Factory + Blueprints)
Cream Mocha Modern Minimalist Healthcare Platform
Integrated with WHO Anthropometry Z-Score & Kemenkes RI Maternal Screening
====================================================================
"""
import os
import sys
from datetime import date
from pathlib import Path

from flask import Flask

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from config import BULAN_INDONESIA, Config
import database  # noqa: E402
from backend.routes import register_blueprints  # noqa: E402
from services.export_utils import generate_excel_report, generate_pdf_report  # noqa: E402
from services.report_service import calculate_rekap_stats as _calculate_rekap_stats  # noqa: E402


def create_app() -> Flask:
    """Membuat dan mengonfigurasi instance aplikasi Flask JEJAK TUMBUH."""
    flask_app = Flask(
        __name__,
        template_folder=Config.TEMPLATE_FOLDER,
        static_folder=Config.STATIC_FOLDER,
    )
    flask_app.config.from_object(Config)
    print("DEBUG SECRET_KEY TERBACA:", bool(flask_app.config.get("SECRET_KEY")))

    @flask_app.context_processor
    def inject_global_vars():
        """Menyediakan variabel global ke seluruh template Jinja."""
        today = date.today()
        bulan_dict = dict(BULAN_INDONESIA)
        today_str = f"{today.day} {bulan_dict.get(today.month, '')} {today.year}"
        return {
            "today_str": today_str,
            "today_iso": today.isoformat(),
            "bulan_options": BULAN_INDONESIA,
            "tahun_options": Config.TAHUN_OPTIONS,
            "app_name": Config.APP_NAME,
            "app_tagline": Config.APP_TAGLINE,
            "posyandu_name": Config.POSYANDU_NAME,
        }

    register_blueprints(flask_app)
    return flask_app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print("=" * 60)
    print(f"JEJAK TUMBUH — POSYANDU DIGITAL v{Config.APP_VERSION}")
    print(f"Server aktif di: http://127.0.0.1:{port}")
    print("Demo Kader: kader1 / kader123")
    print("Demo Ortu : ort001 / demo123")
    print("Demo Ibu  : ibu001 / demo123")
    print("=" * 60)
    app.run(host="0.0.0.0", port=port, debug=Config.TEMPLATES_AUTO_RELOAD)
