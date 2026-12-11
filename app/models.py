"""SQLAlchemy ORM models for the College Hospital Management System (CHMS)."""

from datetime import date, datetime, timezone
import uuid

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utc_now() -> datetime:
    """Return naive UTC timestamp compatible with SQLite and MySQL DATETIME."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_today() -> date:
    """Return current local date."""
    return datetime.now().date()


class TimestampMixin:
    """Reusable created_at and updated_at timestamp columns."""

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=utc_now, onupdate=utc_now, nullable=False
    )


class User(UserMixin, TimestampMixin, db.Model):
    """System user account with role-based access control."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(32), nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime, nullable=True)

    doctor_profile = db.relationship(
        "Doctor", back_populates="user", uselist=False
    )

    VALID_ROLES = ("admin", "doctor", "receptionist")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def has_role(self, *roles: str) -> bool:
        return self.role in roles

    @property
    def role_label(self) -> str:
        labels = {
            "admin": "Administrator",
            "doctor": "Doctor",
            "receptionist": "Receptionist / Staff",
        }
        return labels.get(self.role, self.role.title())

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class Doctor(TimestampMixin, db.Model):
    """Doctor profile and schedule metadata."""

    __tablename__ = "doctors"

    id = db.Column(db.Integer, primary_key=True)
    doctor_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    name = db.Column(db.String(120), nullable=False, index=True)
    qualification = db.Column(db.String(120), nullable=False)
    specialization = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    availability_days = db.Column(db.String(120), default="Mon-Sat", nullable=False)
    availability_start = db.Column(db.String(10), default="09:00", nullable=False)
    availability_end = db.Column(db.String(10), default="17:00", nullable=False)
    slot_duration_minutes = db.Column(db.Integer, default=15, nullable=False)
    is_available = db.Column(db.Boolean, default=True, nullable=False)
    account_status = db.Column(db.String(32), default="active", nullable=False, index=True)

    user = db.relationship("User", back_populates="doctor_profile")
    appointments = db.relationship(
        "Appointment", back_populates="doctor", lazy="dynamic"
    )
    visits = db.relationship("Visit", back_populates="doctor", lazy="dynamic")
    prescriptions = db.relationship(
        "Prescription", back_populates="doctor", lazy="dynamic"
    )

    def __repr__(self) -> str:
        return f"<Doctor {self.doctor_code} {self.name}>"


class Patient(TimestampMixin, db.Model):
    """Registered campus patient (Student, Staff, or Visitor)."""

    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    patient_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    qr_token = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: uuid.uuid4().hex,
    )
    category = db.Column(db.String(32), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False, index=True)
    usn = db.Column(db.String(32), unique=True, nullable=True, index=True)
    employee_id = db.Column(db.String(32), unique=True, nullable=True, index=True)
    department = db.Column(db.String(80), nullable=True, index=True)
    semester = db.Column(db.Integer, nullable=True)
    phone = db.Column(db.String(20), nullable=False, index=True)
    email = db.Column(db.String(120), nullable=True)
    date_of_birth = db.Column(db.Date, nullable=True)
    gender = db.Column(db.String(20), nullable=True)
    blood_group = db.Column(db.String(10), nullable=True)
    allergies = db.Column(db.String(255), nullable=True)
    address = db.Column(db.String(255), nullable=True)
    emergency_contact_name = db.Column(db.String(120), nullable=True)
    emergency_contact_phone = db.Column(db.String(20), nullable=True)
    registered_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    registration_date = db.Column(db.Date, default=local_today, nullable=False, index=True)

    appointments = db.relationship(
        "Appointment",
        back_populates="patient",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    visits = db.relationship(
        "Visit",
        back_populates="patient",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    prescriptions = db.relationship(
        "Prescription", back_populates="patient", lazy="dynamic"
    )
    distributions = db.relationship(
        "MedicineDistribution", back_populates="patient", lazy="dynamic"
    )

    CATEGORIES = ("Student", "Teaching Staff", "Non-Teaching Staff", "Visitor")

    @property
    def identifier_display(self) -> str:
        if self.usn:
            return self.usn
        if self.employee_id:
            return self.employee_id
        return self.patient_code

    @property
    def age(self) -> int | None:
        if not self.date_of_birth:
            return None
        today = local_today()
        return (
            today.year
            - self.date_of_birth.year
            - (
                (today.month, today.day)
                < (self.date_of_birth.month, self.date_of_birth.day)
            )
        )

    def __repr__(self) -> str:
        return f"<Patient {self.patient_code} {self.full_name}>"


class Appointment(TimestampMixin, db.Model):
    """Scheduled or walk-in doctor appointments."""

    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    appointment_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    appointment_date = db.Column(db.Date, nullable=False, index=True)
    time_slot = db.Column(db.String(16), nullable=False)
    visit_type = db.Column(db.String(20), default="Scheduled", nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), default="Scheduled", nullable=False, index=True)
    notes = db.Column(db.Text, nullable=True)
    created_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    patient = db.relationship("Patient", back_populates="appointments")
    doctor = db.relationship("Doctor", back_populates="appointments")
    visit = db.relationship("Visit", back_populates="appointment", uselist=False)

    STATUSES = ("Scheduled", "Confirmed", "Completed", "Cancelled", "No-show")
    ACTIVE_CONFLICT_STATUSES = ("Scheduled", "Confirmed", "Completed")

    __table_args__ = (
        Index("ix_appointment_doc_date_slot", "doctor_id", "appointment_date", "time_slot"),
    )

    def __repr__(self) -> str:
        return f"<Appointment {self.appointment_code} {self.status}>"


class Visit(TimestampMixin, db.Model):
    """Patient visit and clinical consultation record."""

    __tablename__ = "visits"

    id = db.Column(db.Integer, primary_key=True)
    visit_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    appointment_id = db.Column(
        db.Integer, db.ForeignKey("appointments.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    visit_datetime = db.Column(db.DateTime, default=datetime.now, nullable=False, index=True)
    visit_mode = db.Column(db.String(20), default="Walk-in", nullable=False)
    chief_complaint = db.Column(db.String(255), nullable=False)
    symptoms = db.Column(db.Text, nullable=True)

    # Vital signs
    bp = db.Column(db.String(20), nullable=True)
    temperature = db.Column(db.String(20), nullable=True)
    pulse_rate = db.Column(db.Integer, nullable=True)
    weight = db.Column(db.Float, nullable=True)
    height = db.Column(db.Float, nullable=True)

    # Clinical consultation notes entered strictly by doctor
    diagnosis = db.Column(db.String(255), nullable=True)
    diagnosis_category = db.Column(db.String(80), nullable=True, index=True)
    treatment_notes = db.Column(db.Text, nullable=True)
    follow_up_date = db.Column(db.Date, nullable=True)
    consultation_status = db.Column(
        db.String(24), default="Waiting", nullable=False, index=True
    )
    recorded_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    patient = db.relationship("Patient", back_populates="visits")
    doctor = db.relationship("Doctor", back_populates="visits")
    appointment = db.relationship("Appointment", back_populates="visit")
    prescriptions = db.relationship(
        "Prescription", back_populates="visit", lazy="dynamic"
    )
    distributions = db.relationship(
        "MedicineDistribution", back_populates="visit", lazy="dynamic"
    )

    DIAGNOSIS_CATEGORIES = (
        "Respiratory / Cold & Cough",
        "Fever / Viral Infection",
        "Gastrointestinal",
        "Injury / First Aid",
        "Headache / Neurological",
        "Dermatology / Allergy",
        "Eye / ENT",
        "Dental",
        "General Checkup",
        "Other",
    )

    def __repr__(self) -> str:
        return f"<Visit {self.visit_code} ({self.consultation_status})>"


class Prescription(TimestampMixin, db.Model):
    """Digital prescription linked to a visit, with finalization & amendment history."""

    __tablename__ = "prescriptions"

    id = db.Column(db.Integer, primary_key=True)
    prescription_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    visit_id = db.Column(
        db.Integer, db.ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id = db.Column(
        db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id = db.Column(
        db.Integer, db.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    prescription_date = db.Column(db.DateTime, default=datetime.now, nullable=False, index=True)
    diagnosis = db.Column(db.String(255), nullable=False)
    general_instructions = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default="Draft", nullable=False, index=True)
    finalized_at = db.Column(db.DateTime, nullable=True)
    finalized_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    version = db.Column(db.Integer, default=1, nullable=False)

    visit = db.relationship("Visit", back_populates="prescriptions")
    patient = db.relationship("Patient", back_populates="prescriptions")
    doctor = db.relationship("Doctor", back_populates="prescriptions")
    items = db.relationship(
        "PrescriptionItem",
        back_populates="prescription",
        cascade="all, delete-orphan",
        order_by="PrescriptionItem.id",
    )
    amendments = db.relationship(
        "PrescriptionAmendment",
        back_populates="prescription",
        cascade="all, delete-orphan",
        order_by="PrescriptionAmendment.version_number.desc()",
    )
    distributions = db.relationship(
        "MedicineDistribution", back_populates="prescription", lazy="dynamic"
    )

    @property
    def is_finalized(self) -> bool:
        return self.status == "Finalized"

    def __repr__(self) -> str:
        return f"<Prescription {self.prescription_code} v{self.version}>"


class PrescriptionItem(TimestampMixin, db.Model):
    """Individual medicine line item inside a prescription."""

    __tablename__ = "prescription_items"

    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(
        db.Integer, db.ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medicine_id = db.Column(
        db.Integer, db.ForeignKey("medicines.id", ondelete="SET NULL"), nullable=True, index=True
    )
    medicine_name = db.Column(db.String(150), nullable=False)
    dosage = db.Column(db.String(60), nullable=False)
    frequency = db.Column(db.String(60), nullable=False)
    duration = db.Column(db.String(60), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    instructions = db.Column(db.String(255), nullable=True)

    prescription = db.relationship("Prescription", back_populates="items")
    medicine = db.relationship("Medicine")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_prescription_item_qty_positive"),
    )


class PrescriptionAmendment(db.Model):
    """Immutable audit trail for amendments made to finalized prescriptions."""

    __tablename__ = "prescription_amendments"

    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(
        db.Integer, db.ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number = db.Column(db.Integer, nullable=False)
    amended_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    reason = db.Column(db.String(255), nullable=False)
    previous_snapshot = db.Column(db.Text, nullable=False)
    new_snapshot = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    prescription = db.relationship("Prescription", back_populates="amendments")
    amended_by = db.relationship("User")


class Medicine(TimestampMixin, db.Model):
    """Master medicine catalog item."""

    __tablename__ = "medicines"

    id = db.Column(db.Integer, primary_key=True)
    medicine_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    generic_name = db.Column(db.String(150), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, index=True)
    manufacturer = db.Column(db.String(120), nullable=True)
    unit = db.Column(db.String(32), default="Tablets", nullable=False)
    minimum_stock_level = db.Column(db.Integer, default=20, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    batches = db.relationship(
        "MedicineBatch",
        back_populates="medicine",
        cascade="all, delete-orphan",
        order_by="MedicineBatch.expiry_date.asc()",
    )
    stock_movements = db.relationship(
        "StockMovement", back_populates="medicine", lazy="dynamic"
    )
    distributions = db.relationship(
        "MedicineDistribution", back_populates="medicine", lazy="dynamic"
    )

    CATEGORIES = (
        "Analgesic & Antipyretic",
        "Antibiotic",
        "Antihistamine",
        "Gastrointestinal",
        "Respiratory",
        "First Aid & Antiseptic",
        "Vitamins & Supplements",
        "Eye / Ear Drops",
        "IV Fluids & Injections",
        "Other",
    )

    @property
    def usable_stock(self) -> int:
        today = local_today()
        return sum(
            b.quantity_available
            for b in self.batches
            if b.quantity_available > 0 and b.expiry_date >= today
        )

    @property
    def expired_stock(self) -> int:
        today = local_today()
        return sum(
            b.quantity_available
            for b in self.batches
            if b.quantity_available > 0 and b.expiry_date < today
        )

    @property
    def total_stock(self) -> int:
        return sum(b.quantity_available for b in self.batches)

    @property
    def is_low_stock(self) -> bool:
        return self.usable_stock <= self.minimum_stock_level

    @property
    def nearest_expiry(self) -> date | None:
        today = local_today()
        valid = [
            b.expiry_date
            for b in self.batches
            if b.quantity_available > 0 and b.expiry_date >= today
        ]
        return min(valid) if valid else None

    def __repr__(self) -> str:
        return f"<Medicine {self.medicine_code} {self.name}>"


class MedicineBatch(TimestampMixin, db.Model):
    """Batch-level medicine inventory tracking with expiry and non-negative constraints."""

    __tablename__ = "medicine_batches"

    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(
        db.Integer, db.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_number = db.Column(db.String(64), nullable=False, index=True)
    manufacturer = db.Column(db.String(120), nullable=True)
    purchase_date = db.Column(db.Date, default=local_today, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    quantity_received = db.Column(db.Integer, nullable=False)
    quantity_available = db.Column(db.Integer, nullable=False)
    unit_cost = db.Column(db.Float, nullable=True)
    notes = db.Column(db.String(255), nullable=True)

    medicine = db.relationship("Medicine", back_populates="batches")
    stock_movements = db.relationship(
        "StockMovement", back_populates="batch", lazy="dynamic"
    )
    distributions = db.relationship(
        "MedicineDistribution", back_populates="batch", lazy="dynamic"
    )

    __table_args__ = (
        UniqueConstraint("medicine_id", "batch_number", name="uq_medicine_batch_number"),
        CheckConstraint("quantity_available >= 0", name="ck_batch_qty_non_negative"),
        CheckConstraint("quantity_received >= 0", name="ck_batch_received_non_negative"),
    )

    @property
    def is_expired(self) -> bool:
        return self.expiry_date < local_today()

    @property
    def days_to_expiry(self) -> int:
        return (self.expiry_date - local_today()).days

    def __repr__(self) -> str:
        return f"<MedicineBatch {self.batch_number} avail={self.quantity_available}>"


class StockMovement(TimestampMixin, db.Model):
    """Immutable ledger of every batch stock addition, distribution, or adjustment."""

    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True)
    medicine_id = db.Column(
        db.Integer, db.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id = db.Column(
        db.Integer, db.ForeignKey("medicine_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    movement_type = db.Column(db.String(24), nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False)
    balance_after = db.Column(db.Integer, nullable=False)
    reference_type = db.Column(db.String(40), nullable=True)
    reference_id = db.Column(db.Integer, nullable=True)
    remarks = db.Column(db.String(255), nullable=True)
    performed_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    medicine = db.relationship("Medicine", back_populates="stock_movements")
    batch = db.relationship("MedicineBatch", back_populates="stock_movements")
    performed_by = db.relationship("User")


class MedicineDistribution(TimestampMixin, db.Model):
    """Record of medicines dispensed to patients."""

    __tablename__ = "medicine_distributions"

    id = db.Column(db.Integer, primary_key=True)
    distribution_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    patient_id = db.Column(
        db.Integer, db.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visit_id = db.Column(
        db.Integer, db.ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True
    )
    prescription_id = db.Column(
        db.Integer, db.ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    medicine_id = db.Column(
        db.Integer, db.ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id = db.Column(
        db.Integer, db.ForeignKey("medicine_batches.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity = db.Column(db.Integer, nullable=False)
    distribution_date = db.Column(db.DateTime, default=datetime.now, nullable=False, index=True)
    distributed_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    notes = db.Column(db.String(255), nullable=True)

    patient = db.relationship("Patient", back_populates="distributions")
    visit = db.relationship("Visit", back_populates="distributions")
    prescription = db.relationship("Prescription", back_populates="distributions")
    medicine = db.relationship("Medicine", back_populates="distributions")
    batch = db.relationship("MedicineBatch", back_populates="distributions")
    distributed_by = db.relationship("User")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_distribution_qty_positive"),
    )


class AuditLog(db.Model):
    """Security and operational audit log for sensitive actions."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    username = db.Column(db.String(64), nullable=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(40), nullable=True, index=True)
    entity_id = db.Column(db.String(64), nullable=True)
    details = db.Column(db.String(500), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)

    user = db.relationship("User")


class SystemSetting(db.Model):
    """Editable health centre configuration settings."""

    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False)
    value = db.Column(db.String(500), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
