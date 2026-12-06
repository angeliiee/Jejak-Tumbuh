# 🌸 JEJAK TUMBUH — Posyandu Digital (v5.0 PRO)

Aplikasi Web Healthcare Modern **Posyandu Digital** dengan standar pertumbuhan antropometri **WHO** dan scoring risiko maternal **Kementerian Kesehatan RI**.
Mengusung tema elegan **Cream Mocha** dan arsitektur UI/UX interaktif terinspirasi dari [AutoEDA](https://github.com/cahayasemidang-max/AutoEDA).

---

## ✨ Fitur & Keunggulan Utama

### 1. 🎨 Desain Elegan Bertema Cream Mocha
Menggunakan palet warna hangat, bersih, dan profesional:
- **Cream**: `#F5EFE6` (Latar belakang utama)
- **Beige**: `#E8DCCB` (Aksen sekunder & kartu lembut)
- **Light Mocha**: `#C8B6A6` (Border & pembatas)
- **Mocha**: `#A68A76` (Warna primer & tombol interaktif)
- **Dark Brown**: `#46372E` (Warna tipografi kontras tinggi)
- **White**: `#FFFFFF` (Surface kartu form & tabel)

### 2. 📱 Sidebar Interaktif AutoEDA (Hover Expand & Collapse)
- **Compact View (68px)**: Saat kursor tidak diarahkan ke sidebar, menu tampil ringkas hanya berupa ikon dan dilengkapi **tooltip mengambang** (*data-tip*).
- **Expanded View (260px)**: Saat kursor diarahkan ke sidebar (*hover*), sidebar melebar secara mulus dengan transisi halus dan menampilkan label teks menu serta detail profil pengguna.
- **Role-Based Access Control**: Menu navigasi otomatis beradaptasi sesuai peran pengguna yang sedang aktif (Kader, Orang Tua Balita, Ibu Hamil).
- **Mobile Friendly**: Responsif di perangkat seluler dengan tombol hamburger toggle.

### 3. 🚀 Landing Page & Onboarding 3-Tahap
- **Halaman 1 – Welcome**: Logo resmi JEJAK TUMBUH, salam selamat datang, ringkasan nilai guna aplikasi, ilustrasi visual Posyandu, dan tombol *Next*.
- **Halaman 2 – Tata Cara Penggunaan & Tiga Aktor**: Penjelasan alur kerja bertahap, pengenalan 3 aktor (Kader, Orang Tua Balita, Ibu Hamil), fitur utama antropometri & KIA, serta tombol *Prev* dan *Next*.
- **Halaman 3 – Autentikasi & Akun Demo Dosen**:
  - Tab masuk (Login) dan tab registrasi pengguna baru.
  - **Tombol 1-Klik Masuk Akun Demo** agar dosen penguji dapat langsung mencoba tanpa mengetik manual.

### 4. 🩺 Pencatatan Pemeriksaan & Kalkulasi Otomatis
- **Pemeriksaan Balita**: Input BB, TB, LK, Vitamin A, dan Imunisasi dilengkapi **Live Preview Kalkulasi Z-Score WHO** (BB/U, TB/U) dan klasifikasi otomatis status gizi (Normal, Gizi Kurang, Stunting, Gizi Lebih).
- **Pemeriksaan Ibu Hamil**: Input usia kehamilan, LILA, tekanan darah sistol/diastol, Hb, TFU, DJJ, dan tablet Fe dilengkapi **Live Preview Skrining Risiko Maternal Kemenkes** (Deteksi KEK, anemia gestasional, hipertensi, dan penentuan risiko tinggi).

### 5. 📊 Laporan Rekapitulasi & Ekspor Dokumen Resmi
- Ringkasan agregat bulanan dengan filter periode (Bulan & Tahun).
- **Ekspor Excel (.xlsx)**: Berkas spreadsheet multi-sheet rapi (Ringkasan Laporan, Detail Balita, Detail Ibu Hamil).
- **Ekspor PDF Resmi**: Dokumen siap cetak dengan Kop Surat resmi Posyandu, ringkasan indikator, daftar kasus rujukan, dan lembar pengesahan tanda tangan bidan/kader.

### 6. 👶 Dashboard Orang Tua & 🤰 Ibu Hamil
- **Orang Tua Balita**: Biodata anak, status gizi terakhir, grafik interaktif kurva pertumbuhan WHO / KMS Digital (Plotly), riwayat penimbangan, dan panduan MP-ASI.
- **Ibu Hamil**: Usia kehamilan, taksiran persalinan (HPL), buku KIA digital, grafik rekam medis, dan tanda bahaya kehamilan.

---

## 👥 Akun Demo untuk Dosen / Penguji

Aplikasi telah dilengkapi data dummy realistis (150 peserta, 144 akun) yang siap didemonstrasikan:

| Peran (Aktor) | Username / Email | Password | Hak Akses |
|---|---|---|---|
| 🩺 **Kader Posyandu** | `kader1` | `kader123` | Full akses: Dashboard Posyandu, Entri Pemeriksaan Balita & Ibu Hamil, Manajemen Peserta, Arsip & Ekspor Laporan Excel/PDF |
| 👶 **Orang Tua Balita** | `ort001` | `demo123` | Dashboard Tumbuh Kembang, Grafik Kurva KMS & Z-Score WHO, Riwayat Penimbangan, Edukasi MP-ASI |
| 🤰 **Ibu Hamil** | `ibu001` | `demo123` | Dashboard Kehamilan, Buku KIA Digital, Riwayat Kunjungan ANC, Tips Kehamilan Sehat |

*(Catatan: Pada halaman 3 Landing Page, Anda cukup mengklik kartu salah satu aktor untuk otomatis mengisi form dan masuk ke dashboard).*

---

## 🚀 Cara Menjalankan Aplikasi Secara Lokal

1. **Buka Terminal / PowerShell di folder `JEJAK_TUMBUH`**:
   ```bash
   cd JEJAK_TUMBUH
   ```

2. **Siapkan lingkungan dan konfigurasi**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
   Isi `SUPABASE_URL`, `SUPABASE_KEY`, dan `SECRET_KEY` di `.env`. Gunakan anon/publishable key, jangan gunakan `service_role`. Tanpa kredensial Supabase, aplikasi berjalan menggunakan penyimpanan CSV lokal yang tersedia.

3. **Jalankan aplikasi Flask**:
   ```bash
   python run.py
   ```
   Alternatif:
   ```bash
   python app.py
   ```

4. **Buka di Browser**:
   Akses alamat lokal:
   ```text
   http://127.0.0.1:5000
   ```

---

## 🧪 Menjalankan Pengujian Otomatis

Jalankan dari folder `JEJAK_TUMBUH` menggunakan Python dengan UTF-8:

```bash
python -X utf8 -m unittest tests.test_requested_fixes -v
python -X utf8 tests/test_web_app.py

python -X utf8 tests/test_suite.py
```

Suite web menguji route, autentikasi pada lapisan Flask, formulir pemeriksaan, serta PDF dan Excel menggunakan fixture terisolasi. Suite database menguji validasi dan perhitungan dengan mock. Pengujian ini tidak memverifikasi kredensial Supabase produksi, kebijakan RLS, atau tampilan pada browser/perangkat nyata.

## Struktur aplikasi

- `app.py`: aplikasi Flask dan route HTTP.
- `run.py`: launcher Flask.
- `app_streamlit.py`: entry point Streamlit terpisah.
- `database/`: koneksi Supabase dan akses data peserta, pemeriksaan, pengguna, edukasi, dan laporan.
- `services/`: kalkulasi gizi serta pembentukan file ekspor.
- `frontend/templates/`, `frontend/static/`: halaman, CSS, JavaScript, dan aset web.
- `tests/`: pengujian unit dan route.
- `tools/`: utilitas lokal untuk koneksi dan pengelolaan data.

## Pembaruan antarmuka dan registrasi

- Flask melayani halaman dari `frontend/templates` dan aset dari `frontend/static`.
- Registrasi mandiri hanya menerima peran Ibu Hamil dan Orang Tua Balita. Kader tetap dibuat oleh pengelola.
- Biodata registrasi meminta data sesuai peran. RT, RW, dan alamat lengkap disimpan bersama pada kolom alamat yang sudah tersedia; tidak ada tabel baru.
- Menu **Kalender & Panduan** membuka kalender jadwal kunjungan yang bersumber dari kolom `jadwal_berikutnya` pemeriksaan, serta halaman panduan sesuai peran.
- Notifikasi login dan logout tampil sebagai toast yang dapat diganti notifikasi terbaru dan menghilang otomatis setelah lima detik.
- Ilustrasi landing memakai aset SVG lokal; hanya lambaian dokter, gerak lembut ibu hamil, dan lompatan kecil balita yang dianimasikan. Latar tetap diam dan gerakan dihormati pada perangkat yang meminta reduced motion.
- Palet Cream Mocha digunakan oleh tema Flask dan Streamlit.

Supabase membaca `SUPABASE_URL` dan `SUPABASE_KEY` dari Streamlit secrets atau environment. Pastikan seluruh tabel pada `database/schema.sql` telah tersedia dan terlihat oleh Data API. Jika proyek Supabase dikonfigurasi tetapi koneksi atau tabel gagal, ekspor laporan menampilkan error dan tidak memakai CSV lokal sebagai pengganti. Tidak ada skema atau data Supabase yang diubah oleh pengujian ini.

## Status verifikasi perubahan

- Berhasil: `tests.test_requested_fixes` (21 tes), `tests/test_web_app.py` (6 tes), dan `tests/test_suite.py` (6 pemeriksaan).
- Berhasil: kompilasi sintaks Python untuk modul yang diubah.
- Belum diuji: Supabase langsung, aturan RLS, browser console, dan layout visual pada 360, 390, 768, 1024, serta 1440 piksel. Koneksi Supabase pada lingkungan kerja melaporkan tabel belum tersedia di schema cache (`PGRST205`), jadi integrasi nyata perlu diverifikasi setelah migrasi di proyek target.
