"""WTForms for medicine catalog, batch stock intake, and patient medicine distribution."""

from flask_wtf import FlaskForm
from wtforms import DateField, FloatField, IntegerField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from app.models import Medicine, local_today


class MedicineForm(FlaskForm):
    """Create or edit master medicine catalog record."""

    name = StringField("Medicine Name", validators=[DataRequired(), Length(min=2, max=150)])
    generic_name = StringField(
        "Generic Name", validators=[DataRequired(), Length(min=2, max=150)]
    )
    category = SelectField(
        "Category",
        choices=[(c, c) for c in Medicine.CATEGORIES],
        validators=[DataRequired()],
    )
    manufacturer = StringField("Manufacturer", validators=[Optional(), Length(max=120)])
    unit = SelectField(
        "Dispensing Unit",
        choices=[
            ("Tablets", "Tablets"),
            ("Capsules", "Capsules"),
            ("Bottles", "Bottles"),
            ("Sachets", "Sachets"),
            ("Vials", "Vials"),
            ("Tubes", "Tubes"),
            ("Strips", "Strips"),
            ("Units", "Units"),
        ],
        validators=[DataRequired()],
    )
    minimum_stock_level = IntegerField(
        "Minimum Stock Alert Level",
        default=20,
        validators=[DataRequired(), NumberRange(min=0, max=10000)],
    )
    description = StringField("Notes / Storage Info", validators=[Optional(), Length(max=255)])
    submit = SubmitField("Save Medicine")


class BatchStockInForm(FlaskForm):
    """Record incoming batch stock for a medicine."""

    batch_number = StringField("Batch Number", validators=[DataRequired(), Length(min=2, max=64)])
    manufacturer = StringField("Manufacturer", validators=[Optional(), Length(max=120)])
    purchase_date = DateField("Purchase Date", default=local_today, validators=[DataRequired()])
    expiry_date = DateField("Expiry Date", validators=[DataRequired()])
    quantity_received = IntegerField(
        "Quantity Received",
        validators=[DataRequired(), NumberRange(min=1, max=100000)],
    )
    unit_cost = FloatField("Unit Cost (INR)", validators=[Optional(), NumberRange(min=0)])
    notes = StringField("Supplier / Invoice Notes", validators=[Optional(), Length(max=255)])
    submit = SubmitField("Add Batch Stock")


class MedicineDistributionForm(FlaskForm):
    """Distribute non-expired medicine from a specific batch to a patient."""

    patient_id = SelectField("Patient", coerce=int, validators=[DataRequired()])
    visit_id = SelectField("Linked Visit (Optional)", coerce=int, validators=[Optional()])
    prescription_id = SelectField(
        "Linked Prescription (Optional)", coerce=int, validators=[Optional()]
    )
    batch_id = SelectField("Medicine & Batch (Non-Expired Only)", coerce=int, validators=[DataRequired()])
    quantity = IntegerField(
        "Quantity to Distribute",
        validators=[DataRequired(), NumberRange(min=1, max=10000)],
    )
    notes = StringField("Distribution Notes", validators=[Optional(), Length(max=255)])
    submit = SubmitField("Dispense Medicine")
