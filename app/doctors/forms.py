"""WTForms for doctor profile and availability management."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, IntegerField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional


class DoctorForm(FlaskForm):
    """Add or edit doctor profile."""

    name = StringField("Doctor Full Name", validators=[DataRequired(), Length(min=3, max=120)])
    qualification = StringField(
        "Qualification (e.g. MBBS, MD)", validators=[DataRequired(), Length(max=120)]
    )
    specialization = StringField(
        "Specialization", validators=[DataRequired(), Length(max=120)]
    )
    phone = StringField("Phone Number", validators=[DataRequired(), Length(min=7, max=20)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    availability_days = StringField(
        "Available Days (e.g. Mon-Sat)",
        default="Mon-Sat",
        validators=[DataRequired(), Length(max=120)],
    )
    availability_start = StringField(
        "Start Time (HH:MM)",
        default="09:00",
        validators=[DataRequired(), Length(max=10)],
    )
    availability_end = StringField(
        "End Time (HH:MM)",
        default="17:00",
        validators=[DataRequired(), Length(max=10)],
    )
    slot_duration_minutes = IntegerField(
        "Slot Duration (minutes)",
        default=15,
        validators=[DataRequired(), NumberRange(min=5, max=60)],
    )
    user_id = SelectField(
        "Link Login Account (optional)",
        coerce=int,
        validators=[Optional()],
    )
    is_available = BooleanField("Currently Available for Consultations", default=True)
    account_status = SelectField(
        "Account Status",
        choices=[
            ("active", "Active"),
            ("on_leave", "On Leave"),
            ("inactive", "Inactive"),
        ],
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Doctor Profile")
