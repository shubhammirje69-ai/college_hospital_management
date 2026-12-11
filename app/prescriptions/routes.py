"""Digital prescription creation, finalization, amendment history, and A4 PDF export."""

from datetime import datetime
from io import BytesIO
import json

from flask import Response, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.extensions import db
from app.models import (
    Doctor,
    Medicine,
    Patient,
    Prescription,
    PrescriptionAmendment,
    PrescriptionItem,
    Visit,
)
from app.prescriptions import prescriptions_bp
from app.prescriptions.forms import PrescriptionAmendForm, PrescriptionForm
from app.utils import generate_sequence_code, get_health_centre_info, log_audit, role_required


def _extract_prescription_items_from_request() -> list[dict]:
    """Parse parallel arrays of medicine line items from POST form data."""
    med_ids = request.form.getlist("item_medicine_id[]")
    med_names = request.form.getlist("item_medicine_name[]")
    dosages = request.form.getlist("item_dosage[]")
    frequencies = request.form.getlist("item_frequency[]")
    durations = request.form.getlist("item_duration[]")
    quantities = request.form.getlist("item_quantity[]")
    instructions_list = request.form.getlist("item_instructions[]")

    items = []
    for idx in range(len(med_names)):
        name = (med_names[idx] or "").strip()
        dosage = (dosages[idx] if idx < len(dosages) else "").strip()
        freq = (frequencies[idx] if idx < len(frequencies) else "").strip()
        dur = (durations[idx] if idx < len(durations) else "").strip()
        instr = (instructions_list[idx] if idx < len(instructions_list) else "").strip()
        raw_mid = (med_ids[idx] if idx < len(med_ids) else "").strip()
        raw_qty = (quantities[idx] if idx < len(quantities) else "1").strip()

        if not name and not raw_mid:
            continue

        med_id = int(raw_mid) if raw_mid.isdigit() and int(raw_mid) > 0 else None
        if med_id and not name:
            med_obj = db.session.get(Medicine, med_id)
            if med_obj:
                name = med_obj.name

        try:
            qty = max(1, int(raw_qty))
        except ValueError:
            qty = 1

        if not name or not dosage or not freq or not dur:
            raise ValueError(
                "Every medicine row must include Medicine Name, Dosage, Frequency, and Duration."
            )

        items.append(
            {
                "medicine_id": med_id,
                "medicine_name": name[:150],
                "dosage": dosage[:60],
                "frequency": freq[:60],
                "duration": dur[:60],
                "quantity": qty,
                "instructions": instr[:255] if instr else None,
            }
        )
    return items


def _snapshot_prescription(rx: Prescription) -> str:
    """Serialize prescription state into immutable JSON for amendment tracking."""
    data = {
        "version": rx.version,
        "diagnosis": rx.diagnosis,
        "general_instructions": rx.general_instructions,
        "items": [
            {
                "medicine_id": item.medicine_id,
                "medicine_name": item.medicine_name,
                "dosage": item.dosage,
                "frequency": item.frequency,
                "duration": item.duration,
                "quantity": item.quantity,
                "instructions": item.instructions,
            }
            for item in rx.items
        ],
    }
    return json.dumps(data, ensure_ascii=False)


@prescriptions_bp.route("/")
@login_required
@role_required("admin", "doctor")
def list_prescriptions():
    """Search and filter digital prescriptions."""
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Prescription.query.join(Patient).join(Doctor)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Prescription.prescription_code.ilike(like))
            | (Patient.full_name.ilike(like))
            | (Patient.patient_code.ilike(like))
            | (Patient.usn.ilike(like))
            | (Prescription.diagnosis.ilike(like))
        )
    if status in ("Draft", "Finalized"):
        query = query.filter(Prescription.status == status)

    pagination = query.order_by(Prescription.prescription_date.desc()).paginate(
        page=page, per_page=12
    )
    return render_template(
        "prescriptions/list.html",
        pagination=pagination,
        prescriptions=pagination.items,
        q=q,
        status=status,
    )


@prescriptions_bp.route("/new/<int:visit_id>", methods=["GET", "POST"])
@login_required
@role_required("admin", "doctor")
def create_prescription(visit_id: int):
    """Create a multi-medicine digital prescription for a patient visit."""
    visit = db.get_or_404(Visit, visit_id)
    medicines = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
    form = PrescriptionForm()

    if request.method == "GET":
        form.diagnosis.data = visit.diagnosis or ""
        form.general_instructions.data = visit.treatment_notes or ""

    if form.validate_on_submit():
        try:
            items = _extract_prescription_items_from_request()
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template(
                "prescriptions/form.html",
                form=form,
                visit=visit,
                medicines=medicines,
                existing_items=[],
                is_edit=False,
            ), 400

        if not items:
            flash("Please add at least one medicine to the prescription.", "danger")
            return render_template(
                "prescriptions/form.html",
                form=form,
                visit=visit,
                medicines=medicines,
                existing_items=[],
                is_edit=False,
            ), 400

        finalize_now = request.form.get("action_mode") == "finalize"
        rx = Prescription(
            prescription_code=generate_sequence_code(
                "RX", Prescription, "prescription_code", with_date=True, width=4
            ),
            visit_id=visit.id,
            patient_id=visit.patient_id,
            doctor_id=visit.doctor_id,
            diagnosis=form.diagnosis.data.strip(),
            general_instructions=(
                form.general_instructions.data.strip()
                if form.general_instructions.data
                else None
            ),
            status="Finalized" if finalize_now else "Draft",
            finalized_at=datetime.now() if finalize_now else None,
            finalized_by_id=current_user.id if finalize_now else None,
            version=1,
        )
        db.session.add(rx)
        db.session.flush()

        for item in items:
            db.session.add(PrescriptionItem(prescription_id=rx.id, **item))

        if not visit.diagnosis:
            visit.diagnosis = rx.diagnosis
        if finalize_now and visit.consultation_status != "Completed":
            visit.consultation_status = "Completed"
            if visit.appointment:
                visit.appointment.status = "Completed"

        db.session.commit()
        log_audit(
            action="FINALIZE_PRESCRIPTION" if finalize_now else "CREATE_PRESCRIPTION_DRAFT",
            entity_type="Prescription",
            entity_id=rx.prescription_code,
            details=f"Created prescription {rx.prescription_code} ({rx.status}) for visit {visit.visit_code}",
        )
        flash(
            f"Prescription {rx.prescription_code} saved as {rx.status}.",
            "success",
        )
        return redirect(url_for("prescriptions.detail", rx_id=rx.id))

    return render_template(
        "prescriptions/form.html",
        form=form,
        visit=visit,
        medicines=medicines,
        existing_items=[],
        is_edit=False,
    )


@prescriptions_bp.route("/<int:rx_id>")
@login_required
@role_required("admin", "doctor")
def detail(rx_id: int):
    """Display A4-ready prescription view with amendment history."""
    rx = db.get_or_404(Prescription, rx_id)
    parsed_amendments = []
    for amend in rx.amendments:
        parsed_amendments.append(
            {
                "record": amend,
                "previous": json.loads(amend.previous_snapshot),
                "new": json.loads(amend.new_snapshot),
            }
        )
    return render_template(
        "prescriptions/detail.html", rx=rx, parsed_amendments=parsed_amendments
    )


@prescriptions_bp.route("/<int:rx_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin", "doctor")
def edit_prescription(rx_id: int):
    """Edit an unfinalized draft prescription; finalized ones require formal amendment."""
    rx = db.get_or_404(Prescription, rx_id)
    if rx.is_finalized:
        flash(
            "Finalized prescriptions cannot be directly edited. Use 'Amend Prescription' to record a versioned correction.",
            "warning",
        )
        return redirect(url_for("prescriptions.amend_prescription", rx_id=rx.id))

    medicines = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
    form = PrescriptionForm(obj=rx)

    if form.validate_on_submit():
        try:
            items = _extract_prescription_items_from_request()
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template(
                "prescriptions/form.html",
                form=form,
                visit=rx.visit,
                medicines=medicines,
                existing_items=rx.items,
                is_edit=True,
                rx=rx,
            ), 400

        if not items:
            flash("Prescription must contain at least one medicine.", "danger")
            return render_template(
                "prescriptions/form.html",
                form=form,
                visit=rx.visit,
                medicines=medicines,
                existing_items=rx.items,
                is_edit=True,
                rx=rx,
            ), 400

        finalize_now = request.form.get("action_mode") == "finalize"
        rx.diagnosis = form.diagnosis.data.strip()
        rx.general_instructions = (
            form.general_instructions.data.strip()
            if form.general_instructions.data
            else None
        )
        rx.items.clear()
        db.session.flush()
        for item in items:
            db.session.add(PrescriptionItem(prescription_id=rx.id, **item))

        if finalize_now:
            rx.status = "Finalized"
            rx.finalized_at = datetime.now()
            rx.finalized_by_id = current_user.id

        db.session.commit()
        log_audit(
            action="FINALIZE_PRESCRIPTION" if finalize_now else "UPDATE_PRESCRIPTION_DRAFT",
            entity_type="Prescription",
            entity_id=rx.prescription_code,
            details=f"Updated prescription {rx.prescription_code} (status={rx.status})",
        )
        flash(f"Prescription {rx.prescription_code} updated ({rx.status}).", "success")
        return redirect(url_for("prescriptions.detail", rx_id=rx.id))

    return render_template(
        "prescriptions/form.html",
        form=form,
        visit=rx.visit,
        medicines=medicines,
        existing_items=rx.items,
        is_edit=True,
        rx=rx,
    )


@prescriptions_bp.route("/<int:rx_id>/finalize", methods=["POST"])
@login_required
@role_required("admin", "doctor")
def finalize_prescription(rx_id: int):
    """Finalize a draft prescription, locking it against silent edits."""
    rx = db.get_or_404(Prescription, rx_id)
    if rx.is_finalized:
        flash("Prescription is already finalized.", "info")
        return redirect(url_for("prescriptions.detail", rx_id=rx.id))

    if not rx.items:
        flash("Cannot finalize an empty prescription.", "danger")
        return redirect(url_for("prescriptions.edit_prescription", rx_id=rx.id)), 400

    rx.status = "Finalized"
    rx.finalized_at = datetime.now()
    rx.finalized_by_id = current_user.id
    db.session.commit()

    log_audit(
        action="FINALIZE_PRESCRIPTION",
        entity_type="Prescription",
        entity_id=rx.prescription_code,
        details=f"Finalized prescription {rx.prescription_code}",
    )
    flash(f"Prescription {rx.prescription_code} finalized.", "success")
    return redirect(url_for("prescriptions.detail", rx_id=rx.id))


@prescriptions_bp.route("/<int:rx_id>/amend", methods=["GET", "POST"])
@login_required
@role_required("admin", "doctor")
def amend_prescription(rx_id: int):
    """Record a versioned amendment on a finalized prescription with immutable history."""
    rx = db.get_or_404(Prescription, rx_id)
    if not rx.is_finalized:
        return redirect(url_for("prescriptions.edit_prescription", rx_id=rx.id))

    medicines = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
    form = PrescriptionAmendForm(obj=rx)

    if form.validate_on_submit():
        try:
            items = _extract_prescription_items_from_request()
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template(
                "prescriptions/amend.html",
                form=form,
                rx=rx,
                medicines=medicines,
            ), 400

        if not items:
            flash("Amended prescription must contain at least one medicine.", "danger")
            return render_template(
                "prescriptions/amend.html",
                form=form,
                rx=rx,
                medicines=medicines,
            ), 400

        prev_snap = _snapshot_prescription(rx)
        rx.version += 1
        rx.diagnosis = form.diagnosis.data.strip()
        rx.general_instructions = (
            form.general_instructions.data.strip()
            if form.general_instructions.data
            else None
        )
        rx.items.clear()
        db.session.flush()
        for item in items:
            db.session.add(PrescriptionItem(prescription_id=rx.id, **item))
        db.session.flush()

        new_snap = _snapshot_prescription(rx)
        amendment = PrescriptionAmendment(
            prescription_id=rx.id,
            version_number=rx.version,
            amended_by_id=current_user.id,
            reason=form.reason.data.strip(),
            previous_snapshot=prev_snap,
            new_snapshot=new_snap,
        )
        db.session.add(amendment)
        db.session.commit()

        log_audit(
            action="AMEND_PRESCRIPTION",
            entity_type="Prescription",
            entity_id=rx.prescription_code,
            details=f"Amended {rx.prescription_code} to v{rx.version}: {amendment.reason}",
        )
        flash(
            f"Recorded formal amendment v{rx.version} for {rx.prescription_code}.",
            "success",
        )
        return redirect(url_for("prescriptions.detail", rx_id=rx.id))

    return render_template(
        "prescriptions/amend.html",
        form=form,
        rx=rx,
        medicines=medicines,
    )


@prescriptions_bp.route("/<int:rx_id>/pdf")
@login_required
@role_required("admin", "doctor")
def export_pdf(rx_id: int):
    """Generate A4-friendly ReportLab PDF of the digital prescription."""
    rx = db.get_or_404(Prescription, rx_id)
    hc = get_health_centre_info()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RxTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "RxSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
    )
    small_bold = ParagraphStyle(
        "RxSmallBold",
        parent=styles["Normal"],
        fontSize=9.5,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#0F172A"),
    )

    story = [
        Paragraph(hc["health_centre_name"], title_style),
        Paragraph(
            f"{hc['college_name']}<br/>{hc['address']} | Phone: {hc['phone']} | {hc['email']}",
            sub_style,
        ),
        Spacer(1, 4 * mm),
    ]

    version_tag = f"v{rx.version}" + (" (Amended)" if rx.version > 1 else "")
    header_data = [
        [
            Paragraph(f"<b>Prescription ID:</b> {rx.prescription_code} ({version_tag})", styles["Normal"]),
            Paragraph(
                f"<b>Date:</b> {rx.prescription_date.strftime('%d-%b-%Y %I:%M %p')}",
                styles["Normal"],
            ),
        ],
        [
            Paragraph(
                f"<b>Patient:</b> {rx.patient.full_name} ({rx.patient.patient_code})<br/>"
                f"<b>Category / ID:</b> {rx.patient.category} | {rx.patient.identifier_display}<br/>"
                f"<b>Dept / Gender / Age:</b> {rx.patient.department or '-'} | {rx.patient.gender or '-'} | {rx.patient.age or '-'} yrs",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Consulting Doctor:</b> {rx.doctor.name}<br/>"
                f"<b>Qualification:</b> {rx.doctor.qualification}<br/>"
                f"<b>Specialization:</b> {rx.doctor.specialization}",
                styles["Normal"],
            ),
        ],
    ]
    header_table = Table(header_data, colWidths=[92 * mm, 86 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFF6FF")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([header_table, Spacer(1, 4 * mm)])
    story.append(Paragraph(f"<b>Diagnosis:</b> {rx.diagnosis}", styles["Normal"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Rx — Prescribed Medicines", small_bold))
    story.append(Spacer(1, 2 * mm))

    item_rows = [["#", "Medicine", "Dosage", "Frequency", "Duration", "Qty", "Instructions"]]
    for idx, item in enumerate(rx.items, start=1):
        item_rows.append(
            [
                str(idx),
                item.medicine_name,
                item.dosage,
                item.frequency,
                item.duration,
                str(item.quantity),
                item.instructions or "-",
            ]
        )

    med_table = Table(
        item_rows,
        colWidths=[8 * mm, 44 * mm, 24 * mm, 32 * mm, 20 * mm, 12 * mm, 38 * mm],
    )
    med_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([med_table, Spacer(1, 4 * mm)])

    if rx.general_instructions:
        story.append(
            Paragraph(f"<b>General Advice:</b> {rx.general_instructions}", styles["Normal"])
        )
        story.append(Spacer(1, 4 * mm))

    if rx.amendments:
        story.append(Paragraph("<b>Amendment History:</b>", sub_style))
        for am in rx.amendments:
            story.append(
                Paragraph(
                    f"• v{am.version_number} ({am.created_at.strftime('%d-%b-%Y %H:%M')}): {am.reason}",
                    sub_style,
                )
            )
        story.append(Spacer(1, 4 * mm))

    story.append(Spacer(1, 10 * mm))
    sig_table = Table(
        [
            [
                Paragraph(f"Status: <b>{rx.status}</b>", sub_style),
                Paragraph(
                    f"<b>{rx.doctor.name}</b><br/>{rx.doctor.qualification}<br/>Authorized Signature",
                    sub_style,
                ),
            ]
        ],
        colWidths=[105 * mm, 73 * mm],
    )
    story.append(sig_table)

    doc.build(story)
    log_audit(
        action="EXPORT_PRESCRIPTION_PDF",
        entity_type="Prescription",
        entity_id=rx.prescription_code,
        details=f"Downloaded PDF for prescription {rx.prescription_code}",
    )
    return Response(
        buf.getvalue(),
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{rx.prescription_code}.pdf"'
        },
    )
