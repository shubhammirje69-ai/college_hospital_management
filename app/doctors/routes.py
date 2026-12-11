"""Doctor management, availability, and consultation history routes."""

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.doctors import doctors_bp
from app.doctors.forms import DoctorForm
from app.extensions import db
from app.models import Appointment, Doctor, User, Visit
from app.utils import generate_sequence_code, log_audit, role_required


def _doctor_user_choices(current_doctor_id: int | None = None):
    """Return unlinked doctor login accounts plus any already linked to this doctor."""
    doctor_users = User.query.filter_by(role="doctor", is_active=True).order_by(User.full_name).all()
    choices = [(0, "-- Not Linked --")]
    for u in doctor_users:
        if u.doctor_profile is None or u.doctor_profile.id == current_doctor_id:
            choices.append((u.id, f"{u.full_name} ({u.username})"))
    return choices


@doctors_bp.route("/")
@login_required
def list_doctors():
    """List and filter doctors by specialization, availability, or search term."""
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Doctor.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Doctor.name.ilike(like))
            | (Doctor.doctor_code.ilike(like))
            | (Doctor.specialization.ilike(like))
            | (Doctor.qualification.ilike(like))
        )
    if status in ("active", "on_leave", "inactive"):
        query = query.filter(Doctor.account_status == status)

    pagination = query.order_by(Doctor.doctor_code.asc()).paginate(page=page, per_page=12)
    return render_template(
        "doctors/list.html",
        pagination=pagination,
        doctors=pagination.items,
        q=q,
        status=status,
    )


@doctors_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_doctor():
    """Add a new doctor profile."""
    form = DoctorForm()
    form.user_id.choices = _doctor_user_choices()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if Doctor.query.filter(db.func.lower(Doctor.email) == email).first():
            flash("A doctor with that email already exists.", "danger")
            return render_template("doctors/form.html", form=form, is_edit=False), 409

        linked_uid = form.user_id.data if form.user_id.data and form.user_id.data > 0 else None
        doctor = Doctor(
            doctor_code=generate_sequence_code("DOC", Doctor, "doctor_code", width=3),
            user_id=linked_uid,
            name=form.name.data.strip(),
            qualification=form.qualification.data.strip(),
            specialization=form.specialization.data.strip(),
            phone=form.phone.data.strip(),
            email=email,
            availability_days=form.availability_days.data.strip(),
            availability_start=form.availability_start.data.strip(),
            availability_end=form.availability_end.data.strip(),
            slot_duration_minutes=form.slot_duration_minutes.data,
            is_available=form.is_available.data,
            account_status=form.account_status.data,
        )
        db.session.add(doctor)
        db.session.commit()

        log_audit(
            action="CREATE_DOCTOR",
            entity_type="Doctor",
            entity_id=doctor.doctor_code,
            details=f"Added doctor {doctor.name} ({doctor.doctor_code})",
        )
        flash(f"Doctor '{doctor.name}' added ({doctor.doctor_code}).", "success")
        return redirect(url_for("doctors.detail", doctor_id=doctor.id))

    return render_template("doctors/form.html", form=form, is_edit=False)


@doctors_bp.route("/<int:doctor_id>")
@login_required
def detail(doctor_id: int):
    """Display doctor profile, upcoming schedule, and consultation history."""
    doctor = db.get_or_404(Doctor, doctor_id)
    can_view_clinical = current_user.has_role("admin", "doctor")

    upcoming_appointments = (
        doctor.appointments.filter(Appointment.status.in_(["Scheduled", "Confirmed"]))
        .order_by(Appointment.appointment_date.asc(), Appointment.time_slot.asc())
        .limit(12)
        .all()
    )
    consultations = (
        doctor.visits.order_by(Visit.visit_datetime.desc()).limit(20).all()
        if can_view_clinical
        else []
    )
    total_consultations = doctor.visits.count()

    return render_template(
        "doctors/detail.html",
        doctor=doctor,
        upcoming_appointments=upcoming_appointments,
        consultations=consultations,
        total_consultations=total_consultations,
        can_view_clinical=can_view_clinical,
    )


@doctors_bp.route("/<int:doctor_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_doctor(doctor_id: int):
    """Edit an existing doctor profile."""
    doctor = db.get_or_404(Doctor, doctor_id)
    form = DoctorForm(obj=doctor)
    form.user_id.choices = _doctor_user_choices(current_doctor_id=doctor.id)
    if request.method == "GET":
        form.user_id.data = doctor.user_id or 0

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        dup = Doctor.query.filter(
            db.func.lower(Doctor.email) == email, Doctor.id != doctor.id
        ).first()
        if dup:
            flash("Another doctor already uses that email address.", "danger")
            return render_template("doctors/form.html", form=form, is_edit=True, doctor=doctor), 409

        doctor.name = form.name.data.strip()
        doctor.qualification = form.qualification.data.strip()
        doctor.specialization = form.specialization.data.strip()
        doctor.phone = form.phone.data.strip()
        doctor.email = email
        doctor.availability_days = form.availability_days.data.strip()
        doctor.availability_start = form.availability_start.data.strip()
        doctor.availability_end = form.availability_end.data.strip()
        doctor.slot_duration_minutes = form.slot_duration_minutes.data
        doctor.user_id = form.user_id.data if form.user_id.data and form.user_id.data > 0 else None
        doctor.is_available = form.is_available.data
        doctor.account_status = form.account_status.data
        db.session.commit()

        log_audit(
            action="UPDATE_DOCTOR",
            entity_type="Doctor",
            entity_id=doctor.doctor_code,
            details=f"Updated doctor {doctor.doctor_code} (status={doctor.account_status})",
        )
        flash(f"Updated doctor profile '{doctor.name}'.", "success")
        return redirect(url_for("doctors.detail", doctor_id=doctor.id))

    return render_template("doctors/form.html", form=form, is_edit=True, doctor=doctor)


@doctors_bp.route("/<int:doctor_id>/toggle-availability", methods=["POST"])
@login_required
@role_required("admin", "doctor")
def toggle_availability(doctor_id: int):
    """Toggle doctor availability quickly (admin or the doctor themselves)."""
    doctor = db.get_or_404(Doctor, doctor_id)
    if current_user.role == "doctor" and doctor.user_id != current_user.id:
        flash("You can only toggle your own availability.", "danger")
        return redirect(url_for("doctors.detail", doctor_id=doctor.id)), 403

    doctor.is_available = not doctor.is_available
    db.session.commit()
    log_audit(
        action="TOGGLE_DOCTOR_AVAILABILITY",
        entity_type="Doctor",
        entity_id=doctor.doctor_code,
        details=f"Doctor {doctor.doctor_code} availability set to {doctor.is_available}",
    )
    flash(
        f"{doctor.name} marked as {'Available' if doctor.is_available else 'Unavailable'}.",
        "info",
    )
    return redirect(request.referrer or url_for("doctors.detail", doctor_id=doctor.id))
