import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret")

from app import create_app


class TestSearchableSelectIntegration(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_all_template_selects_use_form_select_class(self):
        template_dir = APP_DIR / "frontend" / "templates"
        for html_file in sorted(template_dir.glob("*.html")):
            content = html_file.read_text(encoding="utf-8")
            select_tags = re.findall(r"<select\b[^>]*>", content, flags=re.IGNORECASE)
            for tag in select_tags:
                self.assertIn(
                    "form-select",
                    tag,
                    f"Select tanpa class 'form-select' ditemukan di {html_file.name}: {tag}",
                )

    def test_static_assets_served_and_contain_searchable_dropdown_logic(self):
        with self.client.get("/static/js/searchable_select.js") as js_res:
            self.assertEqual(js_res.status_code, 200)
            js_text = js_res.get_data(as_text=True)
            self.assertIn("Nama peserta tidak ditemukan", js_text)
            self.assertIn("Pilihan tidak ditemukan", js_text)
            self.assertIn("select.form-select", js_text)
            self.assertIn("positionPortal", js_text)

        with self.client.get("/static/css/cream_mocha.css") as css_res:
            self.assertEqual(css_res.status_code, 200)
            css_text = css_res.get_data(as_text=True)
            self.assertIn(".ss-dropdown-panel", css_text)
            self.assertIn(".ss-native-select", css_text)
            self.assertIn("z-index: 2700", css_text)

    def test_landing_and_kader_pages_include_searchable_select_script(self):
        landing_res = self.client.get("/")
        self.assertEqual(landing_res.status_code, 200)
        self.assertIn("js/searchable_select.js", landing_res.get_data(as_text=True))

        with self.client.session_transaction() as sess:
            sess["user_id"] = "kader-1"
            sess["user_name"] = "Kader Test"
            sess["user_role"] = "Kader"

        for route in [
            "/kader/dashboard",
            "/kader/peserta",
            "/kader/pemeriksaan-balita",
            "/kader/pemeriksaan-ibu",
            "/kader/laporan",
            "/edukasi",
        ]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Route {route} gagal dimuat")
            self.assertIn(
                "js/searchable_select.js",
                res.get_data(as_text=True),
                f"Route {route} tidak memuat searchable_select.js",
            )


if __name__ == "__main__":
    unittest.main()
