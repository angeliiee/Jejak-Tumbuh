<p align="center">
  <img src="https://raw.githubusercontent.com/adindaadeliafutri6-gif/jejak-tumbuh/main/jejak%20tumbuh%20(2).jpeg" alt="Logo JEJAK TUMBUH" width="220"/>
</p>

<h1 align="center">JEJAK TUMBUH</h1>
<h3 align="center">Aplikasi Web Posyandu Digital</h3>

<p align="center">
  Pencatatan tumbuh kembang balita berstandar WHO dan skrining risiko ibu hamil berstandar Kemenkes RI
</p>

---

## Daftar Isi

1. [Tentang Proyek](#1-tentang-proyek)
2. [Link Web](#2-link-web)
3. [Pengembang](#3-pengembang)
4. [Informasi Akademik](#4-informasi-akademik)
5. [Fitur Utama](#5-fitur-utama)
6. [Teknologi](#6-teknologi)
7. [Struktur Proyek](#7-struktur-proyek)
8. [Instalasi dan Konfigurasi](#8-instalasi-dan-konfigurasi)
9. [Panduan Penggunaan](#9-panduan-penggunaan)
10. [Akun Demo](#10-akun-demo)
11. [Pengujian](#11-pengujian)
12. [Pemecahan Masalah](#12-pemecahan-masalah)

---

## 1. Tentang Proyek

JEJAK TUMBUH merupakan platform Posyandu Digital yang membantu kader dalam mencatat pemeriksaan balita dan ibu hamil, serta membantu orang tua dan ibu hamil memantau kondisi kesehatan secara mandiri. Sistem ini menyediakan kalkulasi status gizi berdasarkan standar antropometri WHO, skrining risiko maternal berdasarkan ketentuan Kemenkes RI, kalender kunjungan, pusat edukasi, serta ekspor laporan resmi dalam format PDF dan Excel.

Aplikasi ini dikembangkan sebagai proyek akhir mata kuliah pada Program Studi Sains Data dengan tema antarmuka Cream Mocha.

---

## 2. Link Web

Link Web JEJAK TUMBUH: 

---

## 3. Pengembang

| No | Nama | NIM |
|:---:|---|:---:|
| 1 | Adinda Adelia Futri | 52250055 |
| 2 | Angelica Florentina | 52250064 |
| 3 | Kayla Aprilia | 52250057 |
| 4 | Adinda Maiza Isfahani | — |
| 5 | Naifah Edri Arta | — |

---

## 4. Informasi Akademik

| Keterangan | Detail |
|---|---|
| Dosen Pengampu | Dr. Andi Pujo Rahadi, S.T., M.Sc. |
| Institusi | Institut Teknologi Sains Bandung |
| Program Studi | Sains Data |
| Fakultas | Fakultas Teknik dan Desain (FTD) |

---

## 5. Fitur Utama

1. **Antarmuka Cream Mocha.** Palet warna seragam pada versi Flask maupun Streamlit.
2. **Sidebar Interaktif.** Menu tampil ringkas saat tidak aktif dan melebar saat disorot kursor. Menu menyesuaikan peran pengguna dan responsif pada perangkat seluler.
3. **Landing Page Tiga Tahap.** Pengenalan aplikasi, tata cara penggunaan, serta autentikasi dengan akun demo satu klik.
4. **Pemeriksaan Balita.** Input berat badan, tinggi badan, lingkar kepala, vitamin A, dan imunisasi, dengan kalkulasi z-score WHO (BB/U dan TB/U) serta klasifikasi status gizi otomatis (Normal, Gizi Kurang, Stunting, Gizi Lebih).
5. **Pemeriksaan Ibu Hamil.** Input usia kehamilan, berat badan, LILA, tekanan darah, Hb, TFU, DJJ, dan tablet Fe, dengan skrining KEK, anemia, dan hipertensi sesuai ketentuan Kemenkes RI.
6. **Laporan dan Ekspor.** Rekapitulasi bulanan dengan filter periode, ekspor Excel (.xlsx) multi-sheet, dan PDF resmi dengan kop surat serta lembar pengesahan.
7. **Dashboard Orang Tua dan Ibu Hamil.** Kurva pertumbuhan KMS digital, riwayat penimbangan, buku KIA digital, kalender kunjungan, serta panduan MP-ASI dan tanda bahaya kehamilan.

---

## 6. Teknologi

| Kategori | Teknologi |
|---|---|
| Backend | Python, Flask (Blueprints) |
| Antarmuka alternatif | Streamlit |
| Basis data | Supabase (PostgreSQL) dengan Row Level Security |
| Visualisasi | Plotly |
| Pengolahan data | Pandas, NumPy |
| Ekspor dokumen | openpyxl (Excel), ReportLab (PDF) |
| Frontend | HTML, CSS, JavaScript, Jinja2 |

---

## 7. Struktur Proyek

```text
JEJAK_TUMBUH/
├── app.py                     # Application factory Flask dan entry point utama
├── run.py                     # Launcher aplikasi Flask
├── config.py                  # Konfigurasi aplikasi dan environment variables
├── app_streamlit.py           # Entry point Streamlit (alternatif)
├── requirements.txt           # Daftar dependensi Python
├── .env.example               # Template konfigurasi (tanpa kredensial asli)
├── backend/
│   ├── decorators.py          # @login_required dan @role_required (RBAC)
│   └── routes/
│       ├── auth_routes.py     # Landing, login, registrasi, logout, panduan
│       ├── kader_routes.py    # Dashboard kader, peserta, pemeriksaan, laporan, edukasi
│       ├── peserta_routes.py  # Dashboard orang tua balita dan ibu hamil
│       └── shared_routes.py   # Ekspor PDF/Excel, pusat edukasi, kalender kegiatan
├── database/
│   ├── connection.py          # Koneksi Supabase PostgreSQL dan fallback CSV lokal
│   ├── schema.sql             # Skema tabel, trigger, kebijakan RLS
│   ├── users.py               # Autentikasi dan profil pengguna
│   ├── peserta.py             # CRUD peserta dan biodata
│   ├── pemeriksaan.py         # Pencatatan dan riwayat pemeriksaan
│   ├── edukasi.py             # Materi edukasi
│   └── laporan.py             # Arsip dan status penyerahan laporan
├── services/
│   ├── auth_service.py        # Validasi pendaftaran mandiri
│   ├── dashboard_service.py   # Agregasi metrik dan data grafik
│   ├── export_utils.py        # Generator PDF (ReportLab) dan Excel (openpyxl)
│   ├── gizi.py                # Kalkulasi z-score WHO dan risiko maternal
│   └── report_service.py      # Rekapitulasi periode dan penanganan error
├── frontend/
│   ├── components/            # Komponen ilustrasi
│   ├── static/                # CSS (cream_mocha, landing, sidebar) dan JavaScript
│   └── templates/             # Template Jinja2 seluruh halaman
├── data/                      # Data CSV contoh untuk mode lokal
├── tests/                     # Pengujian unit, integrasi, dan regresi
└── tools/                     # Utilitas diagnosa koneksi dan seed database
```

---

## 8. Instalasi dan Konfigurasi

### 8.1 Prasyarat

- Python 3.10 hingga 3.12
- Akun Supabase (opsional, untuk mode database daring)
- Git

### 8.2 Langkah Instalasi

1. Masuk ke folder proyek.

   ```bash
   cd JEJAK_TUMBUH
   ```

2. Buat dan aktifkan lingkungan virtual.

   ```bash
   python -m venv .venv

   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1

   # macOS / Linux
   source .venv/bin/activate
   ```

3. Pasang seluruh dependensi.

   ```bash
   pip install -r requirements.txt
   ```

4. Salin berkas konfigurasi dan isi kredensial.

   ```bash
   # Windows
   copy .env.example .env

   # macOS / Linux
   cp .env.example .env
   ```

   Isi berkas `.env` sebagai berikut.

   ```env
   SUPABASE_URL="https://project-ref.supabase.co"
   SUPABASE_KEY="publishable-or-anon-key"
   SECRET_KEY="acak-minimal-32-karakter"
   ```

   Catatan keamanan: gunakan anon atau publishable key, bukan service_role key. Berkas `.env` tidak boleh dimasukkan ke repositori Git. Berkas ini sudah tercantum dalam `.gitignore`.

5. Siapkan skema database Supabase (dilewati jika menggunakan mode CSV lokal).

   - Buka Supabase Dashboard, lalu pilih SQL Editor.
   - Salin seluruh isi `database/schema.sql` dan jalankan.
   - Skrip ini membuat tabel `users`, `orang_tua`, `peserta`, `pemeriksaan_balita`, `pemeriksaan_ibu_hamil`, `laporan`, dan `edukasi`, beserta fungsi `is_current_user_kader()`, kebijakan RLS, dan perintah pemuatan ulang skema.

   Verifikasi koneksi dengan perintah berikut.

   ```bash
   python tools/cek_koneksi_supabase.py
   ```

   Untuk mengisi data awal ke database yang masih kosong, jalankan perintah berikut.

   ```bash
   python tools/seed_supabase.py
   ```

6. Jalankan aplikasi.

   ```bash
   python run.py
   ```

   Alternatif: `python app.py`. Buka `http://127.0.0.1:5000` pada peramban.

---

## 9. Panduan Penggunaan

Aplikasi memiliki tiga peran pengguna. Setiap peran memiliki menu dan hak akses yang berbeda.

### 9.1 Kader Posyandu

Kader adalah pengelola data posyandu. Akun kader dibuat oleh pengelola dan tidak dapat didaftarkan secara mandiri.

| Menu | Alamat | Fungsi |
|---|---|---|
| Dashboard Posyandu | `/kader/dashboard` | Meninjau jumlah peserta, jumlah pemeriksaan, kasus stunting dan risiko tinggi, serta empat grafik interaktif. Data dapat difilter berdasarkan bulan dan tahun. |
| Data Peserta | `/kader/peserta` | Memfilter peserta (Semua, Balita, Ibu Hamil), mencari berdasarkan nama atau ID, menambah peserta baru, mengubah biodata, dan menghapus peserta. |
| Pemeriksaan Balita | `/kader/pemeriksaan-balita` | Memilih balita, memasukkan berat dan tinggi badan, meninjau pratinjau z-score BB/U dan TB/U secara langsung, lalu menyimpan hasil. |
| Pemeriksaan Ibu Hamil | `/kader/pemeriksaan-ibu` | Memilih ibu hamil, mengisi usia kehamilan dan parameter klinis, meninjau hasil skrining KEK, anemia, dan hipertensi secara otomatis, lalu menyimpan hasil. |
| Laporan dan Ekspor | `/kader/laporan` | Memilih bulan dan tahun, meninjau ringkasan statistik, mengunduh Excel (tiga lembar dengan filter dan freeze panes) atau PDF resmi (kop surat, logo, tabel multi-halaman, dan lembar tanda tangan), serta mengarsipkan dan menyerahkan laporan ke Puskesmas. |
| Pusat Edukasi | `/edukasi` | Menambah, mengubah, dan menghapus artikel edukasi milik akun kader yang bersangkutan. |

### 9.2 Orang Tua Balita

1. Pilih Daftar untuk registrasi mandiri sebagai Orang Tua Balita, lalu isi biodata anak pertama. Alternatifnya, masuk menggunakan akun demo.
2. Pada Dashboard Tumbuh Kembang (`/ortu/dashboard`), pilih profil anak jika terdapat lebih dari satu anak.
3. Gunakan tombol Tambah Balita untuk mendaftarkan anak baru.
4. Pantau kurva pertumbuhan KMS standar WHO untuk berat dan tinggi badan.
5. Baca rekomendasi gizi yang disesuaikan dengan fase usia anak.
6. Tinjau riwayat penimbangan untuk melihat perkembangan dari waktu ke waktu.

### 9.3 Ibu Hamil

1. Pilih Daftar untuk registrasi mandiri sebagai Ibu Hamil, atau masuk menggunakan akun demo.
2. Buku KIA Digital (`/ibu/dashboard`) menampilkan usia kehamilan, perkiraan tanggal persalinan (HPL), tekanan darah, LILA, dan Hb.
3. Grafik riwayat ANC menampilkan garis ambang batas Kemenkes RI.
4. Riwayat kunjungan lengkap dapat dilihat pada bagian bawah dashboard.

### 9.4 Kalender Kegiatan dan Panduan

- **Kalender Kegiatan** (`/kegiatan`) menampilkan jadwal kunjungan berikutnya secara otomatis, berdasarkan data pemeriksaan yang tercatat dan sesuai hak akses pengguna.
- **Panduan** (`/panduan`) menampilkan langkah penggunaan sesuai peran yang sedang aktif.

---

## 10. Akun Demo

Akun berikut disediakan untuk keperluan pengujian dan penilaian. Pada halaman landing, pilih salah satu kartu peran untuk mengisi formulir secara otomatis dan langsung masuk ke dashboard.

| Peran | Username | Password | Cakupan Akses |
|---|---|---|---|
| Kader Posyandu | kader1 | kader123 | Dashboard posyandu, entri pemeriksaan, manajemen peserta, ekspor laporan |
| Orang Tua Balita | ort001 | demo123 | Dashboard tumbuh kembang, kurva KMS, riwayat penimbangan, edukasi MP-ASI |
| Ibu Hamil | ibu001 | demo123 | Dashboard kehamilan, buku KIA digital, riwayat ANC, tips kehamilan |

---

## 11. Pengujian

Jalankan seluruh perintah dari folder `JEJAK_TUMBUH` dengan mode UTF-8.

```bash
python -X utf8 -m unittest tests.test_requested_fixes -v
python -X utf8 tests/test_web_app.py
python -X utf8 tests/test_suite.py
```

Pengujian mencakup route, autentikasi, formulir pemeriksaan, serta ekspor PDF dan Excel menggunakan fixture terisolasi. Pengujian ini belum memverifikasi kredensial Supabase produksi, kebijakan RLS, maupun tampilan pada peramban dan perangkat nyata.

---

## 12. Pemecahan Masalah

| Gejala | Penyebab Umum | Solusi |
|---|---|---|
| Error `PGRST205` (tabel tidak ditemukan pada schema cache) | Skema database belum dijalankan | Jalankan `database/schema.sql` pada SQL Editor Supabase, lalu periksa dengan `tools/cek_koneksi_supabase.py` |
| Ekspor laporan menampilkan error | Koneksi Supabase gagal atau tabel belum tersedia | Ekspor tidak menggunakan CSV lokal sebagai pengganti. Perbaiki koneksi terlebih dahulu. |
| Tampilan landing tidak sesuai di perangkat seluler | Cache peramban | Muat ulang halaman dengan Ctrl+F5 |

---

<p align="center">
  Sains Data · Institut Teknologi Sains Bandung · 2026
</p>
