"""Medicine inventory, batch tracking, expiry validation, and transactional distribution."""

from datetime import timedelta

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.inventory import inventory_bp
from app.inventory.forms import BatchStockInForm, MedicineDistributionForm, MedicineForm
from app.models import (
    Medicine,
    MedicineBatch,
    MedicineDistribution,
    Patient,
    Prescription,
    StockMovement,
    Visit,
    local_today,
)
from app.utils import generate_sequence_code, log_audit, role_required


@inventory_bp.route("/")
@login_required
def list_medicines():
    """Search and filter pharmacy medicines with usable stock & expiry alerts."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    stock_filter = request.args.get("stock_filter", "").strip()

    query = Medicine.query.filter_by(is_active=True)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Medicine.name.ilike(like))
            | (Medicine.generic_name.ilike(like))
            | (Medicine.medicine_code.ilike(like))
            | (Medicine.manufacturer.ilike(like))
        )
    if category in Medicine.CATEGORIES:
        query = query.filter(Medicine.category == category)

    medicines = query.order_by(Medicine.name.asc()).all()
    if stock_filter == "low":
        medicines = [m for m in medicines if m.is_low_stock]
    elif stock_filter == "expired":
        medicines = [m for m in medicines if m.expired_stock > 0]

    return render_template(
        "inventory/list.html",
        medicines=medicines,
        categories=Medicine.CATEGORIES,
        q=q,
        category=category,
        stock_filter=stock_filter,
    )


@inventory_bp.route("/medicines/new", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_medicine():
    """Add a new medicine to the pharmacy master catalog."""
    form = MedicineForm()
    if form.validate_on_submit():
        med = Medicine(
            medicine_code=generate_sequence_code("MED", Medicine, "medicine_code", width=3),
            name=form.name.data.strip(),
            generic_name=form.generic_name.data.strip(),
            category=form.category.data,
            manufacturer=form.manufacturer.data.strip() if form.manufacturer.data else None,
            unit=form.unit.data,
            minimum_stock_level=form.minimum_stock_level.data,
            description=form.description.data.strip() if form.description.data else None,
        )
        db.session.add(med)
        db.session.commit()

        log_audit(
            action="CREATE_MEDICINE",
            entity_type="Medicine",
            entity_id=med.medicine_code,
            details=f"Added medicine {med.name} ({med.medicine_code})",
        )
        flash(f"Medicine '{med.name}' added ({med.medicine_code}).", "success")
        return redirect(url_for("inventory.medicine_detail", med_id=med.id))

    return render_template("inventory/medicine_form.html", form=form, is_edit=False)


@inventory_bp.route("/medicines/<int:med_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_medicine(med_id: int):
    """Edit master medicine attributes."""
    med = db.get_or_404(Medicine, med_id)
    form = MedicineForm(obj=med)
    if form.validate_on_submit():
        med.name = form.name.data.strip()
        med.generic_name = form.generic_name.data.strip()
        med.category = form.category.data
        med.manufacturer = form.manufacturer.data.strip() if form.manufacturer.data else None
        med.unit = form.unit.data
        med.minimum_stock_level = form.minimum_stock_level.data
        med.description = form.description.data.strip() if form.description.data else None
        db.session.commit()

        log_audit(
            action="UPDATE_MEDICINE",
            entity_type="Medicine",
            entity_id=med.medicine_code,
            details=f"Updated medicine {med.medicine_code}",
        )
        flash(f"Updated medicine '{med.name}'.", "success")
        return redirect(url_for("inventory.medicine_detail", med_id=med.id))

    return render_template(
        "inventory/medicine_form.html", form=form, is_edit=True, medicine=med
    )


@inventory_bp.route("/medicines/<int:med_id>")
@login_required
def medicine_detail(med_id: int):
    """View medicine batches, stock movements, and record incoming batch stock."""
    med = db.get_or_404(Medicine, med_id)
    batch_form = BatchStockInForm()
    movements = med.stock_movements.order_by(StockMovement.created_at.desc()).limit(30).all()
    today = local_today()
    return render_template(
        "inventory/detail.html",
        medicine=med,
        batch_form=batch_form,
        movements=movements,
        today=today,
    )


@inventory_bp.route("/medicines/<int:med_id>/stock-in", methods=["POST"])
@login_required
@role_required("admin")
def stock_in(med_id: int):
    """Record incoming batch stock and log stock movement."""
    med = db.get_or_404(Medicine, med_id)
    form = BatchStockInForm()
    if form.validate_on_submit():
        if form.expiry_date.data < local_today():
            flash("Cannot record incoming stock with an already-expired date.", "danger")
            return redirect(url_for("inventory.medicine_detail", med_id=med.id)), 400

        batch_no = form.batch_number.data.strip().upper()
        existing = MedicineBatch.query.filter_by(
            medicine_id=med.id, batch_number=batch_no
        ).first()
        qty = form.quantity_received.data

        if existing:
            existing.quantity_received += qty
            existing.quantity_available += qty
            existing.expiry_date = form.expiry_date.data
            if form.notes.data:
                existing.notes = form.notes.data.strip()
            batch = existing
        else:
            batch = MedicineBatch(
                medicine_id=med.id,
                batch_number=batch_no,
                manufacturer=(
                    form.manufacturer.data.strip()
                    if form.manufacturer.data
                    else med.manufacturer
                ),
                purchase_date=form.purchase_date.data,
                expiry_date=form.expiry_date.data,
                quantity_received=qty,
                quantity_available=qty,
                unit_cost=form.unit_cost.data,
                notes=form.notes.data.strip() if form.notes.data else None,
            )
            db.session.add(batch)
            db.session.flush()

        db.session.add(
            StockMovement(
                medicine_id=med.id,
                batch_id=batch.id,
                movement_type="IN",
                quantity=qty,
                balance_after=batch.quantity_available,
                reference_type="Purchase",
                remarks=form.notes.data.strip() if form.notes.data else f"Stock-in batch {batch_no}",
                performed_by_id=current_user.id,
            )
        )
        db.session.commit()
        log_audit(
            action="STOCK_IN",
            entity_type="MedicineBatch",
            entity_id=batch.batch_number,
            details=f"Added {qty} {med.unit} of {med.medicine_code} (batch {batch.batch_number})",
        )
        flash(f"Recorded {qty} {med.unit} in batch {batch_no}.", "success")
        return redirect(url_for("inventory.medicine_detail", med_id=med.id))

    flash("Invalid batch stock-in details. Check dates and quantities.", "danger")
    return redirect(url_for("inventory.medicine_detail", med_id=med.id)), 400


@inventory_bp.route("/batches/<int:batch_id>/write-off", methods=["POST"])
@login_required
@role_required("admin")
def write_off_batch(batch_id: int):
    """Write off remaining stock in an expired batch."""
    batch = db.get_or_404(MedicineBatch, batch_id)
    if batch.quantity_available <= 0:
        flash("Batch already has zero available stock.", "info")
        return redirect(url_for("inventory.medicine_detail", med_id=batch.medicine_id))

    removed_qty = batch.quantity_available
    batch.quantity_available = 0
    db.session.add(
        StockMovement(
            medicine_id=batch.medicine_id,
            batch_id=batch.id,
            movement_type="EXPIRED_WRITE_OFF",
            quantity=removed_qty,
            balance_after=0,
            reference_type="Expiry",
            remarks=f"Written off expired batch {batch.batch_number} (exp {batch.expiry_date})",
            performed_by_id=current_user.id,
        )
    )
    db.session.commit()
    log_audit(
        action="EXPIRED_WRITE_OFF",
        entity_type="MedicineBatch",
        entity_id=batch.batch_number,
        details=f"Wrote off {removed_qty} expired units from batch {batch.batch_number}",
    )
    flash(f"Wrote off {removed_qty} expired units from batch {batch.batch_number}.", "warning")
    return redirect(url_for("inventory.medicine_detail", med_id=batch.medicine_id))


def _populate_distribution_choices(form: MedicineDistributionForm) -> None:
    """Populate patient, visit, prescription, and non-expired batch dropdown choices."""
    patients = Patient.query.order_by(Patient.full_name.asc()).all()
    form.patient_id.choices = [
        (p.id, f"{p.full_name} ({p.patient_code} - {p.identifier_display})") for p in patients
    ]

    visits = Visit.query.order_by(Visit.visit_datetime.desc()).limit(50).all()
    form.visit_id.choices = [(0, "-- None --")] + [
        (v.id, f"{v.visit_code} — {v.patient.full_name} ({v.visit_datetime.strftime('%d %b %Y')})")
        for v in visits
    ]

    rxs = Prescription.query.order_by(Prescription.prescription_date.desc()).limit(50).all()
    form.prescription_id.choices = [(0, "-- None --")] + [
        (r.id, f"{r.prescription_code} — {r.patient.full_name} ({r.status})") for r in rxs
    ]

    today = local_today()
    valid_batches = (
        MedicineBatch.query.join(Medicine)
        .filter(
            Medicine.is_active.is_(True),
            MedicineBatch.quantity_available > 0,
            MedicineBatch.expiry_date >= today,
        )
        .order_by(Medicine.name.asc(), MedicineBatch.expiry_date.asc())
        .all()
    )
    form.batch_id.choices = [
        (
            b.id,
            f"{b.medicine.name} | Batch {b.batch_number} | Avail: {b.quantity_available} {b.medicine.unit} | Exp: {b.expiry_date.strftime('%d-%b-%Y')}",
        )
        for b in valid_batches
    ]


@inventory_bp.route("/api/patient/<int:patient_id>/context")
@login_required
def patient_distribution_context(patient_id: int):
    """Return recent visits and prescriptions for a selected patient."""
    visits = (
        Visit.query.filter_by(patient_id=patient_id)
        .order_by(Visit.visit_datetime.desc())
        .limit(10)
        .all()
    )
    rxs = (
        Prescription.query.filter_by(patient_id=patient_id)
        .order_by(Prescription.prescription_date.desc())
        .limit(10)
        .all()
    )
    return jsonify(
        {
            "visits": [
                {"id": v.id, "label": f"{v.visit_code} ({v.visit_datetime.strftime('%d %b %Y')})"}
                for v in visits
            ],
            "prescriptions": [
                {"id": r.id, "label": f"{r.prescription_code} ({r.status})"}
                for r in rxs
            ],
        }
    )


@inventory_bp.route("/distribute", methods=["GET", "POST"])
@login_required
@role_required("admin", "doctor", "receptionist")
def distribute_medicine():
    """Dispense non-expired medicine to a patient inside an atomic database transaction."""
    form = MedicineDistributionForm()
    _populate_distribution_choices(form)

    if request.method == "GET":
        pre_patient = request.args.get("patient_id", type=int)
        pre_rx = request.args.get("prescription_id", type=int)
        if pre_patient:
            form.patient_id.data = pre_patient
        if pre_rx:
            rx_obj = db.session.get(Prescription, pre_rx)
            if rx_obj:
                form.patient_id.data = rx_obj.patient_id
                form.visit_id.data = rx_obj.visit_id
                form.prescription_id.data = rx_obj.id

    if request.method == "POST":
        # Validate batch explicitly even if submitted directly via API/test beyond dropdown choices
        submitted_batch_id = request.form.get("batch_id", type=int)
        submitted_qty = request.form.get("quantity", type=int)
        submitted_patient_id = request.form.get("patient_id", type=int)
        submitted_visit_id = request.form.get("visit_id", type=int) or None
        submitted_rx_id = request.form.get("prescription_id", type=int) or None

        batch = db.session.get(MedicineBatch, submitted_batch_id) if submitted_batch_id else None
        patient = db.session.get(Patient, submitted_patient_id) if submitted_patient_id else None

        if not patient or not batch:
            flash("Invalid patient or medicine batch selected.", "danger")
            return render_template("inventory/distribute.html", form=form), 400

        if batch.expiry_date < local_today():
            flash(
                f"Blocked: Batch {batch.batch_number} expired on {batch.expiry_date}. Expired medicines cannot be distributed.",
                "danger",
            )
            return render_template("inventory/distribute.html", form=form), 400

        if not submitted_qty or submitted_qty <= 0:
            flash("Distribution quantity must be greater than zero.", "danger")
            return render_template("inventory/distribute.html", form=form), 400

        if batch.quantity_available < submitted_qty:
            flash(
                f"Insufficient stock in batch {batch.batch_number} (available: {batch.quantity_available}). Negative stock is not allowed.",
                "danger",
            )
            return render_template("inventory/distribute.html", form=form), 400

        try:
            batch.quantity_available -= submitted_qty
            dist = MedicineDistribution(
                distribution_code=generate_sequence_code(
                    "DST", MedicineDistribution, "distribution_code", with_date=True, width=4
                ),
                patient_id=patient.id,
                visit_id=submitted_visit_id if submitted_visit_id and submitted_visit_id > 0 else None,
                prescription_id=submitted_rx_id if submitted_rx_id and submitted_rx_id > 0 else None,
                medicine_id=batch.medicine_id,
                batch_id=batch.id,
                quantity=submitted_qty,
                distributed_by_id=current_user.id,
                notes=(request.form.get("notes") or "").strip() or None,
            )
            db.session.add(dist)
            db.session.flush()

            db.session.add(
                StockMovement(
                    medicine_id=batch.medicine_id,
                    batch_id=batch.id,
                    movement_type="OUT",
                    quantity=submitted_qty,
                    balance_after=batch.quantity_available,
                    reference_type="Distribution",
                    reference_id=dist.id,
                    remarks=f"Dispensed {dist.distribution_code} to {patient.patient_code}",
                    performed_by_id=current_user.id,
                )
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            flash(f"Distribution transaction failed: {exc}", "danger")
            return render_template("inventory/distribute.html", form=form), 500

        log_audit(
            action="DISTRIBUTE_MEDICINE",
            entity_type="MedicineDistribution",
            entity_id=dist.distribution_code,
            details=f"Dispensed {submitted_qty} x {batch.medicine.medicine_code} (batch {batch.batch_number}) to {patient.patient_code}",
        )
        flash(
            f"Dispensed {submitted_qty} {batch.medicine.unit} of {batch.medicine.name} ({dist.distribution_code}).",
            "success",
        )
        return redirect(url_for("inventory.distributions_history"))

    return render_template("inventory/distribute.html", form=form)


@inventory_bp.route("/distributions")
@login_required
def distributions_history():
    """View patient medicine distribution ledger."""
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = MedicineDistribution.query.join(Patient).join(Medicine)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (MedicineDistribution.distribution_code.ilike(like))
            | (Patient.full_name.ilike(like))
            | (Patient.patient_code.ilike(like))
            | (Medicine.name.ilike(like))
        )

    pagination = query.order_by(MedicineDistribution.distribution_date.desc()).paginate(
        page=page, per_page=15
    )
    return render_template(
        "inventory/distributions.html",
        pagination=pagination,
        distributions=pagination.items,
        q=q,
    )


@inventory_bp.route("/alerts")
@login_required
def alerts():
    """Dedicated low-stock and expiry alert center."""
    today = local_today()
    soon_cutoff = today + timedelta(days=45)

    medicines = Medicine.query.filter_by(is_active=True).order_by(Medicine.name.asc()).all()
    low_stock = [m for m in medicines if m.is_low_stock]

    expired_batches = (
        MedicineBatch.query.filter(
            MedicineBatch.quantity_available > 0, MedicineBatch.expiry_date < today
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .all()
    )
    expiring_soon_batches = (
        MedicineBatch.query.filter(
            MedicineBatch.quantity_available > 0,
            MedicineBatch.expiry_date >= today,
            MedicineBatch.expiry_date <= soon_cutoff,
        )
        .order_by(MedicineBatch.expiry_date.asc())
        .all()
    )

    return render_template(
        "inventory/alerts.html",
        low_stock=low_stock,
        expired_batches=expired_batches,
        expiring_soon_batches=expiring_soon_batches,
    )
