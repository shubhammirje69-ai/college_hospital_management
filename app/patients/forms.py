"""WTForms for patient registration and profile editing."""

from flask_wtf import FlaskForm
from wtforms import DateField, IntegerField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, ValidationError


DEPARTMENT_CHOICES = [
    ("", "-- Select Department --"),
    ("CSBS", "Computer Science & Business Systems (CSBS)"),
    ("CSE", "Computer Science & Engineering (CSE)"),
    ("ISE", "Information Science & Engineering (ISE)"),
    ("AI & ML", "Artificial Intelligence & ML"),
    ("ECE", "Electronics & Communication (ECE)"),
    ("EEE", "Electrical & Electronics (EEE)"),
    ("ME", "Mechanical Engineering (ME)"),
    ("CE", "Civil Engineering (CE)"),
    ("Basic Sciences", "Basic Sciences & Humanities"),
    ("Administration", "Campus Administration"),
    ("Library & Labs", "Library & Laboratories"),
    ("Campus Guest", "Campus Guest / Visitor"),
    ("Other", "Other"),
]


class PatientForm(FlaskForm):
    """Patient registration and update form."""

    category = SelectField(
        "Patient Category",
        choices=[
            ("Student", "Student"),
            ("Teaching Staff", "Teaching Staff"),
            ("Non-Teaching Staff", "Non-Teaching Staff"),
            ("Visitor", "Other Authorized Visitor"),
        ],
        validators=[DataRequired()],
    )
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    usn = StringField("USN (Students)", validators=[Optional(), Length(max=32)])
    employee_id = StringField("Employee ID (Staff)", validators=[Optional(), Length(max=32)])
    department = SelectField("Department", choices=DEPARTMENT_CHOICES, validators=[Optional()])
    semester = IntegerField(
        "Semester (1–8 for Students)",
        validators=[Optional(), NumberRange(min=1, max=8, message="Semester must be between 1 and 8.")],
    )
    phone = StringField("Phone Number", validators=[DataRequired(), Length(min=7, max=20)])
    email = StringField("Email Address", validators=[Optional(), Email(), Length(max=120)])
    date_of_birth = DateField("Date of Birth", validators=[Optional()])
    gender = SelectField(
        "Gender",
        choices=[
            ("", "-- Select --"),
            ("Male", "Male"),
            ("Female", "Female"),
            ("Other", "Other"),
            ("Prefer not to say", "Prefer not to say"),
        ],
        validators=[Optional()],
    )
    blood_group = SelectField(
        "Blood Group",
        choices=[
            ("", "-- Unknown --"),
            ("A+", "A+"),
            ("A-", "A-"),
            ("B+", "B+"),
            ("B-", "B-"),
            ("AB+", "AB+"),
            ("AB-", "AB-"),
            ("O+", "O+"),
            ("O-", "O-"),
        ],
        validators=[Optional()],
    )
    allergies = StringField("Known Allergies", validators=[Optional(), Length(max=255)])
    address = StringField("Residential / Hostel Address", validators=[Optional(), Length(max=255)])
    emergency_contact_name = StringField(
        "Emergency Contact Name", validators=[Optional(), Length(max=120)]
    )
    emergency_contact_phone = StringField(
        "Emergency Contact Phone", validators=[Optional(), Length(max=20)]
    )
    submit = SubmitField("Save Patient")

    def validate_usn(self, field):
        if self.category.data == "Student" and not (field.data and field.data.strip()):
            raise ValidationError("USN is required for Student registrations.")

    def validate_employee_id(self, field):
        if self.category.data in ("Teaching Staff", "Non-Teaching Staff") and not (
            field.data and field.data.strip()
        ):
            raise ValidationError("Employee ID is required for Staff registrations.")
