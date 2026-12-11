"""Dashboard, user administration, audit logs, and system settings routes."""

from collections import defaultdict
from datetime import datetime, timedelta

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.admin import admin_bp
from app.admin.forms import SystemSettingsForm, UserCreateForm, UserEditForm
from app.extensions import db
from app.models import (
    Appointment,
    AuditLog,
    Doctor,
    Medicine,
    MedicineBatch,
    MedicineDistribution,
    Patient,
    SystemSetting,
    User,
    Visit,
    local_today,
)
from app.utils import get_health_centre_info, log_audit, role_required


@admin_bp.route("/")
@login_required
def index():
    """Root entry point redirects to the main dashboard."""
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/dashboard")
@login_required
def dashboard():
    """Main analytics and operations dashboard powered strictly by database queries."""
    today = local_today()
    today_start = datetime.combine(today, datetime.min.time())
    tomorrow_start = today_start + timedelta(days=1)

    total_patients = Patient.query.count()
    total_students = Patient.query.filter_by(category="Student").count()
    total_staff = Patient.query.filter(
        Patient.category.in_(["Teaching Staff", "Non-Teaching Staff"])
    ).count()
    total_doctors = Doctor.query.count()
    active_doctors = Doctor.query.filter_by(account_status="active").count()

    todays_visits = Visit.query.filter(
        Visit.visit_datetime >= today_start, Visit.visit_datetime < tomorrow_start
    ).count()
    pending_appointments = Appointment.query.filter(
        Appointment.status.in_(["Scheduled", "Confirmed"]),
        Appointment.appointment_date >= today,
    ).count()

    active_medicines = Medicine.query.filter_by(is_active=True).all()
    total_medicines = len(active_medicines)
    low_stock_list = [m for m in active_medicines if m.is_low_stock]
    low_stock_count = len(low_stock_list)

    expiring_threshold = today + timedelta(days=30)
    expiring_batches = (
        MedicineBatch.query.filter(
            MedicineBatch.quantity_available > 0,
            MedicineBatch.expiry_date <= expiring_threshold,
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .limit(6)
        .all()
    )

    stats = {
        "total_patients": total_patients,
        "total_students": total_students,
        "total_staff": total_staff,
        "total_doctors": total_doctors,
        "active_doctors": active_doctors,
        "todays_visits": todays_visits,
        "pending_appointments": pending_appointments,
        "total_medicines": total_medicines,
        "low_stock_count": low_stock_count,
    }

    # --- Chart 1: Daily patient visits (last 14 days) ---
    start_14 = today - timedelta(days=13)
    start_14_dt = datetime.combine(start_14, datetime.min.time())
    visits_14 = Visit.query.filter(Visit.visit_datetime >= start_14_dt).all()
    daily_counts = defaultdict(int)
    for v in visits_14:
        daily_counts[v.visit_datetime.date()] += 1
    daily_labels = []
    daily_values = []
    for offset in range(14):
        day = start_14 + timedelta(days=offset)
        daily_labels.append(day.strftime("%d %b"))
        daily_values.append(daily_counts[day])

    # --- Chart 2: Monthly patient visits (last 6 months) ---
    monthly_counts = defaultdict(int)
    # Build ordered 6-month keys ending this month
    month_keys = []
    y, m = today.year, today.month
    for _ in range(6):
        month_keys.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    month_keys.reverse()
    oldest_month_dt = datetime(month_keys[0][0], month_keys[0][1], 1)
    visits_6m = Visit.query.filter(Visit.visit_datetime >= oldest_month_dt).all()
    for v in visits_6m:
        monthly_counts[(v.visit_datetime.year, v.visit_datetime.month)] += 1
    monthly_labels = [datetime(yr, mo, 1).strftime("%b %Y") for yr, mo in month_keys]
    monthly_values = [monthly_counts[(yr, mo)] for yr, mo in month_keys]

    # --- Chart 3: Visits by department ---
    dept_rows = (
        db.session.query(
            func.coalesce(Patient.department, "Unspecified"),
            func.count(Visit.id),
        )
        .join(Visit, Visit.patient_id == Patient.id)
        .group_by(func.coalesce(Patient.department, "Unspecified"))
        .order_by(func.count(Visit.id).desc())
        .limit(8)
        .all()
    )
    dept_labels = [row[0] or "Unspecified" for row in dept_rows]
    dept_values = [row[1] for row in dept_rows]

    # --- Chart 4: Common diagnosis categories (restricted to clinical roles & admin) ---
    diag_labels = []
    diag_values = []
    if current_user.has_role("admin", "doctor"):
        diag_rows = (
            db.session.query(
                func.coalesce(Visit.diagnosis_category, "Pending / Uncategorized"),
                func.count(Visit.id),
            )
            .filter(Visit.diagnosis_category.isnot(None))
            .group_by(Visit.diagnosis_category)
            .order_by(func.count(Visit.id).desc())
            .limit(8)
            .all()
        )
        diag_labels = [row[0] for row in diag_rows]
        diag_values = [row[1] for row in diag_rows]

    # --- Chart 5: Medicine consumption (top distributed medicines) ---
    med_rows = (
        db.session.query(Medicine.name, func.sum(MedicineDistribution.quantity))
        .join(MedicineDistribution, MedicineDistribution.medicine_id == Medicine.id)
        .group_by(Medicine.id, Medicine.name)
        .order_by(func.sum(MedicineDistribution.quantity).desc())
        .limit(6)
        .all()
    )
    med_labels = [row[0] for row in med_rows]
    med_values = [int(row[1] or 0) for row in med_rows]

    charts_data = {
        "daily": {"labels": daily_labels, "values": daily_values},
        "monthly": {"labels": monthly_labels, "values": monthly_values},
        "departments": {"labels": dept_labels, "values": dept_values},
        "diagnoses": {"labels": diag_labels, "values": diag_values},
        "medicines": {"labels": med_labels, "values": med_values},
    }

    # --- Dashboard Widgets ---
    recent_patients = (
        Patient.query.order_by(Patient.registration_date.desc(), Patient.id.desc())
        .limit(5)
        .all()
    )

    visit_query = Visit.query.order_by(Visit.visit_datetime.desc())
    if current_user.role == "doctor" and current_user.doctor_profile:
        # Show doctor's own queue/recent visits first, or all if none
        recent_consultations = (
            visit_query.filter_by(doctor_id=current_user.doctor_profile.id).limit(6).all()
        )
    else:
        recent_consultations = visit_query.limit(6).all()

    upcoming_appointments = (
        Appointment.query.filter(
            Appointment.appointment_date >= today,
            Appointment.status.in_(["Scheduled", "Confirmed"]),
        )
        .order_by(Appointment.appointment_date.asc(), Appointment.time_slot.asc())
        .limit(6)
        .all()
    )

    recent_activities = []
    if current_user.role == "admin":
        recent_activities = (
            AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()
        )

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        charts_data=charts_data,
        recent_patients=recent_patients,
        recent_consultations=recent_consultations,
        upcoming_appointments=upcoming_appointments,
        low_stock_list=low_stock_list[:6],
        expiring_batches=expiring_batches,
        recent_activities=recent_activities,
    )


@admin_bp.route("/admin/users")
@login_required
@role_required("admin")
def users_list():
    """List and filter CHMS user accounts."""
    q = request.args.get("q", "").strip()
    role_filter = request.args.get("role", "").strip()
    page = request.args.get("page", 1, type=int)

    query = User.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            (User.full_name.ilike(like))
            | (User.username.ilike(like))
            | (User.email.ilike(like))
        )
    if role_filter in User.VALID_ROLES:
        query = query.filter_by(role=role_filter)

    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=12)
    return render_template(
        "admin/users.html",
        pagination=pagination,
        users=pagination.items,
        q=q,
        role_filter=role_filter,
    )


@admin_bp.route("/admin/users/new", methods=["GET", "POST"])
@login_required
@role_required("admin")
def user_create():
    """Create a new staff/doctor/admin user account."""
    form = UserCreateForm()
    if form.validate_on_submit():
        uname = form.username.data.strip().lower()
        email = form.email.data.strip().lower()
        if User.query.filter(db.func.lower(User.username) == uname).first():
            flash("A user with that username already exists.", "danger")
            return render_template("admin/user_form.html", form=form, is_edit=False), 400
        if User.query.filter(db.func.lower(User.email) == email).first():
            flash("A user with that email already exists.", "danger")
            return render_template("admin/user_form.html", form=form, is_edit=False), 400

        user = User(
            full_name=form.full_name.data.strip(),
            username=uname,
            email=email,
            role=form.role.data,
            is_active=form.is_active.data,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        log_audit(
            action="CREATE_USER",
            entity_type="User",
            entity_id=user.id,
            details=f"Created user '{user.username}' with role '{user.role}'",
        )
        flash(f"User '{user.username}' created successfully.", "success")
        return redirect(url_for("admin.users_list"))

    return render_template("admin/user_form.html", form=form, is_edit=False)


@admin_bp.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def user_edit(user_id: int):
    """Edit an existing user account."""
    user = db.get_or_404(User, user_id)
    form = UserEditForm(obj=user)
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        existing_email = User.query.filter(
            db.func.lower(User.email) == email, User.id != user.id
        ).first()
        if existing_email:
            flash("Another user already uses that email address.", "danger")
            return render_template("admin/user_form.html", form=form, is_edit=True, target_user=user), 400

        if user.id == current_user.id and not form.is_active.data:
            flash("You cannot deactivate your own active administrator account.", "danger")
            return render_template("admin/user_form.html", form=form, is_edit=True, target_user=user), 400

        user.full_name = form.full_name.data.strip()
        user.email = email
        user.role = form.role.data
        user.is_active = form.is_active.data
        if form.new_password.data:
            user.set_password(form.new_password.data)
        db.session.commit()

        log_audit(
            action="UPDATE_USER",
            entity_type="User",
            entity_id=user.id,
            details=f"Updated user '{user.username}' (role={user.role}, active={user.is_active})",
        )
        flash(f"Updated user '{user.username}'.", "success")
        return redirect(url_for("admin.users_list"))

    return render_template(
        "admin/user_form.html", form=form, is_edit=True, target_user=user
    )


@admin_bp.route("/admin/settings", methods=["GET", "POST"])
@login_required
@role_required("admin")
def settings():
    """Manage health centre branding and operational settings."""
    info = get_health_centre_info()
    form = SystemSettingsForm(
        health_centre_name=info["health_centre_name"],
        college_name=info["college_name"],
        health_centre_phone=info["phone"],
        health_centre_email=info["email"],
        health_centre_address=info["address"],
    )
    if form.validate_on_submit():
        updates = {
            "health_centre_name": form.health_centre_name.data.strip(),
            "college_name": form.college_name.data.strip(),
            "health_centre_phone": form.health_centre_phone.data.strip(),
            "health_centre_email": form.health_centre_email.data.strip(),
            "health_centre_address": form.health_centre_address.data.strip(),
        }
        for key, val in updates.items():
            row = SystemSetting.query.filter_by(key=key).first()
            if row:
                row.value = val
            else:
                db.session.add(SystemSetting(key=key, value=val))
        db.session.commit()
        log_audit(
            action="UPDATE_SETTINGS",
            entity_type="SystemSetting",
            details="Updated health centre configuration settings",
        )
        flash("System settings saved successfully.", "success")
        return redirect(url_for("admin.settings"))

    return render_template("admin/settings.html", form=form)


@admin_bp.route("/admin/audit-logs")
@login_required
@role_required("admin")
def audit_logs():
    """View security and operational audit trail."""
    action_filter = request.args.get("action", "").strip()
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = AuditLog.query
    if action_filter:
        query = query.filter(AuditLog.action == action_filter)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (AuditLog.username.ilike(like))
            | (AuditLog.details.ilike(like))
            | (AuditLog.entity_type.ilike(like))
        )

    pagination = query.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=20)
    distinct_actions = [
        r[0] for r in db.session.query(AuditLog.action).distinct().order_by(AuditLog.action).all()
    ]
    return render_template(
        "admin/audit_logs.html",
        pagination=pagination,
        logs=pagination.items,
        action_filter=action_filter,
        q=q,
        distinct_actions=distinct_actions,
    )
