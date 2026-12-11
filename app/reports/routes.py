"""Reporting and analytics queries, Chart.js datasets, PDF and CSV exports."""

from collections import defaultdict
import csv
from datetime import datetime, timedelta
from io import BytesIO, StringIO

from flask import Response, render_template, request
from flask_login import login_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import (
    Doctor,
    Medicine,
    MedicineBatch,
    MedicineDistribution,
    Patient,
    Visit,
    local_today,
)
from app.reports import reports_bp
from app.utils import get_health_centre_info, log_audit, role_required

REPORT_TYPES = [
    ("visits_daily", "Daily Patient Visits"),
    ("visits_weekly", "Weekly Patient Visits"),
    ("visits_monthly", "Monthly Patient Visits"),
    ("visits_department", "Department-wise Patient Visits"),
    ("visits_category", "Student & Staff Visit Statistics"),
    ("doctor_stats", "Doctor Consultation Statistics"),
    ("diagnosis_stats", "Diagnosis Category Statistics"),
    ("medicine_stock", "Medicine Stock Report"),
    ("medicine_distribution", "Medicine Distribution Report"),
    ("expired_medicines", "Expired Medicine Report"),
    ("low_stock", "Low-Stock Medicine Report"),
]


def _sanitize_csv_cell(value) -> str:
    """Prevent spreadsheet formula injection in exported CSV cells."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _parse_dates():
    today = local_today()
    default_start = today - timedelta(days=30)
    s_str = request.args.get("start_date", "").strip()
    e_str = request.args.get("end_date", "").strip()

    try:
        start_date = datetime.strptime(s_str, "%Y-%m-%d").date() if s_str else default_start
    except ValueError:
        start_date = default_start

    try:
        end_date = datetime.strptime(e_str, "%Y-%m-%d").date() if e_str else today
    except ValueError:
        end_date = today

    if end_date < start_date:
        start_date, end_date = end_date, start_date

    return start_date, end_date


def _build_report_data(report_type: str, start_date, end_date) -> dict:
    """Compute headers, rows, chart labels/values, and summary from real DB data."""
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time())
    title_map = dict(REPORT_TYPES)
    title = title_map.get(report_type, "Daily Patient Visits")

    headers = []
    rows = []
    chart_labels = []
    chart_values = []
    chart_type = "bar"

    if report_type == "visits_daily":
        chart_type = "line"
        visits = (
            Visit.query.filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
            .order_by(Visit.visit_datetime.asc())
            .all()
        )
        counts = defaultdict(int)
        for v in visits:
            counts[v.visit_datetime.date()] += 1
        headers = ["Date", "Total Visits", "Scheduled", "Walk-in"]
        cur = start_date
        while cur <= end_date:
            day_visits = [v for v in visits if v.visit_datetime.date() == cur]
            if day_visits or (end_date - start_date).days <= 31:
                sched = sum(1 for v in day_visits if v.visit_mode == "Scheduled")
                walk = sum(1 for v in day_visits if v.visit_mode == "Walk-in")
                rows.append([cur.strftime("%d-%b-%Y"), len(day_visits), sched, walk])
                chart_labels.append(cur.strftime("%d %b"))
                chart_values.append(len(day_visits))
            cur += timedelta(days=1)

    elif report_type == "visits_weekly":
        visits = (
            Visit.query.filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
            .order_by(Visit.visit_datetime.asc())
            .all()
        )
        buckets = defaultdict(int)
        for v in visits:
            iso = v.visit_datetime.isocalendar()
            buckets[(iso.year, iso.week)] += 1
        headers = ["ISO Year", "Week #", "Total Visits"]
        for (yr, wk), cnt in sorted(buckets.items()):
            rows.append([yr, f"Week {wk}", cnt])
            chart_labels.append(f"{yr}-W{wk:02d}")
            chart_values.append(cnt)

    elif report_type == "visits_monthly":
        visits = (
            Visit.query.filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
            .order_by(Visit.visit_datetime.asc())
            .all()
        )
        buckets = defaultdict(int)
        for v in visits:
            buckets[(v.visit_datetime.year, v.visit_datetime.month)] += 1
        headers = ["Month", "Total Visits"]
        for (yr, mo), cnt in sorted(buckets.items()):
            label = datetime(yr, mo, 1).strftime("%b %Y")
            rows.append([label, cnt])
            chart_labels.append(label)
            chart_values.append(cnt)

    elif report_type == "visits_department":
        visits = (
            Visit.query.join(Patient)
            .filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
            .all()
        )
        buckets = defaultdict(int)
        for v in visits:
            buckets[v.patient.department or "Unspecified"] += 1
        headers = ["Department", "Total Visits"]
        for dept, cnt in sorted(buckets.items(), key=lambda x: x[1], reverse=True):
            rows.append([dept, cnt])
            chart_labels.append(dept)
            chart_values.append(cnt)

    elif report_type == "visits_category":
        chart_type = "doughnut"
        visits = (
            Visit.query.join(Patient)
            .filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
            .all()
        )
        buckets = defaultdict(int)
        for v in visits:
            buckets[v.patient.category] += 1
        headers = ["Patient Category", "Total Visits"]
        for cat, cnt in sorted(buckets.items(), key=lambda x: x[1], reverse=True):
            rows.append([cat, cnt])
            chart_labels.append(cat)
            chart_values.append(cnt)

    elif report_type == "doctor_stats":
        doctors = Doctor.query.order_by(Doctor.name.asc()).all()
        headers = ["Doctor Code", "Doctor Name", "Specialization", "Consultations", "Completed"]
        for d in doctors:
            doc_visits = Visit.query.filter(
                Visit.doctor_id == d.id,
                Visit.visit_datetime >= start_dt,
                Visit.visit_datetime <= end_dt,
            ).all()
            completed = sum(1 for v in doc_visits if v.consultation_status == "Completed")
            rows.append([d.doctor_code, d.name, d.specialization, len(doc_visits), completed])
            chart_labels.append(d.name)
            chart_values.append(len(doc_visits))

    elif report_type == "diagnosis_stats":
        chart_type = "doughnut"
        visits = Visit.query.filter(
            Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt
        ).all()
        buckets = defaultdict(int)
        for v in visits:
            buckets[v.diagnosis_category or "Uncategorized / Pending"] += 1
        headers = ["Diagnosis Category", "Cases"]
        for cat, cnt in sorted(buckets.items(), key=lambda x: x[1], reverse=True):
            rows.append([cat, cnt])
            chart_labels.append(cat)
            chart_values.append(cnt)

    elif report_type == "medicine_stock":
        meds = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
        headers = ["Code", "Medicine Name", "Category", "Unit", "Usable Stock", "Min Level", "Status"]
        for m in meds:
            status_lbl = "Low Stock" if m.is_low_stock else "Adequate"
            rows.append(
                [
                    m.medicine_code,
                    m.name,
                    m.category,
                    m.unit,
                    m.usable_stock,
                    m.minimum_stock_level,
                    status_lbl,
                ]
            )
            chart_labels.append(m.name[:22])
            chart_values.append(m.usable_stock)

    elif report_type == "medicine_distribution":
        dists = (
            MedicineDistribution.query.filter(
                MedicineDistribution.distribution_date >= start_dt,
                MedicineDistribution.distribution_date <= end_dt,
            )
            .order_by(MedicineDistribution.distribution_date.desc())
            .all()
        )
        med_totals = defaultdict(int)
        headers = ["Date", "Dist Code", "Patient", "Medicine", "Batch", "Qty", "Issued By"]
        for d in dists:
            med_totals[d.medicine.name] += d.quantity
            rows.append(
                [
                    d.distribution_date.strftime("%d-%b-%Y"),
                    d.distribution_code,
                    f"{d.patient.full_name} ({d.patient.patient_code})",
                    d.medicine.name,
                    d.batch.batch_number,
                    d.quantity,
                    d.distributed_by.full_name if d.distributed_by else "-",
                ]
            )
        for mname, total_q in sorted(med_totals.items(), key=lambda x: x[1], reverse=True)[:10]:
            chart_labels.append(mname[:22])
            chart_values.append(total_q)

    elif report_type == "expired_medicines":
        today = local_today()
        batches = (
            MedicineBatch.query.join(Medicine)
            .filter(MedicineBatch.expiry_date < today, MedicineBatch.quantity_available > 0)
            .order_by(MedicineBatch.expiry_date.asc())
            .all()
        )
        headers = ["Medicine Code", "Medicine Name", "Batch #", "Expiry Date", "Remaining Qty"]
        for b in batches:
            rows.append(
                [
                    b.medicine.medicine_code,
                    b.medicine.name,
                    b.batch_number,
                    b.expiry_date.strftime("%d-%b-%Y"),
                    b.quantity_available,
                ]
            )
            chart_labels.append(f"{b.medicine.name[:16]} ({b.batch_number})")
            chart_values.append(b.quantity_available)

    elif report_type == "low_stock":
        meds = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
        low = [m for m in meds if m.is_low_stock]
        headers = ["Code", "Medicine Name", "Category", "Usable Stock", "Minimum Level", "Deficit"]
        for m in low:
            deficit = max(0, m.minimum_stock_level - m.usable_stock)
            rows.append(
                [
                    m.medicine_code,
                    m.name,
                    m.category,
                    m.usable_stock,
                    m.minimum_stock_level,
                    deficit,
                ]
            )
            chart_labels.append(m.name[:22])
            chart_values.append(m.usable_stock)

    return {
        "report_type": report_type,
        "title": title,
        "headers": headers,
        "rows": rows,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "chart_type": chart_type,
    }


@reports_bp.route("/")
@login_required
@role_required("admin", "doctor")
def index():
    """Interactive reports & analytics view."""
    report_type = request.args.get("type", "visits_daily").strip()
    valid_keys = {k for k, _ in REPORT_TYPES}
    if report_type not in valid_keys:
        report_type = "visits_daily"

    start_date, end_date = _parse_dates()
    data = _build_report_data(report_type, start_date, end_date)

    return render_template(
        "reports/index.html",
        report_types=REPORT_TYPES,
        start_date=start_date,
        end_date=end_date,
        data=data,
    )


@reports_bp.route("/export/csv")
@login_required
@role_required("admin", "doctor")
def export_csv():
    """Export current filtered report to sanitized CSV."""
    report_type = request.args.get("type", "visits_daily").strip()
    start_date, end_date = _parse_dates()
    data = _build_report_data(report_type, start_date, end_date)

    sio = StringIO()
    writer = csv.writer(sio)
    writer.writerow([f"CHMS Report: {data['title']}"])
    writer.writerow([f"Period: {start_date} to {end_date}"])
    writer.writerow([])
    writer.writerow([_sanitize_csv_cell(h) for h in data["headers"]])
    for row in data["rows"]:
        writer.writerow([_sanitize_csv_cell(c) for c in row])

    log_audit(
        action="EXPORT_REPORT_CSV",
        entity_type="Report",
        entity_id=report_type,
        details=f"Exported CSV report '{report_type}' ({start_date} to {end_date})",
    )
    return Response(
        sio.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="chms_{report_type}.csv"'
        },
    )


@reports_bp.route("/export/pdf")
@login_required
@role_required("admin", "doctor")
def export_pdf():
    """Export current filtered report to ReportLab A4 PDF."""
    report_type = request.args.get("type", "visits_daily").strip()
    start_date, end_date = _parse_dates()
    data = _build_report_data(report_type, start_date, end_date)
    hc = get_health_centre_info()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{hc['health_centre_name']}</b>", styles["Title"]),
        Paragraph(f"{hc['college_name']} | {hc['phone']}", styles["Normal"]),
        Spacer(1, 4 * mm),
        Paragraph(f"<b>{data['title']}</b>", styles["Heading2"]),
        Paragraph(
            f"Reporting Period: {start_date.strftime('%d-%b-%Y')} to {end_date.strftime('%d-%b-%Y')}",
            styles["Normal"],
        ),
        Spacer(1, 4 * mm),
    ]

    if data["rows"]:
        table_data = [data["headers"]] + [
            [str(cell) for cell in row] for row in data["rows"]
        ]
        num_cols = len(data["headers"])
        col_width = (182 * mm) / max(1, num_cols)
        t = Table(table_data, colWidths=[col_width] * num_cols)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t)
    else:
        story.append(Paragraph("No records found for the selected period.", styles["Normal"]))

    doc.build(story)
    log_audit(
        action="EXPORT_REPORT_PDF",
        entity_type="Report",
        entity_id=report_type,
        details=f"Exported PDF report '{report_type}' ({start_date} to {end_date})",
    )
    return Response(
        buf.getvalue(),
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="chms_{report_type}.pdf"'
        },
    )
