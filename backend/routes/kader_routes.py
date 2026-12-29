"""
Blueprint Route Kader Posyandu:
Dashboard, Manajemen Peserta (CRUD), Pemeriksaan Balita & Ibu Hamil, Laporan, dan Edukasi.
"""
from datetime import date, datetime
import re
import sys
from flask import Blueprint, flash, make_response, redirect, render_template, request, session, url_for

from backend.decorators import login_required, role_required
import database
from services.dashboard_service import build_kader_dashboard_data, chart_text, df_to_clean_records
from services.report_service import (
    VISUAL_FIELDS,
    build_custom_visualization,
    build_report_payload,
    calculate_rekap_stats,
    filter_frames_by_period,
)

kader_bp = Blueprint("kader", __name__)


def _rekap_stats(b_df, i_df):
    app_mod = sys.modules.get("app")
    fn = getattr(app_mod, "_calculate_rekap_stats", None) if app_mod else None
    return (fn or calculate_rekap_stats)(b_df, i_df)


def _monthly_kpi_trends(b_df, selected_month, selected_year):
    """Bandingkan persentase gizi bulan terpilih dengan bulan sebelumnya."""
    trends = {"normal": None, "stunting": None}
    try:
        # Tanpa bulan, filter berarti Semua Periode dan tidak punya pembanding bulanan.
        if not selected_month or not selected_year:
            return trends
        month = int(selected_month)
        year = int(selected_year)
        if not 1 <= month <= 12:
            return trends
        previous_month = month - 1 or 12
        previous_year = year if month > 1 else year - 1
        if b_df is None or b_df.empty or "tanggal_pemeriksaan" not in b_df.columns:
            return trends

        dates = b_df["tanggal_pemeriksaan"].astype(str).str[:7]
        for key, status_col, pattern in (
            ("normal", "status_gizi", None),
            ("stunting", "status_gizi", r"stunting|sangat|pendek"),
        ):
            if status_col not in b_df.columns:
                continue
            pct_by_month = []
            for target_year, target_month in ((year, month), (previous_year, previous_month)):
                mask = dates.eq(f"{target_year:04d}-{target_month:02d}")
                frame = b_df.loc[mask]
                if frame.empty:
                    pct_by_month.append(None)
                    continue
                status = frame[status_col].astype(str).str.strip()
                count = status.str.casefold().eq("normal") if pattern is None else status.str.contains(pattern, case=False, na=False)
                pct_by_month.append(round(float(count.sum()) * 100 / len(frame), 1))
            if pct_by_month[0] is not None and pct_by_month[1] is not None:
                trends[key] = round(pct_by_month[0] - pct_by_month[1], 1)
    except (TypeError, ValueError):
        return trends
    return trends


@kader_bp.route("/kader/dashboard")
@login_required
@role_required(["Kader"])
def kader_dashboard():
    """Dashboard utama Kader: metrik ringkasan, grafik, dan daftar peserta aktif."""
    sel_bulan = request.args.get("bulan", "")
    sel_tahun = request.args.get("tahun", "")

    all_b_df = database.get_pemeriksaan_balita()
    all_i_df = database.get_pemeriksaan_ibu()
    all_peserta = database.get_all_peserta()

    b_df, i_df, _, b_num, yr_num = filter_frames_by_period(all_b_df, all_i_df, sel_bulan, sel_tahun)
    payload = build_kader_dashboard_data(b_df, i_df, all_peserta)

    # Daftar peserta memuat ibu hamil dan balita saja; akun kader tidak ikut.
    active_participants = all_peserta.copy() if all_peserta is not None else None
    participant_rows = []
    if active_participants is not None and not active_participants.empty:
        if "jenis_peserta" in active_participants.columns:
            active_participants = active_participants[
                active_participants["jenis_peserta"].astype(str).str.strip().isin({"Ibu Hamil", "Balita"})
            ]
        if "status" in active_participants.columns:
            active_statuses = {"terdaftar", "aktif", "active"}
            active_participants = active_participants[
                active_participants["status"].fillna("").astype(str).str.strip().str.casefold().isin(active_statuses)
            ]
        for participant in df_to_clean_records(active_participants):
            participant_rows.append({
                "id_peserta": chart_text(participant.get("id_peserta", "")) or "-",
                "nama": chart_text(participant.get("nama", "")) or "-",
                "kategori": chart_text(participant.get("jenis_peserta", "")) or "-",
                "dusun": chart_text(participant.get("alamat_dusun", "")) or "-",
                "status": chart_text(participant.get("status", "Terdaftar")) or "Terdaftar",
            })
    participant_rows.sort(key=lambda row: (row["kategori"], row["nama"].casefold()))

    return render_template(
        "dashboard_kader.html",
        active_page="dashboard",
        metrics=payload["metrics"],
        chart_gizi_labels=payload["chart_gizi_labels"],
        chart_gizi_values=payload["chart_gizi_values"],
        chart_risiko_labels=payload["chart_risiko_labels"],
        chart_risiko_values=payload["chart_risiko_values"],
        chart_trend=payload["chart_trend"],
        chart_dusun=payload["chart_dusun"],
        participant_rows=participant_rows,
        selected_bulan=b_num,
        selected_tahun=yr_num,
    )


@kader_bp.route("/kader/pemeriksaan-balita")
@login_required
@role_required(["Kader"])
def pemeriksaan_balita_view():
    """Halaman pencatatan pemeriksaan balita dan riwayat penimbangan."""
    all_p = database.get_all_peserta()
    balita_options = []
    if not all_p.empty and "jenis_peserta" in all_p.columns:
        bal_p = all_p[all_p["jenis_peserta"] == "Balita"].sort_values("nama")
        balita_options = df_to_clean_records(bal_p)

    b_df = database.get_pemeriksaan_balita()
    riwayat_balita = []
    if not b_df.empty:
        sort_b = b_df.sort_values("tanggal_pemeriksaan", ascending=False)
        for _, row in sort_b.iterrows():
            riwayat_balita.append({
                "id_peserta": chart_text(row.get("id_peserta", "")),
                "nama": chart_text(row.get("nama", "")),
                "tanggal_str": chart_text(row.get("tanggal_pemeriksaan", ""))[:10],
                "jenis_kelamin": chart_text(row.get("jenis_kelamin", "")),
                "usia_bulan": row.get("usia_bulan", ""),
                "berat_kg": row.get("berat_kg", ""),
                "tinggi_cm": row.get("tinggi_cm", ""),
                "z_bb_u": row.get("z_bb_u", ""),
                "z_tb_u": row.get("z_tb_u", ""),
                "status_gizi": chart_text(row.get("status_gizi", "Normal")) or "Normal",
                "imunisasi": chart_text(row.get("imunisasi", "-")) or "-",
                "vitamin_a": chart_text(row.get("vitamin_a", "-")) or "-",
                "nama_orang_tua": chart_text(row.get("nama_orang_tua", "")),
            })

    return render_template(
        "pemeriksaan_balita.html",
        active_page="pemeriksaan_balita",
        balita_options=balita_options,
        riwayat_balita=riwayat_balita,
    )


@kader_bp.route("/kader/pemeriksaan-balita/simpan", methods=["POST"])
@login_required
@role_required(["Kader"])
def simpan_pemeriksaan_balita():
    """Menyimpan data pemeriksaan balita baru dan menghitung Z-score WHO."""
    data = {
        "id_peserta": request.form.get("id_peserta", "").strip().upper(),
        "tanggal_pemeriksaan": request.form.get("tanggal_pemeriksaan", str(date.today())),
        "berat_kg": request.form.get("berat_kg", ""),
        "tinggi_cm": request.form.get("tinggi_cm", ""),
        "lingkar_kepala_cm": request.form.get("lingkar_kepala_cm", ""),
        "vitamin_a": request.form.get("vitamin_a", "Tidak"),
        "imunisasi": request.form.get("imunisasi", "Lengkap sesuai usia"),
        "jadwal_berikutnya": request.form.get("jadwal_berikutnya", "").strip(),
        "catatan": request.form.get("catatan", ""),
    }

    sukses, pesan, record = database.add_pemeriksaan_balita(data)
    if sukses:
        flash(
            f"Pemeriksaan balita {data['id_peserta']} berhasil disimpan! Status Gizi: {record.get('status_gizi', '-')}.",
            "success",
        )
    else:
        flash(pesan or "Gagal menyimpan data pemeriksaan balita.", "danger")

    return redirect(url_for("kader.pemeriksaan_balita_view"))


@kader_bp.route("/kader/pemeriksaan-ibu")
@login_required
@role_required(["Kader"])
def pemeriksaan_ibu_view():
    """Halaman pencatatan pemeriksaan ANC ibu hamil dan skrining risiko."""
    all_p = database.get_all_peserta()
    ibu_options = []
    if not all_p.empty and "jenis_peserta" in all_p.columns:
        ibu_p = all_p[all_p["jenis_peserta"] == "Ibu Hamil"].sort_values("nama")
        ibu_options = df_to_clean_records(ibu_p)

    i_df = database.get_pemeriksaan_ibu()
    riwayat_ibu = []
    if not i_df.empty:
        sort_i = i_df.sort_values("tanggal_pemeriksaan", ascending=False)
        for _, row in sort_i.iterrows():
            riwayat_ibu.append({
                "id_peserta": chart_text(row.get("id_peserta", "")),
                "nama": chart_text(row.get("nama", "")),
                "tanggal_str": chart_text(row.get("tanggal_pemeriksaan", ""))[:10],
                "usia_kehamilan_minggu": row.get("usia_kehamilan_minggu", ""),
                "berat_kg": row.get("berat_kg", ""),
                "lila_cm": row.get("lila_cm", ""),
                "sistol": row.get("sistol", ""),
                "diastol": row.get("diastol", ""),
                "hb_gdl": row.get("hb_gdl", ""),
                "status_kek": chart_text(row.get("status_kek", "Normal")) or "Normal",
                "status_anemia": chart_text(row.get("status_anemia", "Normal")) or "Normal",
                "risiko": chart_text(row.get("risiko", "Risiko rendah")) or "Risiko rendah",
                "tablet_fe": chart_text(row.get("tablet_fe", "-")) or "-",
            })

    return render_template(
        "pemeriksaan_ibu.html",
        active_page="pemeriksaan_ibu",
        ibu_options=ibu_options,
        riwayat_ibu=riwayat_ibu,
    )


@kader_bp.route("/kader/pemeriksaan-ibu/simpan", methods=["POST"])
@login_required
@role_required(["Kader"])
def simpan_pemeriksaan_ibu():
    """Menyimpan data pemeriksaan ibu hamil baru dan skrining risiko."""
    data = {
        "id_peserta": request.form.get("id_peserta", "").strip().upper(),
        "tanggal_pemeriksaan": request.form.get("tanggal_pemeriksaan", ""),
        "usia_kehamilan_minggu": request.form.get("usia_kehamilan_minggu", ""),
        "berat_kg": request.form.get("berat_kg", ""),
        "lila_cm": request.form.get("lila_cm", ""),
        "sistol": request.form.get("sistol", ""),
        "diastol": request.form.get("diastol", ""),
        "hb_gdl": request.form.get("hb_gdl", ""),
        "tfu_cm": request.form.get("tfu_cm", ""),
        "djj_bpm": request.form.get("djj_bpm", ""),
        "tablet_fe": request.form.get("tablet_fe", "Diberikan"),
        "jadwal_berikutnya": request.form.get("jadwal_berikutnya", "").strip(),
        "catatan": request.form.get("catatan", ""),
    }

    sukses, pesan, record = database.add_pemeriksaan_ibu(data)
    if sukses:
        flash(
            f"Pemeriksaan ibu {data['id_peserta']} berhasil disimpan! Evaluasi Risiko: {record.get('risiko', '-')}.",
            "success",
        )
    else:
        flash(pesan or "Gagal menyimpan pemeriksaan ibu hamil.", "danger")

    return redirect(url_for("kader.pemeriksaan_ibu_view"))


@kader_bp.route("/kader/peserta")
@login_required
@role_required(["Kader"])
def peserta_list():
    """Daftar seluruh peserta posyandu (Balita & Ibu Hamil)."""
    q = request.args.get("q", "").strip()
    jenis = request.args.get("jenis", "Semua").strip()
    if jenis not in {"Semua", "Balita", "Ibu Hamil"}:
        jenis = "Semua"
    df = database.search_peserta(q, jenis)
    peserta_list_data = df_to_clean_records(df)

    return render_template(
        "peserta.html",
        active_page="peserta",
        peserta_list=peserta_list_data,
        search_query=q,
        selected_jenis=jenis,
    )


@kader_bp.route("/kader/peserta/tambah", methods=["POST"])
@login_required
@role_required(["Kader"])
def tambah_peserta_baru():
    """Pendaftaran peserta baru oleh kader posyandu."""
    jenis = request.form.get("jenis_peserta", "").strip()
    nama = request.form.get("nama", "").strip()
    dusun = request.form.get("alamat_dusun", "").strip()
    alamat = request.form.get("alamat_lengkap", "").strip()
    rt = request.form.get("rt", "").strip()
    rw = request.form.get("rw", "").strip()
    email = request.form.get("email", "").strip()

    if jenis not in {"Balita", "Ibu Hamil"}:
        flash("Pilih jenis peserta yang tersedia.", "danger")
        return redirect(url_for("kader.peserta_list"))
    if not nama or not dusun or not alamat or not rt or not rw:
        flash("Nama peserta, alamat, RT, RW, dan dusun wajib diisi.", "danger")
        return redirect(url_for("kader.peserta_list"))
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        flash("Format email tidak valid.", "danger")
        return redirect(url_for("kader.peserta_list"))

    alamat_lengkap = f"{alamat}, RT {rt}/RW {rw}"
    data = {
        "jenis_peserta": jenis,
        "nama": nama,
        "alamat_dusun": dusun,
        "alamat_lengkap": alamat_lengkap,
        "email": email,
    }

    if jenis == "Balita":
        nama_orang_tua = request.form.get("nama_orang_tua", "").strip()
        tanggal_lahir = request.form.get("tanggal_lahir", "").strip()
        jenis_kelamin = request.form.get("jenis_kelamin", "").strip()
        try:
            lahir = datetime.strptime(tanggal_lahir, "%Y-%m-%d").date()
        except ValueError:
            flash("Tanggal lahir balita tidak valid.", "danger")
            return redirect(url_for("kader.peserta_list"))
        if not nama_orang_tua or lahir > date.today() or jenis_kelamin not in {"Laki-laki", "Perempuan"}:
            flash("Lengkapi nama orang tua, tanggal lahir, dan jenis kelamin balita dengan benar.", "danger")
            return redirect(url_for("kader.peserta_list"))
        usia_bulan = max(
            0.0,
            (date.today().year - lahir.year) * 12
            + date.today().month - lahir.month
            + (date.today().day - lahir.day) / 30.4375,
        )
        if usia_bulan > 60:
            flash("Tanggal lahir menunjukkan usia lebih dari 5 tahun; kategori peserta ini khusus balita.", "danger")
            return redirect(url_for("kader.peserta_list"))
        data.update({
            "tanggal_lahir": tanggal_lahir,
            "usia_bulan": round(usia_bulan, 1),
            "jenis_kelamin": jenis_kelamin,
            "nama_orang_tua": nama_orang_tua,
        })
    else:
        nama_suami = request.form.get("nama_suami", "").strip()
        try:
            usia_ibu = int(request.form.get("usia_ibu_tahun", ""))
            usia_kehamilan = int(request.form.get("usia_kehamilan_minggu", ""))
        except (TypeError, ValueError):
            flash("Usia ibu dan usia kandungan harus diisi dengan angka.", "danger")
            return redirect(url_for("kader.peserta_list"))
        if not nama_suami or not 10 <= usia_ibu <= 60 or not 1 <= usia_kehamilan <= 45:
            flash("Isi nama pendamping, usia ibu 10–60 tahun, dan usia kandungan 1–45 minggu.", "danger")
            return redirect(url_for("kader.peserta_list"))
        data.update({
            "nama_suami": nama_suami,
            "usia_ibu_tahun": usia_ibu,
            "usia_kehamilan_minggu": usia_kehamilan,
        })

    sukses, pesan, created_id = database.create_peserta(data)
    if sukses:
        flash(f"Peserta baru {nama} berhasil didaftarkan dengan ID {created_id}!", "success")
    else:
        flash(pesan or "Gagal menambahkan peserta baru.", "danger")

    return redirect(url_for("kader.peserta_list"))


@kader_bp.route("/kader/peserta/<id_peserta>/ubah", methods=["POST"])
@login_required
@role_required(["Kader"])
def ubah_peserta(id_peserta: str):
    """Memperbarui biodata peserta posyandu oleh kader."""
    existing = database.get_peserta_by_id(id_peserta)
    if not existing:
        flash(f"Peserta {id_peserta} tidak ditemukan.", "danger")
        return redirect(url_for("kader.peserta_list"))

    nama = request.form.get("nama", "").strip()
    dusun = request.form.get("alamat_dusun", "").strip()
    alamat_lengkap = request.form.get("alamat_lengkap", "").strip()
    email = request.form.get("email", "").strip()

    if not nama or not dusun:
        flash("Nama peserta dan dusun wajib diisi.", "danger")
        return redirect(url_for("kader.peserta_list"))
    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        flash("Format email tidak valid.", "danger")
        return redirect(url_for("kader.peserta_list"))

    updates = {
        "nama": nama,
        "alamat_dusun": dusun,
        "alamat_lengkap": alamat_lengkap,
        "email": email or None,
    }

    if existing.get("jenis_peserta") == "Balita":
        nama_orang_tua = request.form.get("nama_orang_tua", "").strip()
        if nama_orang_tua:
            updates["nama_orang_tua"] = nama_orang_tua
    else:
        nama_suami = request.form.get("nama_suami", "").strip()
        if nama_suami:
            updates["nama_orang_tua"] = nama_suami
        usia_ibu_raw = request.form.get("usia_ibu_tahun", "").strip()
        usia_hamil_raw = request.form.get("usia_kehamilan_minggu", "").strip()
        try:
            if usia_ibu_raw:
                usia_ibu = int(usia_ibu_raw)
                if not 10 <= usia_ibu <= 60:
                    raise ValueError
                updates["usia_ibu_tahun"] = usia_ibu
            if usia_hamil_raw:
                usia_hamil = int(usia_hamil_raw)
                if not 1 <= usia_hamil <= 45:
                    raise ValueError
                updates["usia_kehamilan_minggu"] = usia_hamil
        except ValueError:
            flash("Usia ibu (10–60 th) dan usia kehamilan (1–45 mgg) harus valid.", "danger")
            return redirect(url_for("kader.peserta_list"))

    sukses, pesan = database.update_peserta(id_peserta, updates)
    flash(pesan, "success" if sukses else "danger")
    return redirect(url_for("kader.peserta_list"))


@kader_bp.route("/kader/peserta/<id_peserta>/hapus", methods=["POST"])
@login_required
@role_required(["Kader"])
def hapus_peserta(id_peserta: str):
    """Menghapus data peserta oleh kader."""
    sukses, pesan = database.delete_peserta(id_peserta)
    flash(pesan, "success" if sukses else "danger")
    return redirect(url_for("kader.peserta_list"))


@kader_bp.route("/kader/laporan")
@login_required
@role_required(["Kader"])
def laporan_view():
    """Halaman rekapitulasi laporan bulanan dan riwayat penyerahan."""
    sel_bulan = request.args.get("bulan", "")
    sel_tahun = request.args.get("tahun", "")

    b_df = database.get_pemeriksaan_balita()
    i_df = database.get_pemeriksaan_ibu()

    monthly_trends = _monthly_kpi_trends(b_df, sel_bulan, sel_tahun)
    b_df, i_df, periode_label, b_num, yr_num = filter_frames_by_period(b_df, i_df, sel_bulan, sel_tahun)
    report_payload = build_report_payload(
        b_df,
        i_df,
        periode_label,
        dibuat_oleh=session.get("user_name", "Kader Posyandu"),
    )
    visual_dataset = request.args.get("visual_dataset", "balita")
    visual_x = request.args.get("visual_x", "status_gizi")
    visual_y = request.args.get("visual_y", "")
    custom_visualization = build_custom_visualization(
        b_df, i_df, visual_dataset, visual_x, visual_y
    )
    visual_dataset = custom_visualization["dataset"]
    visual_x = custom_visualization["x_key"]
    visual_y = custom_visualization["y_key"]
    rekap_stats = report_payload["rekap"]
    riwayat_lap_df = database.get_all_laporan()
    riwayat_laporan = df_to_clean_records(riwayat_lap_df)
    db_status = database.get_db_status()

    resp = make_response(
        render_template(
            "laporan.html",
            active_page="laporan",
            rekap=rekap_stats,
            monthly_trends=monthly_trends,
            report=report_payload,
            visual_fields=VISUAL_FIELDS,
            visual_dataset=visual_dataset,
            visual_x=visual_x,
            visual_y=visual_y,
            custom_visualization=custom_visualization,
            riwayat_laporan=riwayat_laporan,
            selected_bulan=b_num,
            selected_tahun=yr_num,
            selected_periode_str=periode_label,
            db_status=db_status,
        )
    )
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    return resp


@kader_bp.route("/kader/laporan/simpan", methods=["POST"])
@login_required
@role_required(["Kader"])
def simpan_arsip_laporan():
    """Menyimpan arsip laporan rekapitulasi ke database."""
    periode = request.form.get("periode", "Periode Berjalan").strip() or "Periode Berjalan"
    catatan = request.form.get("catatan", "").strip()
    kader = session.get("user_name", "Kader Posyandu")

    sukses, pesan, new_id = database.save_laporan(
        periode=periode,
        kelompok="Balita & Ibu Hamil",
        variabel="Antropometri WHO & Maternal",
        dibuat_oleh=kader,
        catatan=catatan,
    )

    if sukses:
        flash(f"Laporan {new_id} periode {periode} berhasil disimpan ke arsip!", "success")
    else:
        flash(pesan or "Gagal mengarsipkan laporan.", "danger")

    return redirect(url_for("kader.laporan_view"))


@kader_bp.route("/kader/laporan/serahkan/<id_laporan>", methods=["POST"])
@login_required
@role_required(["Kader"])
def serahkan_laporan_ke_puskesmas(id_laporan):
    """Memperbarui status penyerahan laporan ke Puskesmas."""
    sukses, pesan = database.update_status_laporan(id_laporan, status="Diserahkan ke Puskesmas")
    if sukses:
        flash(f"Laporan {id_laporan} berhasil diserahkan ke Puskesmas!", "success")
    else:
        flash(pesan or "Gagal memperbarui status penyerahan.", "danger")

    return redirect(url_for("kader.laporan_view"))


@kader_bp.route("/kader/edukasi/simpan", methods=["POST"])
@login_required
@role_required(["Kader"])
def simpan_edukasi():
    record_id = request.form.get("id", "").strip()
    ok, message = database.save_edukasi_content(
        str(session.get("user_id", "")),
        {
            "judul": request.form.get("judul", ""),
            "kategori": request.form.get("kategori", ""),
            "ringkasan": request.form.get("ringkasan", ""),
            "konten": request.form.get("konten", ""),
        },
        record_id=record_id,
        idempotency_key=request.form.get("submission_id", ""),
    )
    flash(message, "success" if ok else "danger")
    return redirect(url_for("shared.edukasi_view"))


@kader_bp.route("/kader/edukasi/<int:record_id>/hapus", methods=["POST"])
@login_required
@role_required(["Kader"])
def hapus_edukasi(record_id):
    ok, message = database.delete_edukasi_content(str(session.get("user_id", "")), str(record_id))
    flash(message, "success" if ok else "danger")
    return redirect(url_for("shared.edukasi_view"))
