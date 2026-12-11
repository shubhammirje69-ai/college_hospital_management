"""Patient management, search, medical profile, PDF export, and QR identification routes."""

from io import BytesIO

from flask import (
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.extensions import db
from app.models import Appointment, MedicineDistribution, Patient, Prescription, Visit
from app.patients import patients_bp
from app.patients.forms import DEPARTMENT_CHOICES, PatientForm
from app.utils import (
    generate_qr_base64,
    generate_qr_png_bytes,
    generate_sequence_code,
    get_health_centre_info,
    log_audit,
    role_required,
)


def _normalize_optional(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = val.strip()
    return cleaned if cleaned else None


def _qr_payload_for_patient(patient: Patient) -> str:
    """Return opaque URL containing only the random QR token (no medical or PII data)."""
    return url_for("patients.qr_scan", qr_token=patient.qr_token, _external=True)


@patients_bp.route("/")
@login_required
def list_patients():
    """Search, filter, sort, and paginate registered patients."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    department = request.args.get("department", "").strip()
    sort = request.args.get("sort", "newest").strip()
    page = request.args.get("page", 1, type=int)

    query = Patient.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Patient.patient_code.ilike(like))
            | (Patient.full_name.ilike(like))
            | (Patient.usn.ilike(like))
            | (Patient.employee_id.ilike(like))
            | (Patient.phone.ilike(like))
        )
    if category in Patient.CATEGORIES:
        query = query.filter(Patient.category == category)
    if department:
        query = query.filter(Patient.department == department)

    if sort == "name_asc":
        query = query.order_by(Patient.full_name.asc())
    elif sort == "oldest":
        query = query.order_by(Patient.registration_date.asc(), Patient.id.asc())
    else:
        query = query.order_by(Patient.registration_date.desc(), Patient.id.desc())

    pagination = query.paginate(page=page, per_page=12)
    departments = [d[0] for d in DEPARTMENT_CHOICES if d[0]]

    return render_template(
        "patients/list.html",
        pagination=pagination,
        patients=pagination.items,
        q=q,
        category=category,
        department=department,
        sort=sort,
        categories=Patient.CATEGORIES,
        departments=departments,
    )


@patients_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("admin", "receptionist")
def create_patient():
    """Register a new patient while preventing duplicate USN or Employee ID."""
    form = PatientForm()
    if form.validate_on_submit():
        usn = _normalize_optional(form.usn.data)
        if usn:
            usn = usn.upper()
            if Patient.query.filter(db.func.upper(Patient.usn) == usn).first():
                flash(f"A patient with USN '{usn}' is already registered.", "danger")
                return render_template("patients/form.html", form=form, is_edit=False), 409

        emp_id = _normalize_optional(form.employee_id.data)
        if emp_id:
            emp_id = emp_id.upper()
            if Patient.query.filter(db.func.upper(Patient.employee_id) == emp_id).first():
                flash(f"A patient with Employee ID '{emp_id}' is already registered.", "danger")
                return render_template("patients/form.html", form=form, is_edit=False), 409

        patient_code = generate_sequence_code("CHMS-P", Patient, "patient_code", width=4)
        patient = Patient(
            patient_code=patient_code,
            category=form.category.data,
            full_name=form.full_name.data.strip(),
            usn=usn if form.category.data == "Student" else None,
            employee_id=emp_id
            if form.category.data in ("Teaching Staff", "Non-Teaching Staff")
            else None,
            department=_normalize_optional(form.department.data),
            semester=form.semester.data if form.category.data == "Student" else None,
            phone=form.phone.data.strip(),
            email=_normalize_optional(form.email.data),
            date_of_birth=form.date_of_birth.data,
            gender=_normalize_optional(form.gender.data),
            blood_group=_normalize_optional(form.blood_group.data),
            allergies=_normalize_optional(form.allergies.data),
            address=_normalize_optional(form.address.data),
            emergency_contact_name=_normalize_optional(form.emergency_contact_name.data),
            emergency_contact_phone=_normalize_optional(form.emergency_contact_phone.data),
            registered_by_id=current_user.id,
        )
        db.session.add(patient)
        db.session.commit()

        log_audit(
            action="CREATE_PATIENT",
            entity_type="Patient",
            entity_id=patient.patient_code,
            details=f"Registered {patient.category} patient {patient.patient_code}",
        )
        flash(f"Patient '{patient.full_name}' registered with ID {patient.patient_code}.", "success")
        return redirect(url_for("patients.detail", patient_id=patient.id))

    return render_template("patients/form.html", form=form, is_edit=False)


@patients_bp.route("/<int:patient_id>")
@login_required
def detail(patient_id: int):
    """Display patient profile with role-scoped clinical history and QR badge."""
    patient = db.get_or_404(Patient, patient_id)
    can_view_clinical = current_user.has_role("admin", "doctor")

    visits = (
        patient.visits.order_by(Visit.visit_datetime.desc()).all()
        if can_view_clinical
        else patient.visits.order_by(Visit.visit_datetime.desc()).limit(10).all()
    )
    appointments = (
        patient.appointments.order_by(
            Appointment.appointment_date.desc(), Appointment.time_slot.desc()
        )
        .limit(10)
        .all()
    )
    prescriptions = (
        patient.prescriptions.order_by(Prescription.prescription_date.desc()).all()
        if can_view_clinical
        else []
    )
    distributions = (
        patient.distributions.order_by(MedicineDistribution.distribution_date.desc()).all()
        if can_view_clinical
        else []
    )

    if can_view_clinical:
        log_audit(
            action="VIEW_MEDICAL_HISTORY",
            entity_type="Patient",
            entity_id=patient.patient_code,
            details=f"Viewed medical profile for {patient.patient_code}",
        )

    qr_payload = _qr_payload_for_patient(patient)
    qr_b64 = generate_qr_base64(qr_payload)

    return render_template(
        "patients/detail.html",
        patient=patient,
        can_view_clinical=can_view_clinical,
        visits=visits,
        appointments=appointments,
        prescriptions=prescriptions,
        distributions=distributions,
        qr_b64=qr_b64,
        qr_payload=qr_payload,
    )


@patients_bp.route("/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin", "receptionist")
def edit_patient(patient_id: int):
    """Update patient details with duplicate identifier protection."""
    patient = db.get_or_404(Patient, patient_id)
    form = PatientForm(obj=patient)

    if form.validate_on_submit():
        usn = _normalize_optional(form.usn.data)
        if usn:
            usn = usn.upper()
            dup_usn = Patient.query.filter(
                db.func.upper(Patient.usn) == usn, Patient.id != patient.id
            ).first()
            if dup_usn:
                flash(f"Another patient already has USN '{usn}'.", "danger")
                return render_template("patients/form.html", form=form, is_edit=True, patient=patient), 409

        emp_id = _normalize_optional(form.employee_id.data)
        if emp_id:
            emp_id = emp_id.upper()
            dup_emp = Patient.query.filter(
                db.func.upper(Patient.employee_id) == emp_id, Patient.id != patient.id
            ).first()
            if dup_emp:
                flash(f"Another patient already has Employee ID '{emp_id}'.", "danger")
                return render_template("patients/form.html", form=form, is_edit=True, patient=patient), 409

        patient.category = form.category.data
        patient.full_name = form.full_name.data.strip()
        patient.usn = usn if form.category.data == "Student" else None
        patient.employee_id = (
            emp_id if form.category.data in ("Teaching Staff", "Non-Teaching Staff") else None
        )
        patient.department = _normalize_optional(form.department.data)
        patient.semester = form.semester.data if form.category.data == "Student" else None
        patient.phone = form.phone.data.strip()
        patient.email = _normalize_optional(form.email.data)
        patient.date_of_birth = form.date_of_birth.data
        patient.gender = _normalize_optional(form.gender.data)
        patient.blood_group = _normalize_optional(form.blood_group.data)
        patient.allergies = _normalize_optional(form.allergies.data)
        patient.address = _normalize_optional(form.address.data)
        patient.emergency_contact_name = _normalize_optional(form.emergency_contact_name.data)
        patient.emergency_contact_phone = _normalize_optional(form.emergency_contact_phone.data)

        db.session.commit()
        log_audit(
            action="UPDATE_PATIENT",
            entity_type="Patient",
            entity_id=patient.patient_code,
            details=f"Updated patient profile {patient.patient_code}",
        )
        flash("Patient details updated successfully.", "success")
        return redirect(url_for("patients.detail", patient_id=patient.id))

    return render_template("patients/form.html", form=form, is_edit=True, patient=patient)


@patients_bp.route("/<int:patient_id>/qr.png")
@login_required
def download_qr(patient_id: int):
    """Serve downloadable PNG QR code containing only an opaque identifier URL."""
    patient = db.get_or_404(Patient, patient_id)
    png_bytes = generate_qr_png_bytes(_qr_payload_for_patient(patient))
    return Response(
        png_bytes,
        mimetype="image/png",
        headers={
            "Content-Disposition": f'inline; filename="{patient.patient_code}_qr.png"'
        },
    )


@patients_bp.route("/scan/<string:qr_token>")
@login_required
def qr_scan(qr_token: str):
    """Resolve opaque QR token after authentication and open authorized patient profile."""
    patient = Patient.query.filter_by(qr_token=qr_token).first()
    if patient is None:
        flash("Invalid or unrecognized patient QR token.", "danger")
        return redirect(url_for("patients.qr_scanner"))

    log_audit(
        action="QR_SCAN_LOOKUP",
        entity_type="Patient",
        entity_id=patient.patient_code,
        details=f"Resolved patient QR token for {patient.patient_code}",
    )
    return redirect(url_for("patients.detail", patient_id=patient.id))


@patients_bp.route("/qr-scanner", methods=["GET", "POST"])
@login_required
def qr_scanner():
    """Staff QR code & quick-identifier lookup terminal (supports token URL, code, or USN)."""
    lookup_error = None
    if request.method == "POST":
        raw_input = (request.form.get("scan_value") or "").strip()
        if not raw_input:
            lookup_error = "Please enter or scan a QR token, Patient ID, or USN."
        else:
            token = raw_input
            if "/patients/scan/" in raw_input:
                token = raw_input.rstrip("/").split("/patients/scan/")[-1].strip()

            patient = (
                Patient.query.filter(
                    (Patient.qr_token == token)
                    | (db.func.upper(Patient.patient_code) == raw_input.upper())
                    | (db.func.upper(Patient.usn) == raw_input.upper())
                    | (db.func.upper(Patient.employee_id) == raw_input.upper())
                ).first()
            )
            if patient:
                log_audit(
                    action="QR_SCAN_LOOKUP",
                    entity_type="Patient",
                    entity_id=patient.patient_code,
                    details=f"Staff lookup opened profile {patient.patient_code}",
                )
                return redirect(url_for("patients.detail", patient_id=patient.id))
            lookup_error = f"No patient matched '{raw_input}'."

    return render_template("patients/qr_scanner.html", lookup_error=lookup_error)


@patients_bp.route("/<int:patient_id>/summary.pdf")
@login_required
@role_required("admin", "doctor")
def export_summary_pdf(patient_id: int):
    """Generate authorized clinical summary PDF for a patient."""
    patient = db.get_or_404(Patient, patient_id)
    hc = get_health_centre_info()
    visits = patient.visits.order_by(Visit.visit_datetime.desc()).limit(20).all()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{hc['health_centre_name']}</b>", styles["Title"]),
        Paragraph(f"{hc['college_name']} | {hc['phone']}", styles["Normal"]),
        Spacer(1, 6 * mm),
        Paragraph("<b>CONFIDENTIAL PATIENT MEDICAL RECORD SUMMARY</b>", styles["Heading2"]),
        Spacer(1, 3 * mm),
    ]

    info_rows = [
        ["Patient ID", patient.patient_code, "Category", patient.category],
        ["Full Name", patient.full_name, "USN / Emp ID", patient.identifier_display],
        ["Department", patient.department or "-", "Phone", patient.phone],
        ["Gender / DOB", f"{patient.gender or '-'} / {patient.date_of_birth or '-'}", "Blood Group", patient.blood_group or "-"],
        ["Allergies", patient.allergies or "None recorded", "Emergency Contact", f"{patient.emergency_contact_name or '-'} ({patient.emergency_contact_phone or '-'})"],
    ]
    info_table = Table(info_rows, colWidths=[34 * mm, 56 * mm, 34 * mm, 50 * mm])
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([info_table, Spacer(1, 6 * mm)])
    story.append(Paragraph("<b>Consultation & Visit History</b>", styles["Heading3"]))
    story.append(Spacer(1, 2 * mm))

    if visits:
        visit_rows = [["Date", "Visit Code", "Doctor", "Complaint", "Diagnosis"]]
        for v in visits:
            visit_rows.append(
                [
                    v.visit_datetime.strftime("%d-%b-%Y"),
                    v.visit_code,
                    v.doctor.name if v.doctor else "-",
                    (v.chief_complaint or "")[:40],
                    (v.diagnosis or "Pending")[:45],
                ]
            )
        vt = Table(visit_rows, colWidths=[24 * mm, 32 * mm, 36 * mm, 40 * mm, 42 * mm])
        vt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(vt)
    else:
        story.append(Paragraph("No visits recorded for this patient.", styles["Normal"]))

    doc.build(story)
    log_audit(
        action="EXPORT_PATIENT_PDF",
        entity_type="Patient",
        entity_id=patient.patient_code,
        details=f"Downloaded patient clinical summary PDF for {patient.patient_code}",
    )

    return Response(
        buf.getvalue(),
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{patient.patient_code}_summary.pdf"'
        },
    )
