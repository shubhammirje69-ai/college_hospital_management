"""Patient visit intake and doctor consultation routes."""

from datetime import datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.consultations import consultations_bp
from app.consultations.forms import ConsultationUpdateForm, VisitCreateForm
from app.extensions import db
from app.models import Doctor, Patient, Visit
from app.utils import generate_sequence_code, log_audit, role_required


@consultations_bp.route("/")
@login_required
def list_visits():
    """List and filter patient visits and consultations."""
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    doctor_id = request.args.get("doctor_id", type=int)
    date_str = request.args.get("date", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Visit.query.join(Patient).join(Doctor)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Visit.visit_code.ilike(like))
            | (Patient.full_name.ilike(like))
            | (Patient.patient_code.ilike(like))
            | (Patient.usn.ilike(like))
        )
    if status in ("Waiting", "In Consultation", "Completed"):
        query = query.filter(Visit.consultation_status == status)
    if doctor_id:
        query = query.filter(Visit.doctor_id == doctor_id)
    elif current_user.role == "doctor" and current_user.doctor_profile and not request.args.get("all"):
        query = query.filter(Visit.doctor_id == current_user.doctor_profile.id)

    if date_str:
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
            start_dt = datetime.combine(d, datetime.min.time())
            end_dt = datetime.combine(d, datetime.max.time())
            query = query.filter(Visit.visit_datetime >= start_dt, Visit.visit_datetime <= end_dt)
        except ValueError:
            pass

    pagination = query.order_by(Visit.visit_datetime.desc()).paginate(page=page, per_page=12)
    doctors = Doctor.query.order_by(Doctor.name.asc()).all()
    can_view_clinical = current_user.has_role("admin", "doctor")

    return render_template(
        "consultations/list.html",
        pagination=pagination,
        visits=pagination.items,
        doctors=doctors,
        q=q,
        status=status,
        doctor_id=doctor_id,
        date_str=date_str,
        can_view_clinical=can_view_clinical,
    )


@consultations_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("admin", "receptionist", "doctor")
def create_visit():
    """Record a new walk-in or scheduled patient visit."""
    form = VisitCreateForm()
    patients = Patient.query.order_by(Patient.full_name.asc()).all()
    doctors = Doctor.query.filter(Doctor.account_status == "active").order_by(Doctor.name.asc()).all()

    form.patient_id.choices = [
        (p.id, f"{p.full_name} ({p.patient_code} - {p.identifier_display})") for p in patients
    ]
    form.doctor_id.choices = [
        (d.id, f"{d.name} — {d.specialization}") for d in doctors
    ]

    if request.method == "GET":
        pre_patient = request.args.get("patient_id", type=int)
        if pre_patient:
            form.patient_id.data = pre_patient
        if current_user.role == "doctor" and current_user.doctor_profile:
            form.doctor_id.data = current_user.doctor_profile.id

    if form.validate_on_submit():
        visit = Visit(
            visit_code=generate_sequence_code("VIS", Visit, "visit_code", with_date=True, width=4),
            patient_id=form.patient_id.data,
            doctor_id=form.doctor_id.data,
            visit_mode=form.visit_mode.data,
            chief_complaint=form.chief_complaint.data.strip(),
            symptoms=form.symptoms.data.strip() if form.symptoms.data else None,
            bp=form.bp.data.strip() if form.bp.data else None,
            temperature=form.temperature.data.strip() if form.temperature.data else None,
            pulse_rate=form.pulse_rate.data,
            weight=form.weight.data,
            height=form.height.data,
            consultation_status="Waiting",
            recorded_by_id=current_user.id,
        )
        db.session.add(visit)
        db.session.commit()

        log_audit(
            action="CREATE_VISIT",
            entity_type="Visit",
            entity_id=visit.visit_code,
            details=f"Recorded {visit.visit_mode} visit {visit.visit_code}",
        )
        flash(f"Patient visit {visit.visit_code} recorded.", "success")
        return redirect(url_for("consultations.detail", visit_id=visit.id))

    return render_template("consultations/create.html", form=form)


@consultations_bp.route("/<int:visit_id>", methods=["GET", "POST"])
@login_required
def detail(visit_id: int):
    """View visit details, prior medical history (clinical roles), and doctor consultation editor."""
    visit = db.get_or_404(Visit, visit_id)
    can_edit_clinical = current_user.has_role("admin", "doctor")
    can_view_clinical = can_edit_clinical

    form = ConsultationUpdateForm(obj=visit)

    if request.method == "POST":
        if not can_edit_clinical:
            log_audit(
                action="UNAUTHORIZED_ACCESS",
                entity_type="Visit",
                entity_id=visit.visit_code,
                details="Non-clinical user attempted to modify clinical consultation",
            )
            flash("Only authorized doctors or administrators can update consultation diagnoses.", "danger")
            return redirect(url_for("consultations.detail", visit_id=visit.id)), 403

        if form.validate_on_submit():
            visit.chief_complaint = form.chief_complaint.data.strip()
            visit.symptoms = form.symptoms.data.strip() if form.symptoms.data else None
            visit.bp = form.bp.data.strip() if form.bp.data else None
            visit.temperature = form.temperature.data.strip() if form.temperature.data else None
            visit.pulse_rate = form.pulse_rate.data
            visit.weight = form.weight.data
            visit.height = form.height.data
            visit.diagnosis = form.diagnosis.data.strip() if form.diagnosis.data else None
            visit.diagnosis_category = (
                form.diagnosis_category.data if form.diagnosis_category.data else None
            )
            visit.treatment_notes = (
                form.treatment_notes.data.strip() if form.treatment_notes.data else None
            )
            visit.follow_up_date = form.follow_up_date.data
            visit.consultation_status = form.consultation_status.data

            if visit.appointment and visit.consultation_status == "Completed":
                visit.appointment.status = "Completed"

            db.session.commit()
            log_audit(
                action="UPDATE_CONSULTATION",
                entity_type="Visit",
                entity_id=visit.visit_code,
                details=f"Updated consultation {visit.visit_code} (status={visit.consultation_status})",
            )
            flash(f"Consultation record {visit.visit_code} saved.", "success")
            return redirect(url_for("consultations.detail", visit_id=visit.id))

    previous_visits = []
    if can_view_clinical:
        previous_visits = (
            Visit.query.filter(
                Visit.patient_id == visit.patient_id, Visit.id != visit.id
            )
            .order_by(Visit.visit_datetime.desc())
            .limit(10)
            .all()
        )
        log_audit(
            action="VIEW_CONSULTATION",
            entity_type="Visit",
            entity_id=visit.visit_code,
            details=f"Accessed clinical consultation {visit.visit_code}",
        )

    prescriptions = visit.prescriptions.all() if can_view_clinical else []

    return render_template(
        "consultations/detail.html",
        visit=visit,
        form=form,
        can_edit_clinical=can_edit_clinical,
        can_view_clinical=can_view_clinical,
        previous_visits=previous_visits,
        prescriptions=prescriptions,
    )
