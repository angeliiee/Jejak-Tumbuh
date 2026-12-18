"""
Blueprint Route Bersama: Pusat Edukasi, Kalender Kegiatan, dan Ekspor Laporan PDF/Excel.
"""
import calendar as calendar_module
from datetime import date
import sys
import uuid
from flask import Blueprint, current_app, flash, redirect, render_template, request, send_file, session, url_for
import pandas as pd

from backend.decorators import login_required, role_required
import database
from services.dashboard_service import collect_calendar_events
from services.export_utils import generate_excel_report, generate_pdf_report
from services.report_service import (
    calculate_rekap_stats,
    build_custom_visualization,
    filter_frames_by_period,
    format_report_error,
    report_requires_supabase,
)

shared_bp = Blueprint("shared", __name__)


def _resolve_app_hook(attr_name: str, fallback):
    """Mendukung patching pada modul app (untuk kompatibilitas pengujian) tanpa circular import."""
    app_mod = sys.modules.get("app")
    if app_mod is not None and hasattr(app_mod, attr_name):
        return getattr(app_mod, attr_name)
    return fallback


@shared_bp.route("/laporan/ekspor/excel")
@login_required
@role_required(["Kader"])
def ekspor_excel():
    """Ekspor laporan lengkap ke format Excel (.xlsx)."""
    sel_bulan = request.args.get("bulan", "")
    sel_tahun = request.args.get("tahun", "")

    try:
        use_supabase = report_requires_supabase()
        b_df = database.get_pemeriksaan_balita(require_supabase=use_supabase)
        i_df = database.get_pemeriksaan_ibu(require_supabase=use_supabase)
    except Exception as exc:
        current_app.logger.exception("Gagal membaca data untuk ekspor Excel Posyandu")
        flash(f"Ekspor Excel gagal: {format_report_error(exc)}", "danger")
        return redirect(url_for("kader.laporan_view", bulan=sel_bulan, tahun=sel_tahun))

    b_df, i_df, periode_label, _, _ = filter_frames_by_period(
        b_df, i_df, sel_bulan, sel_tahun, underscore=True
    )

    if b_df.empty and i_df.empty:
        source_label = "Supabase" if use_supabase else "lokal"
        flash(f"Tidak ada data pemeriksaan {source_label} untuk periode yang dipilih; Excel tidak dibuat.", "info")
        return redirect(url_for("kader.laporan_view", bulan=sel_bulan, tahun=sel_tahun))

    try:
        rekap_fn = _resolve_app_hook("_calculate_rekap_stats", calculate_rekap_stats)
        excel_fn = _resolve_app_hook("generate_excel_report", generate_excel_report)
        rekap_stats = rekap_fn(b_df, i_df)
        custom_visualization = build_custom_visualization(
            b_df,
            i_df,
            request.args.get("visual_dataset", "balita"),
            request.args.get("visual_x", "status_gizi"),
            request.args.get("visual_y", ""),
        )
        buf = excel_fn(
            periode_label.replace("_", " "),
            b_df,
            i_df,
            rekap_stats,
            custom_visualization=custom_visualization,
        )
        if not buf or buf.read(4) != b"PK\x03\x04":
            raise ValueError("Generator tidak menghasilkan berkas Excel yang valid.")
        buf.seek(0)
    except Exception as exc:
        current_app.logger.exception("Gagal membuat Excel laporan Posyandu")
        flash(f"Ekspor Excel gagal: {exc}", "danger")
        return redirect(url_for("kader.laporan_view", bulan=sel_bulan, tahun=sel_tahun))

    filename = f"Laporan_Posyandu_{periode_label}.xlsx"
    return send_file(
        buf,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        max_age=0,
    )


@shared_bp.route("/laporan/ekspor/pdf")
@login_required
@role_required(["Kader"])
def ekspor_pdf():
    """Menghasilkan dan mengunduh PDF resmi laporan posyandu."""
    sel_bulan = request.args.get("bulan", "")
    sel_tahun = request.args.get("tahun", "")

    try:
        use_supabase = report_requires_supabase()
        b_df = database.get_pemeriksaan_balita(require_supabase=use_supabase)
        i_df = database.get_pemeriksaan_ibu(require_supabase=use_supabase)

        b_df, i_df, periode_label, _, _ = filter_frames_by_period(
            b_df, i_df, sel_bulan, sel_tahun, underscore=False
        )

        if b_df.empty and i_df.empty:
            source_label = "Supabase" if use_supabase else "lokal"
            flash(f"Tidak ada data pemeriksaan {source_label} untuk periode yang dipilih; PDF tidak dibuat.", "info")
            return redirect(url_for("kader.laporan_view", bulan=sel_bulan, tahun=sel_tahun))

        rekap_fn = _resolve_app_hook("_calculate_rekap_stats", calculate_rekap_stats)
        pdf_fn = _resolve_app_hook("generate_pdf_report", generate_pdf_report)
        rekap_stats = rekap_fn(b_df, i_df)
        custom_visualization = build_custom_visualization(
            b_df,
            i_df,
            request.args.get("visual_dataset", "balita"),
            request.args.get("visual_x", "status_gizi"),
            request.args.get("visual_y", ""),
        )
        buf = pdf_fn(
            periode_label,
            b_df,
            i_df,
            rekap_stats,
            dibuat_oleh=session.get("user_name", "Kader Posyandu"),
            custom_visualization=custom_visualization,
        )
        if not buf or buf.read(4) != b"%PDF":
            raise ValueError("Generator tidak menghasilkan berkas PDF yang valid.")
        buf.seek(0)
    except Exception as exc:
        current_app.logger.exception("Gagal membuat PDF laporan Posyandu")
        err_text = format_report_error(exc)
        flash(f"Ekspor PDF gagal: {err_text}", "danger")
        return redirect(url_for("kader.laporan_view", bulan=sel_bulan, tahun=sel_tahun))

    return send_file(
        buf,
        as_attachment=True,
        download_name=f"Laporan_Posyandu_{periode_label.replace(' ', '_')}.pdf",
        mimetype="application/pdf",
        max_age=0,
    )


@shared_bp.route("/edukasi")
@login_required
def edukasi_view():
    """Pusat edukasi kesehatan posyandu tersaring sesuai peran (Balita, Ibu Hamil, Umum)."""
    role = session.get("user_role")
    user_id = str(session.get("user_id", ""))
    records, edukasi_error = database.get_edukasi_records(role=role)
    all_role_articles = database.filter_edukasi_by_role(records or [], role=role)

    if role == "Orang Tua Balita":
        allowed_filter_tabs = ["Balita", "Umum"]
    elif role == "Ibu Hamil":
        allowed_filter_tabs = ["Ibu Hamil", "Umum"]
    else:
        allowed_filter_tabs = ["Balita", "Ibu Hamil", "Umum"]

    raw_kategori = request.args.get("kategori", "").strip()
    allowed_map = {cat.casefold(): cat for cat in allowed_filter_tabs}
    if role == "Kader" and any(str(row.get("kategori") or "").strip().casefold() == "gizi" for row in all_role_articles):
        allowed_map["gizi"] = "Gizi"
        allowed_filter_tabs.append("Gizi")
    selected_kategori = allowed_map.get(raw_kategori.casefold(), "")

    dynamic_articles = database.filter_edukasi_by_role(
        all_role_articles, role=role, category_filter=selected_kategori
    )
    builtin_articles = database.get_builtin_edukasi_cards(
        role=role, category_filter=selected_kategori
    )

    owned_articles = (
        [row for row in all_role_articles if database.is_edukasi_owned_by(user_id, row)]
        if role == "Kader"
        else []
    )
    edit_id = request.args.get("ubah", "")
    edit_article = next((row for row in owned_articles if str(row.get("id")) == edit_id), None)
    return render_template(
        "edukasi.html",
        active_page="edukasi",
        builtin_articles=builtin_articles,
        dynamic_articles=dynamic_articles,
        owned_articles=owned_articles,
        edit_article=edit_article,
        allowed_filter_tabs=allowed_filter_tabs,
        selected_kategori=selected_kategori,
        submission_id=uuid.uuid4().hex,
        edukasi_error=edukasi_error if role == "Kader" else "",
    )


@shared_bp.route("/kegiatan")
@login_required
@role_required(["Kader", "Orang Tua Balita", "Ibu Hamil"])
def kegiatan_view():
    """Kalender jadwal kontrol dari tanggal kunjungan berikutnya yang tersimpan."""
    today = date.today()
    try:
        year = int(request.args.get("tahun", today.year))
        month = int(request.args.get("bulan", today.month))
        if not 1 <= month <= 12 or not 2000 <= year <= 2100:
            raise ValueError
    except (TypeError, ValueError):
        year, month = today.year, today.month

    role = session.get("user_role")
    user_id = str(session.get("user_id", ""))
    participant_ids = set()
    participant_names = {}

    if role == "Kader":
        participants = database.get_all_peserta()
        if not participants.empty and "id_peserta" in participants:
            clean_ids = participants["id_peserta"].dropna().astype(str).str.strip().str.upper()
            participant_ids.update(pid for pid in clean_ids if pid)
            if "nama" in participants:
                participant_names = {
                    pid: nama
                    for pid, nama in zip(clean_ids, participants["nama"].fillna(""))
                    if pid
                }
        balita_df = database.get_pemeriksaan_balita()
        ibu_df = database.get_pemeriksaan_ibu()
    elif role == "Orang Tua Balita":
        children = database.get_children_by_parent_user_id(user_id)
        parent_record_id = str(session.get("id_peserta", "")).strip().upper()
        if children.empty and parent_record_id:
            all_participants = database.get_all_peserta()
            if not all_participants.empty and {"id_orang_tua", "jenis_peserta"}.issubset(all_participants.columns):
                children = all_participants[
                    (all_participants["id_orang_tua"].astype(str).str.strip().str.upper() == parent_record_id)
                    & (all_participants["jenis_peserta"].astype(str).str.strip() == "Balita")
                ]
        if not children.empty and "id_peserta" in children:
            clean_ids = children["id_peserta"].dropna().astype(str).str.strip().str.upper()
            participant_ids.update(pid for pid in clean_ids if pid)
            if "nama" in children:
                participant_names = {
                    pid: nama
                    for pid, nama in zip(clean_ids, children["nama"].fillna(""))
                    if pid
                }
        balita_df = database.get_pemeriksaan_balita()
        ibu_df = pd.DataFrame()
    else:
        ibu = database.get_peserta_by_user_id(user_id)
        ibu_id = str((ibu or {}).get("id_peserta") or session.get("id_peserta", "")).strip().upper()
        if ibu_id:
            participant_ids.add(ibu_id)
            participant_names[ibu_id] = (ibu or {}).get("nama", session.get("user_name", "Ibu Hamil"))
        ibu_df = database.get_pemeriksaan_by_peserta(ibu_id) if ibu_id else pd.DataFrame()
        balita_df = pd.DataFrame()

    events = collect_calendar_events(
        balita_df, "Pemeriksaan Balita", participant_ids, participant_names, today=today
    ) + collect_calendar_events(
        ibu_df, "Pemeriksaan Ibu Hamil", participant_ids, participant_names, today=today
    )
    events.sort(key=lambda item: (item["date"], item["name"]))
    month_events = [event for event in events if event["date"].year == year and event["date"].month == month]
    month_days = {}
    for event in month_events:
        month_days.setdefault(event["date"].day, []).append(event)

    month_names = [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    ]
    previous_month = 12 if month == 1 else month - 1
    previous_year = year - 1 if month == 1 else year
    next_month = 1 if month == 12 else month + 1
    next_year = year + 1 if month == 12 else year

    return render_template(
        "kegiatan.html",
        active_page="kegiatan",
        month_name=month_names[month - 1],
        month=month,
        year=year,
        weeks=calendar_module.monthcalendar(year, month),
        month_days=month_days,
        month_events=month_events,
        weekday_names=["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"],
        previous_month=previous_month,
        previous_year=previous_year,
        next_month=next_month,
        next_year=next_year,
        today=today,
        event_count=len(month_events),
    )
