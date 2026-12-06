"""
Modul Edukasi Kesehatan dan Rekomendasi Pertumbuhan Posyandu Digital
Menyediakan materi edukasi resmi berbasis pedoman Kemenkes RI / WHO
serta generator saran pertumbuhan terpersonalisasi untuk balita.
"""
from typing import Dict, Any, List, Optional, Tuple
import hashlib
import uuid

from .connection import get_supabase_client, is_connected


EDUKASI_ARTIKEL: List[Dict[str, Any]] = [
    {
        "id": "anc-10t",
        "icon": "🤰",
        "kategori": "Ibu Hamil",
        "judul": "Pemeriksaan Rutin Kehamilan (ANC 10T)",
        "ringkasan": "Pentingnya pemeriksaan minimal 6 kali selama kehamilan untuk memastikan ibu dan janin sehat optimal.",
        "poin_kunci": [
            "Pemeriksaan Trimester 1 (minimal 1x) oleh dokter untuk skrining awal risiko.",
            "Pemeriksaan Trimester 2 (minimal 2x) memantau tumbuh kembang janin & DJJ.",
            "Pemeriksaan Trimester 3 (minimal 3x) persiapan persalinan aman.",
            "Konsumsi rutin tablet tambah darah (minimal 90 tablet selama hamil) cegah anemia."
        ],
        "saran": "Pastikan membawa Buku KIA setiap kunjungan ke Posyandu atau Fasilitas Kesehatan.",
        "quiz": [
            {
                "q": "Berapa kali minimal pemeriksaan kehamilan (ANC) yang direkomendasikan selama masa hamil?",
                "opts": ["2 kali", "4 kali", "6 kali", "10 kali"],
                "ans": 2
            },
            {
                "q": "Berapa jumlah tablet tambah darah (TTD) yang harus dikonsumsi selama kehamilan?",
                "opts": ["30 tablet", "60 tablet", "90 tablet", "120 tablet"],
                "ans": 2
            },
            {
                "q": "Pemeriksaan ANC Trimester 1 paling tepat dilakukan oleh siapa untuk skrining awal?",
                "opts": ["Dukun beranak", "Dokter", "Apoteker", "Kader Posyandu"],
                "ans": 1
            },
            {
                "q": "Dokumen apa yang wajib dibawa setiap kunjungan ANC ke Posyandu?",
                "opts": ["KTP", "Kartu BPJS", "Buku KIA", "Akta Kelahiran"],
                "ans": 2
            }
        ]
    },
    {
        "id": "pantau-balita",
        "icon": "👶",
        "kategori": "Balita",
        "judul": "Pemantauan Tumbuh Kembang Setiap Bulan",
        "ringkasan": "Menimbang berat badan dan mengukur tinggi/panjang badan balita setiap bulan di Posyandu.",
        "poin_kunci": [
            "Timbangan naik (N) menunjukkan balita tumbuh sehat sesuai kurva KMS.",
            "Timbangan tidak naik (T) atau berada di bawah garis merah memerlukan evaluasi kader/bidan segera.",
            "Pengukuran lingkar kepala mendeteksi dini perkembangan volume otak.",
            "Pemberian Kapsul Vitamin A setiap bulan Februari dan Agustus."
        ],
        "saran": "Jangan lewatkan jadwal Posyandu bulanan untuk mendeteksi dini risiko gangguan pertumbuhan.",
        "quiz": []
    },
    {
        "id": "gizi-seimbang",
        "icon": "🥗",
        "kategori": "Gizi",
        "judul": "Pedoman Gizi Seimbang: Isi Piringku",
        "ringkasan": "Porsi makan seimbang untuk ibu hamil dan anak balita kaya protein hewani.",
        "poin_kunci": [
            "1/2 piring terdiri dari sayuran dan buah-buahan sumber vitamin dan mineral.",
            "1/2 piring lainnya dibagi antara makanan pokok (karbohidrat) dan lauk pauk (protein).",
            "Prioritaskan protein hewani (telur, ikan kembung, ayam, daging, hati) untuk cegah stunting.",
            "Batasi konsumsi gula, garam, dan minyak tambahan pada makanan balita."
        ],
        "saran": "Satu butir telur per hari sangat efektif mendukung percepatan pertumbuhan linear balita.",
        "quiz": [
            {
                "q": "Berapa bagian piring yang idealnya diisi sayuran dan buah-buahan?",
                "opts": ["1/4 piring", "1/3 piring", "1/2 piring", "3/4 piring"],
                "ans": 2
            },
            {
                "q": "Protein hewani mana yang direkomendasikan untuk mencegah stunting pada balita?",
                "opts": ["Mie instan", "Telur, ikan, daging, hati ayam", "Kerupuk", "Permen"],
                "ans": 1
            },
            {
                "q": "Apa yang harus dibatasi dalam makanan balita untuk menjaga gizi seimbang?",
                "opts": ["Sayuran", "Buah-buahan", "Gula, garam, dan minyak tambahan", "Nasi"],
                "ans": 2
            },
            {
                "q": "Panduan porsi makan seimbang yang dianjurkan Kemenkes disebut...?",
                "opts": ["Isi Piringku", "4 Sehat 5 Sempurna", "Diet Sehat", "Piring Sehat WHO"],
                "ans": 0
            }
        ]
    },
    {
        "id": "asi-mpasi",
        "icon": "🍼",
        "kategori": "Nutrisi Bayi",
        "judul": "Tahapan ASI Eksklusif dan MP-ASI Bertahap",
        "ringkasan": "Panduan pemberian makan bayi usia 0-24 bulan sesuai rekomendasi IDAI dan WHO.",
        "poin_kunci": [
            "0–6 Bulan: ASI Eksklusif tanpa makanan atau minuman lain sama sekali.",
            "6–8 Bulan: Mulai MP-ASI tekstur lumat/puree kental, 2–3 kali makan utama + ASI.",
            "9–11 Bulan: MP-ASI tekstur lembik/cincang halus (mashed), 3–4 kali makan utama + selingan.",
            "12–23 Bulan: Makanan keluarga bertekstur utuh dengan menu bergizi seimbang."
        ],
        "saran": "Selalu jaga kebersihan tangan dan peralatan saat mengolah dan menyajikan MP-ASI.",
        "quiz": []
    },
    {
        "id": "imunisasi-dasar",
        "icon": "💉",
        "kategori": "Imunisasi",
        "judul": "Jadwal Imunisasi Dasar Lengkap",
        "ringkasan": "Perlindungan terbaik anak dari bahaya penyakit yang dapat dicegah dengan imunisasi (PD3I).",
        "poin_kunci": [
            "< 24 Jam: Hepatitis B (HB-0).",
            "1 Bulan: BCG dan Polio 1.",
            "2, 3, 4 Bulan: DPT-HB-Hib 1-2-3, Polio tetes/suntik (IPV), dan PCV.",
            "9 Bulan: Campak-Rubella (MR) dosis pertama.",
            "18 Bulan: Imunisasi lanjutan (booster) DPT-HB-Hib dan Campak-Rubella."
        ],
        "saran": "Imunisasi aman, halal, dan tersedia gratis di Posyandu serta Puskesmas.",
        "quiz": [
            {
                "q": "Imunisasi Hepatitis B (HB-0) diberikan pada usia berapa?",
                "opts": ["1 bulan", "< 24 jam setelah lahir", "2 bulan", "6 bulan"],
                "ans": 1
            },
            {
                "q": "Imunisasi Campak-Rubella (MR) dosis pertama diberikan pada usia?",
                "opts": ["6 bulan", "9 bulan", "12 bulan", "18 bulan"],
                "ans": 1
            },
            {
                "q": "Di mana imunisasi dasar lengkap dapat diperoleh secara gratis?",
                "opts": ["Rumah Sakit Swasta", "Klinik Berbayar", "Posyandu dan Puskesmas", "Apotek"],
                "ans": 2
            },
            {
                "q": "Imunisasi BCG dan Polio 1 diberikan pada usia berapa?",
                "opts": ["< 24 jam", "1 bulan", "2 bulan", "6 bulan"],
                "ans": 1
            }
        ]
    },
    {
        "id": "cegah-stunting",
        "icon": "🛡️",
        "kategori": "Pencegahan",
        "judul": "Gerakan Bersama Pencegahan Stunting (1000 HPK)",
        "ringkasan": "Fokus pada 1000 Hari Pertama Kehidupan (sejak janin dalam kandungan hingga anak usia 2 tahun).",
        "poin_kunci": [
            "Penuhi nutrisi ibu sejak awal masa kehamilan.",
            "Inisiasi Menyusu Dini (IMD) dalam 1 jam pertama setelah kelahiran.",
            "Terapkan Pola Hidup Bersih dan Sehat (PHBS) serta gunakan air bersih dan jamban sehat.",
            "Pantau berkala grafik panjang/tinggi badan balita di Posyandu."
        ],
        "saran": "Stunting dapat dicegah dengan intervensi tepat pada 1000 Hari Pertama Kehidupan.",
        "quiz": [
            {
                "q": "Berapa lama periode '1000 Hari Pertama Kehidupan' dihitung?",
                "opts": ["Sejak lahir hingga 1 tahun", "Sejak janin dalam kandungan hingga anak usia 2 tahun", "Sejak lahir hingga 3 tahun", "Sejak usia 6 bulan hingga 2 tahun"],
                "ans": 1
            },
            {
                "q": "Apa singkatan dari IMD dalam konteks pencegahan stunting?",
                "opts": ["Imunisasi Massal Dasar", "Inisiasi Menyusu Dini", "Intervensi Makanan Dini", "Ikatan Medis Dasar"],
                "ans": 1
            },
            {
                "q": "Kapan IMD (Inisiasi Menyusu Dini) sebaiknya dilakukan?",
                "opts": ["6 jam setelah kelahiran", "24 jam setelah kelahiran", "1 jam pertama setelah kelahiran", "3 hari setelah kelahiran"],
                "ans": 2
            },
            {
                "q": "Faktor lingkungan apa yang berperan penting dalam pencegahan stunting?",
                "opts": ["Punya gadget", "Air bersih, jamban sehat, dan PHBS", "Rumah besar", "Hiburan yang banyak"],
                "ans": 1
            }
        ]
    }
]


def get_edukasi_list() -> List[Dict[str, Any]]:
    """Mengembalikan daftar materi edukasi kesehatan."""
    return EDUKASI_ARTIKEL


def _edukasi_owner_prefix(user_id: str) -> str:
    owner_key = hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:12]
    return f"kader-{owner_key}-"


def is_edukasi_owned_by(user_id: str, record: Dict[str, Any]) -> bool:
    return str(record.get("slug", "")).startswith(_edukasi_owner_prefix(user_id))


ICON_MAP = {
    "Ibu Hamil": "🤰",
    "Balita": "👶",
    "Gizi": "🥗",
    "Umum": "📚"
}

ROLE_EDUKASI_CATEGORIES = {
    "Orang Tua Balita": ["Balita", "Umum", "Gizi"],
    "Ibu Hamil": ["Ibu Hamil", "Umum", "Gizi"],
}

BUILTIN_EDUKASI_CARDS: List[Dict[str, Any]] = [
    {
        "kategori": "Balita",
        "icon_class": "fas fa-seedling",
        "icon_bg": "var(--green-light)",
        "icon_color": "var(--green)",
        "judul": "Pencegahan Stunting (1.000 HPK)",
        "ringkasan": "1.000 Hari Pertama Kehidupan (sejak janin hingga usia 2 tahun) adalah periode emas pertumbuhan otak dan organ vital.",
        "poin": [
            "ASI Eksklusif selama 6 bulan pertama tanpa tambahan makanan.",
            "Berikan MP-ASI kaya protein hewani (telur, ikan, daging) mulai usia 6 bulan.",
            "Rutin timbang dan ukur panjang badan setiap bulan di Posyandu.",
            "Jaga kebersihan air minum dan sanitasi lingkungan rumah tangga.",
        ],
    },
    {
        "kategori": "Balita",
        "icon_class": "fas fa-bowl-food",
        "icon_bg": "var(--amber-light)",
        "icon_color": "var(--amber)",
        "judul": "Tahapan MP-ASI Berkelanjutan",
        "ringkasan": "Tekstur, frekuensi, dan porsi makanan pendamping ASI harus disesuaikan secara bertahap sesuai usia anak.",
        "poin": [
            "<strong>Usia 6–8 Bulan:</strong> Puree / bubur saring lembut, 2–3 kali sehari, 2–3 sendok makan bertahap hingga 1/2 mangkok.",
            "<strong>Usia 9–11 Bulan:</strong> Makanan cincang halus (minced) / finger food, 3–4 kali sehari, 1/2 mangkok.",
            "<strong>Usia 12–23 Bulan:</strong> Makanan keluarga bertekstur, 3–4 kali makan utama + 1–2 kali selingan sehat.",
        ],
    },
    {
        "kategori": "Balita",
        "icon_class": "fas fa-syringe",
        "icon_bg": "var(--blue-light)",
        "icon_color": "var(--blue)",
        "judul": "Jadwal Imunisasi Dasar Balita",
        "ringkasan": "Imunisasi memberikan perlindungan antibodi spesifik terhadap penyakit berbahaya seperti polio, campak, dan difteri.",
        "poin": [
            "<strong>0 Bulan:</strong> Hepatitis B0 (HB0).",
            "<strong>1 Bulan:</strong> BCG dan Polio 1.",
            "<strong>2 Bulan:</strong> DPT-HB-Hib 1, Polio 2, PCV 1, Rotavirus 1.",
            "<strong>3 Bulan:</strong> DPT-HB-Hib 2, Polio 3, PCV 2, Rotavirus 2.",
            "<strong>4 Bulan:</strong> DPT-HB-Hib 3, Polio 4, IPV 1, Rotavirus 3.",
            "<strong>9 Bulan:</strong> Campak-Rubella (MR) dan IPV 2.",
        ],
    },
    {
        "kategori": "Ibu Hamil",
        "icon_class": "fas fa-person-pregnant",
        "icon_bg": "var(--primary-light)",
        "icon_color": "var(--mocha-dark)",
        "judul": "Nutrisi Esensial Ibu Hamil",
        "ringkasan": "Pemenuhan mikronutrien ibu hamil mencegah bayi lahir dengan Berat Badan Lahir Rendah (BBLR) dan risiko KEK.",
        "poin": [
            "Minum minimal 90 tablet tambah darah (Fe) selama masa kehamilan.",
            "Konsumsi makanan kaya asam folat (bayam, brokoli, kacang-kacangan, telur).",
            "Pastikan kenaikan berat badan ibu bertahap sesuai IMT pra-kehamilan.",
            "Cukupi asupan kalsium dari susu, tahu, tempe, dan ikan teri untuk tulang janin.",
        ],
    },
    {
        "kategori": "Ibu Hamil",
        "icon_class": "fas fa-triangle-exclamation",
        "icon_bg": "var(--red-light)",
        "icon_color": "var(--red)",
        "judul": "Tanda Bahaya Kehamilan Segera Rujuk",
        "ringkasan": "Jika mengalami salah satu tanda berikut, segera periksakan ke Bidan Desa, Puskesmas, atau Rumah Sakit terdekat:",
        "poin": [
            "Perdarahan pada jalan lahir (sedikit maupun banyak).",
            "Bengkak pada kaki, tangan, dan wajah disertai pusing hebat atau pandangan kabur.",
            "Demam tinggi atau menggigil.",
            "Air ketuban keluar sebelum waktunya.",
            "Gerakan janin berkurang atau tidak terasa sama sekali.",
        ],
    },
    {
        "kategori": "Umum",
        "icon_class": "fas fa-utensils",
        "icon_bg": "var(--cream-warm)",
        "icon_color": "var(--mocha-dark)",
        "judul": "Pedoman Gizi Seimbang: Isi Piringku",
        "ringkasan": "Panduan porsi makan harian keluarga untuk menjaga status gizi ibu, anak, dan daya tahan tubuh.",
        "poin": [
            "Setengah piring berisi sayur-sayuran dan buah-buahan segar beragam warna.",
            "Setengah piring lainnya terdiri dari makanan pokok (2/3) dan lauk berprotein tinggi (1/3).",
            "Biasakan minum air putih cukup, cuci tangan pakai sabun, dan pantau berat badan berkala.",
        ],
    },
]


def allowed_edukasi_categories_for_role(role: Optional[str]) -> Optional[List[str]]:
    """Mengembalikan daftar kategori edukasi yang diizinkan untuk peran pengguna (None = semua)."""
    clean_role = str(role or "").strip()
    if clean_role in ROLE_EDUKASI_CATEGORIES:
        return list(ROLE_EDUKASI_CATEGORIES[clean_role])
    return None


def filter_edukasi_by_role(
    records: Optional[List[Dict[str, Any]]],
    role: Optional[str] = None,
    category_filter: str = "",
) -> List[Dict[str, Any]]:
    """Menyaring daftar materi edukasi di backend berdasarkan peran dan kategori terpilih."""
    items = list(records or [])
    allowed = allowed_edukasi_categories_for_role(role)
    if allowed is not None:
        allowed_norm = {c.casefold() for c in allowed}
        items = [
            row for row in items
            if str(row.get("kategori") or "Umum").strip().casefold() in allowed_norm
        ]

    selected = str(category_filter or "").strip()
    if selected and selected.casefold() != "semua":
        sel_norm = selected.casefold()
        if sel_norm == "umum":
            items = [
                row for row in items
                if str(row.get("kategori") or "Umum").strip().casefold() in {"umum", "gizi"}
            ]
        else:
            items = [
                row for row in items
                if str(row.get("kategori") or "Umum").strip().casefold() == sel_norm
            ]
    return items


def get_builtin_edukasi_cards(
    role: Optional[str] = None,
    category_filter: str = "",
) -> List[Dict[str, Any]]:
    """Mengembalikan kartu materi edukasi bawaan yang sudah disaring sesuai peran pengguna."""
    return filter_edukasi_by_role(BUILTIN_EDUKASI_CARDS, role=role, category_filter=category_filter)


def _format_supabase_error(exc: Exception, action: str = "mengakses") -> str:
    err_str = str(exc)
    err_lower = err_str.lower()
    if "pgrst205" in err_lower or ("relation" in err_lower and "does not exist" in err_lower) or "schema cache" in err_lower:
        return "Tabel 'public.edukasi' belum ditemukan di database Supabase (PGRST205). Silakan jalankan skema SQL edukasi di Supabase Dashboard -> SQL Editor."
    if "42501" in err_lower or "row-level security" in err_lower or "policy" in err_lower:
        return "Penyimpanan ditolak oleh kebijakan keamanan Supabase (RLS). Periksa izin tabel edukasi untuk akses data."
    return f"Gagal {action} data di Supabase: {exc}"


def get_edukasi_records(role: Optional[str] = None) -> Tuple[Optional[List[Dict[str, Any]]], str]:
    """Mengambil artikel dinamis dari tabel edukasi Supabase, tersaring di query dan backend sesuai peran."""
    client = get_supabase_client()
    if not client or not is_connected():
        return None, "Supabase belum terhubung; konten dinamis belum dapat dimuat dari server."
    try:
        query = client.table("edukasi").select(
            "id,slug,ikon,kategori,judul,ringkasan,konten,urutan,created_at"
        )
        allowed = allowed_edukasi_categories_for_role(role)
        if allowed is not None and hasattr(query, "in_"):
            query = query.in_("kategori", allowed)
        result = query.order("created_at", desc=True).execute()
        return filter_edukasi_by_role(result.data or [], role=role), ""
    except Exception as exc:
        print(f"[Supabase] Error get_edukasi_records: {exc}")
        return None, _format_supabase_error(exc, "membaca")


def save_edukasi_content(
    user_id: str,
    data: Dict[str, Any],
    record_id: str = "",
    idempotency_key: str = ""
) -> Tuple[bool, str]:
    """Membuat atau mengubah artikel; kepemilikan ditandai dalam kolom slug yang tersedia."""
    title = str(data.get("judul", "")).strip()
    category = str(data.get("kategori", "")).strip()
    summary = str(data.get("ringkasan", "")).strip()
    content = str(data.get("konten", "")).strip()
    if not title or len(title) > 200 or category not in {"Ibu Hamil", "Balita", "Umum", "Gizi"} or not content:
        return False, "Judul (maksimal 200 karakter), kategori (Ibu Hamil, Balita, Gizi, atau Umum), dan isi materi wajib diisi."
    if len(summary) > 4000:
        return False, "Ringkasan terlalu panjang (maksimal 4000 karakter)."

    client = get_supabase_client()
    if not client or not is_connected():
        return False, "Supabase belum terhubung. Konten tidak disimpan agar tidak tersimpan hanya di perangkat lokal."

    ikon = ICON_MAP.get(category, "📘")

    try:
        if record_id:
            records, _ = get_edukasi_records()
            current = next((row for row in (records or []) if str(row.get("id")) == str(record_id)), None)
            if not current or not is_edukasi_owned_by(user_id, current):
                return False, "Artikel tidak ditemukan atau bukan artikel yang dibuat oleh akun kader ini."
            result = (client.table("edukasi").update({
                "judul": title, "kategori": category, "ringkasan": summary, "konten": content, "ikon": ikon
            }).eq("id", record_id).eq("slug", current["slug"]).select("id").execute())
            if not result.data:
                return False, "Artikel tidak berubah. Periksa izin tabel edukasi di Supabase."
            return True, "Konten edukasi berhasil diperbarui di Supabase."

        submission_key = str(idempotency_key or uuid.uuid4().hex).strip()
        submission_hash = hashlib.sha256(submission_key.encode("utf-8")).hexdigest()[:32]
        slug = _edukasi_owner_prefix(user_id) + submission_hash
        existing = (client.table("edukasi").select("id,slug")
                    .eq("slug", slug).execute())
        if any(str(row.get("slug")) == slug for row in (existing.data or [])):
            return True, "Konten edukasi sebelumnya sudah tersimpan di Supabase."
        result = (client.table("edukasi").insert({
            "slug": slug,
            "ikon": ikon,
            "kategori": category,
            "judul": title,
            "ringkasan": summary,
            "konten": content,
            "urutan": 0
        }).select("id").execute())
        if not result.data:
            existing = (client.table("edukasi").select("id,slug")
                        .eq("slug", slug).execute())
            if any(str(row.get("slug")) == slug for row in (existing.data or [])):
                return True, "Konten edukasi sebelumnya sudah tersimpan di Supabase."
            return False, "Supabase tidak mengembalikan data artikel yang tersimpan."
        return True, "Konten edukasi berhasil ditambahkan di Supabase."
    except Exception as exc:
        if "slug" in locals():
            try:
                existing = (client.table("edukasi").select("id,slug")
                            .eq("slug", slug).execute())
                if any(str(row.get("slug")) == slug for row in (existing.data or [])):
                    return True, "Konten edukasi sebelumnya sudah tersimpan di Supabase."
            except Exception:
                pass
        print(f"[Supabase] Error save_edukasi_content: {exc}")
        return False, _format_supabase_error(exc, "menyimpan")


def delete_edukasi_content(user_id: str, record_id: str) -> Tuple[bool, str]:
    """Menghapus hanya artikel milik kader yang sedang masuk."""
    client = get_supabase_client()
    if not client or not is_connected():
        return False, "Supabase belum terhubung. Artikel tidak dihapus."
    try:
        records, _ = get_edukasi_records()
        current = next((row for row in (records or []) if str(row.get("id")) == str(record_id)), None)
        if not current or not is_edukasi_owned_by(user_id, current):
            return False, "Artikel tidak ditemukan atau bukan artikel yang dibuat oleh akun kader ini."
        result = (client.table("edukasi").delete().eq("id", record_id)
                  .eq("slug", current["slug"]).select("id").execute())
        if not result.data:
            return False, "Artikel tidak terhapus. Periksa izin tabel edukasi di Supabase."
        return True, "Konten edukasi berhasil dihapus dari Supabase."
    except Exception as exc:
        print(f"[Supabase] Error delete_edukasi_content: {exc}")
        return False, _format_supabase_error(exc, "menghapus")


def get_saran_pertumbuhan(usia_bulan: float, status_gizi: str, z_bb: float = 0.0, z_tb: float = 0.0) -> Dict[str, Any]:
    """
    Menghasilkan saran pertumbuhan terpersonalisasi berdasarkan usia balita
    dan status antropometri saat ini (KMS / Z-Score).
    Bahasa sederhana, ramah orang tua, edukatif, dan bukan diagnosis medis.
    """
    age = float(usia_bulan)

    # 1. Tahap nutrisi berdasarkan usia
    if age < 6:
        fase_usia = "Fase ASI Eksklusif (0–5 Bulan)"
        rekomendasi_makan = (
            "Berikan ASI secara eksklusif sesering mungkin sesuai keinginan bayi (on-demand), "
            "minimal 8–12 kali sehari. Jangan berikan air putih, madu, formula, atau makanan lain "
            "sebelum genap berusia 6 bulan kecuali atas anjuran dokter."
        )
        tekstur_tips = "Hanya ASI tanpa makanan pendamping."
        stimulasi = "Lakukan kontak kulit (skin-to-skin), ajak bicara, dan beri stimulasi 'tummy time' saat bayi terjaga."
    elif age < 9:
        fase_usia = "Fase Pengenalan MP-ASI (6–8 Bulan)"
        rekomendasi_makan = (
            "Mulai berikan MP-ASI bertekstur bubur kental (puree) atau lumat halus. "
            "Berikan 2–3 kali makan per hari dengan porsi 2–3 sendok makan bertahap hingga 1/2 mangkuk (125 ml). "
            "Tetap lanjutkan pemberian ASI sesering mungkin."
        )
        tekstur_tips = "Bubur saring kental (tidak tumpah saat sendok dimiringkan)."
        stimulasi = "Kenalkan variasi rasa alami bahan makanan: protein hewani (telur, hati ayam, ikan), sayuran, dan buah."
    elif age < 12:
        fase_usia = "Fase MP-ASI Lembik / Mashed (9–11 Bulan)"
        rekomendasi_makan = (
            "Tingkatkan tekstur menjadi cincang halus, cincang kasar, atau makanan lunak (mashed). "
            "Jadwal makan: 3–4 kali makan utama ditambah 1–2 kali makanan selingan sehat (buah, biskuit bayi). "
            "Porsi 1/2 mangkuk berukuran 250 ml."
        )
        tekstur_tips = "Makanan cincang halus / finger food lunak yang dapat digenggam si kecil."
        stimulasi = "Latih anak makan sendiri untuk melatih koordinasi motorik tangan dan mulut."
    elif age < 24:
        fase_usia = "Fase Makanan Keluarga & Balita (12–23 Bulan)"
        rekomendasi_makan = (
            "Anak sudah dapat menikmati menu makanan keluarga yang diiris atau dicincang secukupnya. "
            "Pastikan menu seimbang mengandung karbohidrat, protein hewani berkualitas tinggi, lemak sehat, dan sayuran. "
            "ASI dapat dilanjutkan hingga usia 2 tahun."
        )
        tekstur_tips = "Menu makanan keluarga bergizi seimbang."
        stimulasi = "Ajak anak aktif bergerak, bermain interaktif, dan hindari paparan layar (screen time) berlebihan."
    else:
        fase_usia = "Fase Pertumbuhan Anak Balita (24–59 Bulan)"
        rekomendasi_makan = (
            "Terapkan panduan 'Isi Piringku': porsi seimbang karbohidrat, protein hewani, sayur, dan buah. "
            "Berikan 3 kali makan utama dan 2 kali selingan bergizi. Batasi jajanan berpemanis buatan dan pewarna."
        )
        tekstur_tips = "Makanan keluarga normal dengan variasi kaya warna dan rasa."
        stimulasi = "Aktivitas fisik bermain di luar ruangan, stimulasi kemandirian, dan pola tidur teratur 10–12 jam."

    # 2. Rekomendasi berdasarkan status antropometri
    status_lower = status_gizi.lower()
    if "stunting" in status_lower:
        status_badge = "⚠️ Membutuhkan Perhatian Tinggi (Stunting / Perawakan Pendek)"
        warna_status = "#d98686"
        analisis = (
            f"Panjang/tinggi badan si kecil saat ini berada di bawah kurva rujukan (Z-score TB/U: {z_tb:.2f}). "
            "Kondisi ini menunjukkan pertumbuhan linear anak membutuhkan dukungan asupan nutrisi protein "
            "dan pemantauan khusus secara rutin."
        )
        tindakan = [
            "Fokuskan asupan protein hewani tinggi setiap hari: telur (1-2 butir/hari), ikan, daging ayam, atau susu pertumbuhan.",
            "Pastikan anak tidak sering mengalami infeksi berulang (seperti diare atau batuk pilek) dengan menjaga kebersihan lingkungan.",
            "Konsultasikan hasil pengukuran ini kepada Kader Posyandu, Bidan Desa, atau Petugas Puskesmas untuk evaluasi intervensi PMT (Pemberian Makanan Tambahan)."
        ]
    elif "gizi kurang" in status_lower:
        status_badge = "⚠️ Memerlukan Peningkatan Bobot (Gizi Kurang)"
        warna_status = "#e6b787"
        analisis = (
            f"Berat badan si kecil berada di bawah kurva pertumbuhan normal untuk usianya (Z-score BB/U: {z_bb:.2f}). "
            "Diperlukan peningkatan kepadatan energi dan frekuensi makan yang teratur."
        )
        tindakan = [
            "Tambahkan asupan lemak sehat pada MP-ASI/makanan anak, seperti sedikit santan, minyak kelapa/sayur, atau mentega.",
            "Berikan protein hewani di setiap jadwal makan utama.",
            "Buat suasana makan yang menyenangkan tanpa paksaan agar anak menikmati waktu makannya.",
            "Konsultasikan ke kader posyandu untuk pemantauan kenaikan bobot mingguan."
        ]
    elif "lebih" in status_lower:
        status_badge = "ℹ️ Risiko Gizi Lebih"
        warna_status = "#b9acd6"
        analisis = (
            f"Berat badan si kecil berada di atas rata-rata rujukan pertumbuhan (Z-score BB/U: {z_bb:.2f}). "
            "Pertahankan komposisi nutrisi sehat dan ajak anak lebih aktif bergerak."
        )
        tindakan = [
            "Kurangi minuman berpemanis, biskuit tinggi gula, atau camilan berkalori kosong.",
            "Perbanyak sayur dan buah segar sebagai camilan sehat harian.",
            "Tingkatkan aktivitas fisik si kecil melalui permainan bergerak aktif.",
            "Hindari diet ketat untuk anak balita; cukup seimbangkan porsi makannya."
        ]
    else:
        status_badge = "✅ Pertumbuhan Optimal (Gizi Baik & Normal)"
        warna_status = "#8fb59a"
        analisis = (
            f"Selamat! Pertumbuhan si kecil terpantau sangat baik dan sesuai dengan kurva standar WHO "
            f"(Z-score BB/U: {z_bb:.2f}, TB/U: {z_tb:.2f})."
        )
        tindakan = [
            "Pertahankan pola makan bergizi seimbang dan jadwal makan yang teratur.",
            "Terus beri stimulasi perkembangan sesuai tahapan usia si kecil.",
            "Rutin hadir di Posyandu setiap bulan untuk memantau keberlanjutan pertumbuhan sehatnya."
        ]

    return {
        "fase_usia": fase_usia,
        "status_badge": status_badge,
        "warna_status": warna_status,
        "analisis": analisis,
        "rekomendasi_makan": rekomendasi_makan,
        "tekstur_tips": tekstur_tips,
        "stimulasi": stimulasi,
        "tindakan": tindakan,
        "catatan_kesehatan": (
            "📌 Catatan: Panduan ini bersifat edukasi tumbuh kembang balita dan bukan pengganti diagnosis medis. "
            "Segera konsultasikan dengan dokter atau bidan jika terdapat keluhan kesehatan pada anak."
        )
    }
