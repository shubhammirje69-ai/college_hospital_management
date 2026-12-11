"""WTForms for patient visit intake and doctor medical consultations."""

from flask_wtf import FlaskForm
from wtforms import DateField, FloatField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from app.models import Visit


class VisitCreateForm(FlaskForm):
    """Record a walk-in or scheduled patient visit and initial vitals."""

    patient_id = SelectField("Patient", coerce=int, validators=[DataRequired()])
    doctor_id = SelectField("Assigned Doctor", coerce=int, validators=[DataRequired()])
    visit_mode = SelectField(
        "Visit Mode",
        choices=[("Walk-in", "Walk-in"), ("Scheduled", "Scheduled")],
        default="Walk-in",
        validators=[DataRequired()],
    )
    chief_complaint = StringField(
        "Chief Complaint", validators=[DataRequired(), Length(min=3, max=255)]
    )
    symptoms = TextAreaField("Symptoms / Intake Notes", validators=[Optional(), Length(max=1000)])
    bp = StringField("Blood Pressure (e.g. 120/80 mmHg)", validators=[Optional(), Length(max=20)])
    temperature = StringField("Temperature (e.g. 98.6 F)", validators=[Optional(), Length(max=20)])
    pulse_rate = IntegerField(
        "Pulse Rate (bpm)",
        validators=[Optional(), NumberRange(min=30, max=240)],
    )
    weight = FloatField("Weight (kg)", validators=[Optional(), NumberRange(min=1, max=300)])
    height = FloatField("Height (cm)", validators=[Optional(), NumberRange(min=30, max=260)])
    submit = SubmitField("Record Patient Visit")


class ConsultationUpdateForm(FlaskForm):
    """Doctor consultation form — clinical diagnosis & treatment entered manually."""

    chief_complaint = StringField(
        "Chief Complaint", validators=[DataRequired(), Length(min=3, max=255)]
    )
    symptoms = TextAreaField("Symptoms", validators=[Optional(), Length(max=1500)])
    bp = StringField("Blood Pressure", validators=[Optional(), Length(max=20)])
    temperature = StringField("Temperature", validators=[Optional(), Length(max=20)])
    pulse_rate = IntegerField(
        "Pulse Rate (bpm)", validators=[Optional(), NumberRange(min=30, max=240)]
    )
    weight = FloatField("Weight (kg)", validators=[Optional(), NumberRange(min=1, max=300)])
    height = FloatField("Height (cm)", validators=[Optional(), NumberRange(min=30, max=260)])
    diagnosis = StringField("Clinical Diagnosis", validators=[Optional(), Length(max=255)])
    diagnosis_category = SelectField(
        "Diagnosis Category",
        choices=[("", "-- Select Category --")]
        + [(c, c) for c in Visit.DIAGNOSIS_CATEGORIES],
        validators=[Optional()],
    )
    treatment_notes = TextAreaField(
        "Treatment & Advice Notes", validators=[Optional(), Length(max=2000)]
    )
    follow_up_date = DateField("Follow-up Date (Optional)", validators=[Optional()])
    consultation_status = SelectField(
        "Consultation Status",
        choices=[
            ("Waiting", "Waiting"),
            ("In Consultation", "In Consultation"),
            ("Completed", "Completed"),
        ],
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Consultation Record")
