"""WTForms for user management and system settings."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, Optional, Regexp


class UserCreateForm(FlaskForm):
    """Create a new CHMS user account."""

    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=64),
            Regexp(r"^[A-Za-z0-9_.-]+$", message="Invalid username characters."),
        ],
    )
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    role = SelectField(
        "Role",
        choices=[
            ("admin", "Administrator"),
            ("doctor", "Doctor"),
            ("receptionist", "Receptionist / Hospital Staff"),
        ],
        validators=[DataRequired()],
    )
    password = PasswordField("Initial Password", validators=[DataRequired(), Length(min=8, max=128)])
    is_active = BooleanField("Account Active", default=True)
    submit = SubmitField("Create User")


class UserEditForm(FlaskForm):
    """Edit an existing CHMS user account."""

    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email Address", validators=[DataRequired(), Email(), Length(max=120)])
    role = SelectField(
        "Role",
        choices=[
            ("admin", "Administrator"),
            ("doctor", "Doctor"),
            ("receptionist", "Receptionist / Hospital Staff"),
        ],
        validators=[DataRequired()],
    )
    new_password = PasswordField(
        "Reset Password (leave blank to keep existing)",
        validators=[Optional(), Length(min=8, max=128)],
    )
    is_active = BooleanField("Account Active")
    submit = SubmitField("Save Changes")


class SystemSettingsForm(FlaskForm):
    """Edit health centre branding and contact settings."""

    health_centre_name = StringField("Health Centre Name", validators=[DataRequired(), Length(max=200)])
    college_name = StringField("College / Institution Name", validators=[DataRequired(), Length(max=200)])
    health_centre_phone = StringField("Contact Phone", validators=[DataRequired(), Length(max=40)])
    health_centre_email = StringField("Contact Email", validators=[DataRequired(), Email(), Length(max=120)])
    health_centre_address = StringField("Campus Address", validators=[DataRequired(), Length(max=300)])
    submit = SubmitField("Save Settings")
