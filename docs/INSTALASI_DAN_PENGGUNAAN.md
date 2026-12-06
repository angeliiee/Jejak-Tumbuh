# Dokumentasi Instalasi dan Penggunaan — JEJAK TUMBUH (Posyandu Digital)

## 1. Gambaran Umum

**JEJAK TUMBUH** adalah platform web **Posyandu Digital** bertema *Cream Mocha* untuk pencatatan kesehatan balita (standar antropometri **WHO**) dan pemantauan ibu hamil (skrining risiko maternal **Kemenkes RI**), lengkap dengan kalender kunjungan, pusat edukasi, serta ekspor laporan resmi **PDF** dan **Excel (.xlsx)**.

- **Entry point utama (Web App)**: `app.py` / `run.py` (Flask + Blueprints)
- **Entry point alternatif**: `app_streamlit.py` (Streamlit, dipertahankan terpisah)

---

## 2. Struktur Direktori Utama

```text
JEJAK_TUMBUH/
├── app.py                     # Application Factory Flask & entry point utama
├── run.py                     # Launcher praktis aplikasi Flask
├── config.py                  # Konfigurasi aplikasi & environment variables
├── requirements.txt           # Daftar dependensi Python
├── .env.example               # Template konfigurasi kredensial (tanpa secret asli)
├── backend/
│   ├── decorators.py          # @login_required & @role_required (RBAC)
│   └── routes/
│       ├── auth_routes.py     # Landing, login, registrasi, logout, panduan
│       ├── kader_routes.py    # Dashboard kader, CRUD peserta, pemeriksaan, laporan, edukasi
│       ├── peserta_routes.py  # Dashboard Orang Tua Balita & Ibu Hamil
│       └── shared_routes.py   # Ekspor PDF/Excel, pusat edukasi, kalender kegiatan
├── database/
│   ├── connection.py          # Koneksi Supabase PostgreSQL + fallback CSV lokal
│   ├── schema.sql             # Skema tabel, trigger, RLS policies, & reload schema
│   ├── users.py               # Supabase Auth & profil pengguna
│   ├── peserta.py             # CRUD peserta & onboarding biodata
│   ├── pemeriksaan.py         # Pencatatan & riwayat pemeriksaan balita/ibu hamil
│   ├── edukasi.py             # Materi edukasi & saran pertumbuhan
│   └── laporan.py             # Arsip & status penyerahan laporan Puskesmas
├── services/
│   ├── auth_service.py        # Validasi pendaftaran mandiri
│   ├── dashboard_service.py   # Agregasi metrik & payload grafik
│   ├── export_utils.py        # Generator PDF (ReportLab) & Excel (OpenPyXL)
│   ├── gizi.py                # Kalkulasi Z-score WHO & risiko maternal Kemenkes RI
│   └── report_service.py      # Rekapitulasi periode & penanganan error Supabase
├── frontend/
│   ├── components/            # Ilustrasi SVG Posyandu 4 karakter
│   ├── static/                # CSS (cream_mocha, landing, sidebar) & JS
│   └── templates/             # Template Jinja2 seluruh halaman
├── tests/                     # Unit, integration, & regression test suite
├── tools/                     # Utilitas diagnosa koneksi & seed Supabase
└── docs/                      # Dokumentasi sistem
```

---

## 3. Panduan Instalasi Lokal

1. **Masuk ke folder proyek**:
   ```bash
   cd JEJAK_TUMBUH
   ```

2. **Buat dan aktifkan virtual environment** (disarankan Python 3.10–3.12):
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Instal dependensi**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Konfigurasi Environment Variables**:
   Salin `.env.example` menjadi `.env`, lalu isi kredensial proyek Anda:
   ```env
   SUPABASE_URL="https://project-ref.supabase.co"
   SUPABASE_KEY="publishable-or-anon-key"
   SECRET_KEY="acak-minimal-32-karakter"
   ```
   > **Catatan Keamanan**: Jangan pernah memasukkan `service_role` key atau file `.env` ke dalam repository Git.

5. **Siapkan Skema Database Supabase (Mengatasi Error `PGRST205`)**:
   Jika muncul pesan `PGRST205 (Could not find the table ... in the schema cache)`:
   - Buka **Supabase Dashboard** &rarr; **SQL Editor**.
   - Salin seluruh isi file `database/schema.sql` dan jalankan (*Run*).
   - Skrip ini otomatis membuat seluruh tabel (`users`, `orang_tua`, `peserta`, `pemeriksaan_balita`, `pemeriksaan_ibu_hamil`, `laporan`, `edukasi`), fungsi `is_current_user_kader()`, RLS policy, serta menjalankan `NOTIFY pgrst, 'reload schema';`.
   - Verifikasi koneksi dengan:
     ```bash
     python tools/cek_koneksi_supabase.py
     ```
   - Jika database masih kosong dan ingin mengisi data awal:
     ```bash
     python tools/seed_supabase.py
     ```

6. **Jalankan Aplikasi**:
   ```bash
   python run.py
   ```
   Buka browser di `http://127.0.0.1:5000`.

---

## 4. Panduan Penggunaan Berdasarkan Peran

### A. Kader Posyandu
- **Login**: Masuk dengan akun kader (`kader1` / `kader123` pada mode lokal/demo) atau klik kartu demo di landing page.
- **Dashboard Posyandu**: Tinjau jumlah peserta, pemeriksaan, kasus stunting/risiko tinggi, filter bulan/tahun, serta 4 grafik interaktif.
- **Data Peserta (`/kader/peserta`)**: Filter peserta (`Semua` / `Balita` / `Ibu Hamil`), cari nama/ID, tambah peserta baru, ubah biodata (`Edit`), atau hapus peserta.
- **Pemeriksaan Balita (`/kader/pemeriksaan-balita`)**: Pilih balita, masukkan berat & tinggi badan, lihat pratinjau Z-Score BB/U dan TB/U real-time, lalu simpan.
- **Pemeriksaan Ibu Hamil (`/kader/pemeriksaan-ibu`)**: Pilih ibu hamil, isi usia kehamilan, BB, LILA, tekanan darah, Hb, TFU, DJJ, dan tablet Fe; lihat skrining KEK/anemia/hipertensi otomatis, lalu simpan.
- **Laporan & Ekspor (`/kader/laporan`)**: Pilih bulan & tahun, tinjau ringkasan statistik, unduh **Ekspor Excel (.xlsx)** (3 sheet terformat dengan filter & freeze panes) atau **Export PDF Resmi** (kop surat, logo, tabel multi-halaman, dan lembar tanda tangan), serta arsipkan/serahkan laporan ke Puskesmas.
- **Pusat Edukasi (`/edukasi`)**: Tambah, edit, dan hapus artikel edukasi milik akun kader tersebut.

### B. Orang Tua Balita
- **Registrasi / Login**: Daftar mandiri sebagai `Orang Tua Balita` dengan biodata anak pertama, atau masuk dengan akun `ort001` / `demo123`.
- **Dashboard Tumbuh Kembang (`/ortu/dashboard`)**: Pilih profil anak (jika lebih dari satu), tambah anak baru (`+ Tambah Balita`), pantau kurva pertumbuhan KMS standar WHO (berat & tinggi badan), baca rekomendasi gizi sesuai fase usia, dan lihat riwayat penimbangan.

### C. Ibu Hamil
- **Registrasi / Login**: Daftar mandiri sebagai `Ibu Hamil`, atau masuk dengan akun `ibu001` / `demo123`.
- **Buku KIA Digital (`/ibu/dashboard`)**: Pantau usia kehamilan, HPL, tekanan darah, LILA, Hb, grafik riwayat ANC beserta garis ambang batas Kemenkes RI, dan riwayat kunjungan lengkap.

### D. Kalender Kegiatan & Panduan
- **Kalender (`/kegiatan`)**: Menampilkan jadwal kunjungan berikutnya secara otomatis dari pemeriksaan yang tercatat sesuai hak akses pengguna.
- **Panduan (`/panduan`)**: Panduan langkah demi langkah sesuai peran aktif.

---

## 5. Menjalankan Pengujian Otomatis

```bash
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
python -X utf8 tests/test_suite.py
```
