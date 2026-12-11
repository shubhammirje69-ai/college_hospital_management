"""Appointment scheduling, slot conflict detection, and check-in routes."""

from datetime import datetime, timedelta

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.appointments import appointments_bp
from app.appointments.forms import AppointmentForm
from app.extensions import db
from app.models import Appointment, Doctor, Patient, Visit, local_today
from app.utils import generate_sequence_code, log_audit, role_required


def build_doctor_slots(doctor: Doctor) -> list[str]:
    """Generate HH:MM slots from doctor's configured start/end/duration."""
    try:
        start_dt = datetime.strptime(doctor.availability_start, "%H:%M")
        end_dt = datetime.strptime(doctor.availability_end, "%H:%M")
        step = max(5, int(doctor.slot_duration_minutes or 15))
    except ValueError:
        start_dt = datetime.strptime("09:00", "%H:%M")
        end_dt = datetime.strptime("17:00", "%H:%M")
        step = 15

    slots = []
    cur = start_dt
    while cur < end_dt:
        slots.append(cur.strftime("%H:%M"))
        cur += timedelta(minutes=step)
    return slots


def _has_slot_conflict(doctor_id: int, appt_date, time_slot: str, exclude_id: int | None = None) -> bool:
    """Return True if the doctor already has an active appointment in that slot."""
    query = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date == appt_date,
        Appointment.time_slot == time_slot,
        Appointment.status.in_(Appointment.ACTIVE_CONFLICT_STATUSES),
    )
    if exclude_id is not None:
        query = query.filter(Appointment.id != exclude_id)
    return query.first() is not None


@appointments_bp.route("/")
@login_required
def list_appointments():
    """List and filter appointments by date, doctor, status, or patient."""
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    doctor_id = request.args.get("doctor_id", type=int)
    date_str = request.args.get("date", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Appointment.query.join(Patient).join(Doctor)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Appointment.appointment_code.ilike(like))
            | (Patient.full_name.ilike(like))
            | (Patient.patient_code.ilike(like))
            | (Patient.usn.ilike(like))
        )
    if status in Appointment.STATUSES:
        query = query.filter(Appointment.status == status)
    if doctor_id:
        query = query.filter(Appointment.doctor_id == doctor_id)
    if date_str:
        try:
            filter_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.filter(Appointment.appointment_date == filter_date)
        except ValueError:
            pass

    pagination = query.order_by(
        Appointment.appointment_date.desc(), Appointment.time_slot.asc()
    ).paginate(page=page, per_page=12)

    doctors = Doctor.query.order_by(Doctor.name.asc()).all()
    return render_template(
        "appointments/list.html",
        pagination=pagination,
        appointments=pagination.items,
        doctors=doctors,
        statuses=Appointment.STATUSES,
        q=q,
        status=status,
        doctor_id=doctor_id,
        date_str=date_str,
    )


@appointments_bp.route("/slots")
@login_required
def available_slots():
    """JSON API returning slots and booked status for a doctor on a given date."""
    doctor_id = request.args.get("doctor_id", type=int)
    date_str = request.args.get("date", "")
    if not doctor_id or not date_str:
        return jsonify({"slots": [], "booked": []})

    doctor = db.session.get(Doctor, doctor_id)
    if not doctor:
        return jsonify({"slots": [], "booked": []})

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"slots": [], "booked": []})

    all_slots = build_doctor_slots(doctor)
    booked_rows = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.appointment_date == target_date,
        Appointment.status.in_(Appointment.ACTIVE_CONFLICT_STATUSES),
    ).all()
    booked = {a.time_slot for a in booked_rows}
    return jsonify(
        {
            "slots": [
                {"time": s, "available": s not in booked} for s in all_slots
            ],
            "booked": sorted(booked),
        }
    )


@appointments_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("admin", "receptionist", "doctor")
def create_appointment():
    """Book a new appointment while preventing overlapping doctor time slots."""
    form = AppointmentForm()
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
        if doctors and not form.time_slot.data:
            slots = build_doctor_slots(doctors[0])
            if slots:
                form.time_slot.data = slots[0]

    if form.validate_on_submit():
        doctor = db.session.get(Doctor, form.doctor_id.data)
        if not doctor or doctor.account_status != "active":
            flash("Selected doctor is not active.", "danger")
            return render_template("appointments/form.html", form=form), 400

        slot = form.time_slot.data.strip()
        if _has_slot_conflict(doctor.id, form.appointment_date.data, slot):
            flash(
                f"Slot {slot} on {form.appointment_date.data} is already booked for {doctor.name}. Please select another time slot.",
                "danger",
            )
            return render_template("appointments/form.html", form=form), 409

        appt = Appointment(
            appointment_code=generate_sequence_code(
                "APT", Appointment, "appointment_code", with_date=True, width=4
            ),
            patient_id=form.patient_id.data,
            doctor_id=doctor.id,
            appointment_date=form.appointment_date.data,
            time_slot=slot,
            visit_type=form.visit_type.data,
            reason=form.reason.data.strip(),
            status="Scheduled",
            notes=form.notes.data.strip() if form.notes.data else None,
            created_by_id=current_user.id,
        )
        db.session.add(appt)
        db.session.commit()

        log_audit(
            action="CREATE_APPOINTMENT",
            entity_type="Appointment",
            entity_id=appt.appointment_code,
            details=f"Booked {appt.visit_type} appointment {appt.appointment_code} with {doctor.doctor_code}",
        )
        flash(f"Appointment {appt.appointment_code} booked successfully.", "success")
        return redirect(url_for("appointments.list_appointments"))

    return render_template("appointments/form.html", form=form)


@appointments_bp.route("/<int:appointment_id>/status", methods=["POST"])
@login_required
@role_required("admin", "receptionist", "doctor")
def update_status(appointment_id: int):
    """Update appointment status safely."""
    appt = db.get_or_404(Appointment, appointment_id)
    new_status = (request.form.get("status") or "").strip()
    if new_status not in Appointment.STATUSES:
        flash("Invalid appointment status.", "danger")
        return redirect(url_for("appointments.list_appointments")), 400

    appt.status = new_status
    db.session.commit()
    log_audit(
        action="UPDATE_APPOINTMENT_STATUS",
        entity_type="Appointment",
        entity_id=appt.appointment_code,
        details=f"Updated {appt.appointment_code} status to {new_status}",
    )
    flash(f"Appointment {appt.appointment_code} marked as {new_status}.", "info")
    return redirect(request.referrer or url_for("appointments.list_appointments"))


@appointments_bp.route("/<int:appointment_id>/check-in", methods=["POST"])
@login_required
@role_required("admin", "receptionist", "doctor")
def check_in(appointment_id: int):
    """Convert an appointment into an active patient visit / consultation queue entry."""
    appt = db.get_or_404(Appointment, appointment_id)
    if appt.visit:
        return redirect(url_for("consultations.detail", visit_id=appt.visit.id))

    if appt.status in ("Cancelled", "No-show"):
        flash("Cannot check in a cancelled or no-show appointment.", "danger")
        return redirect(url_for("appointments.list_appointments")), 400

    visit = Visit(
        visit_code=generate_sequence_code("VIS", Visit, "visit_code", with_date=True, width=4),
        patient_id=appt.patient_id,
        doctor_id=appt.doctor_id,
        appointment_id=appt.id,
        visit_mode=appt.visit_type,
        chief_complaint=appt.reason,
        consultation_status="Waiting",
        recorded_by_id=current_user.id,
    )
    appt.status = "Confirmed"
    db.session.add(visit)
    db.session.commit()

    log_audit(
        action="CHECK_IN_APPOINTMENT",
        entity_type="Visit",
        entity_id=visit.visit_code,
        details=f"Checked in {appt.appointment_code} as visit {visit.visit_code}",
    )
    flash(f"Checked in patient for visit {visit.visit_code}.", "success")
    return redirect(url_for("consultations.detail", visit_id=visit.id))
