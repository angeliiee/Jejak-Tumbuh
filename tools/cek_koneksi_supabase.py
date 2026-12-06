"""
Diagnosa koneksi Supabase untuk JEJAK TUMBUH.
Jalankan dari folder posyandu-digital:
    python cek_koneksi_supabase.py
"""
import os, socket, sys, time
from pathlib import Path
from urllib.parse import urlparse

APP_DIR = Path(__file__).resolve().parent.parent
try:
    from dotenv import load_dotenv
    load_dotenv(APP_DIR / ".env")
except ImportError:
    pass

url = os.environ.get("SUPABASE_URL", "").strip()
key = os.environ.get("SUPABASE_KEY", "").strip()

if not url or not key:
    secrets = APP_DIR / ".streamlit" / "secrets.toml"
    if secrets.exists():
        for line in secrets.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                v = v.strip().strip('"').strip("'")
                if k.strip() == "SUPABASE_URL" and not url: url = v
                if k.strip() == "SUPABASE_KEY" and not key: key = v

print("[1] Kredensial")
print("    URL :", url or "(KOSONG)")
print("    KEY :", (key[:14] + "...") if key else "(KOSONG)")
if not url or not key or "your-project" in url:
    print("    -> Isi SUPABASE_URL dan SUPABASE_KEY di .env / secrets.toml"); sys.exit(1)

host = urlparse(url).hostname
print("[2] Jangkauan jaringan ke", host, "port 443")
for timeout in (2, 8):
    t0 = time.time()
    try:
        socket.create_connection((host, 443), timeout=timeout).close()
        print(f"    OK (timeout {timeout}s, {time.time()-t0:.2f}s)"); break
    except Exception as e:
        print(f"    GAGAL (timeout {timeout}s): {e}")
else:
    print("    -> Jaringan/firewall/DNS memblokir atau lambat. Coba jaringan lain (mis. hotspot HP).")
    sys.exit(1)

print("[3] Query ke Supabase")
try:
    from supabase import create_client
except ImportError:
    print("    -> Jalankan: pip install -r requirements.txt"); sys.exit(1)
try:
    client = create_client(url, key)
    for table in ["users", "peserta", "pemeriksaan_balita", "pemeriksaan_ibu_hamil", "laporan"]:
        try:
            client.table(table).select("*").limit(1).execute()
            print(f"    tabel {table:<22} OK")
        except Exception as e:
            print(f"    tabel {table:<22} ERROR: {str(e)[:160]}")
except Exception as e:
    print("    ERROR:", str(e)[:300])
    print("    -> Jika pesan berisi 'Invalid API key' periksa SUPABASE_KEY;")
    print("       jika 'does not exist'/PGRST205 jalankan database/schema.sql di SQL Editor;")
    print("       jika timeout, cek apakah project Supabase sedang paused di dashboard.")
