"""WTForms for digital prescriptions and formal amendments."""

from flask_wtf import FlaskForm
from wtforms import HiddenField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class PrescriptionForm(FlaskForm):
    """Header fields for a prescription (items parsed dynamically from form arrays)."""

    diagnosis = StringField("Diagnosis", validators=[DataRequired(), Length(min=2, max=255)])
    general_instructions = TextAreaField(
        "General Instructions & Advice", validators=[Optional(), Length(max=1500)]
    )
    action_mode = HiddenField("Action Mode", default="draft")
    submit = SubmitField("Save Prescription")


class PrescriptionAmendForm(FlaskForm):
    """Formal amendment form for finalized prescriptions."""

    reason = StringField(
        "Reason for Amendment",
        validators=[DataRequired(message="An amendment reason is required."), Length(min=5, max=255)],
    )
    diagnosis = StringField("Updated Diagnosis", validators=[DataRequired(), Length(min=2, max=255)])
    general_instructions = TextAreaField(
        "Updated General Instructions", validators=[Optional(), Length(max=1500)]
    )
    submit = SubmitField("Record Amendment")
