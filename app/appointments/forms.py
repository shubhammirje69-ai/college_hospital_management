"""WTForms for appointment booking."""

from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional

from app.models import local_today


class AppointmentForm(FlaskForm):
    """Book a scheduled or walk-in appointment."""

    patient_id = SelectField("Patient", coerce=int, validators=[DataRequired()])
    doctor_id = SelectField("Doctor", coerce=int, validators=[DataRequired()])
    appointment_date = DateField(
        "Appointment Date", default=local_today, validators=[DataRequired()]
    )
    time_slot = StringField("Time Slot (HH:MM)", validators=[DataRequired(), Length(max=16)])
    visit_type = SelectField(
        "Visit Type",
        choices=[("Scheduled", "Scheduled"), ("Walk-in", "Walk-in")],
        default="Scheduled",
        validators=[DataRequired()],
    )
    reason = StringField("Reason for Visit", validators=[DataRequired(), Length(min=3, max=255)])
    notes = TextAreaField("Reception Notes (Optional)", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Book Appointment")
