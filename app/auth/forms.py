"""WTForms for authentication, first-run setup, and password management."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp


class LoginForm(FlaskForm):
    """User sign-in form."""

    username = StringField(
        "Username or Email",
        validators=[DataRequired(message="Please enter your username or email."), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Please enter your password.")],
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")


class SetupAdminForm(FlaskForm):
    """First-run administrator initialization form."""

    full_name = StringField(
        "Administrator Full Name",
        validators=[DataRequired(), Length(min=3, max=120)],
    )
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=64),
            Regexp(r"^[A-Za-z0-9_.-]+$", message="Use letters, numbers, dots, underscores, or hyphens only."),
        ],
    )
    email = StringField(
        "Official Email",
        validators=[DataRequired(), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    seed_demo = BooleanField("Load synthetic campus demonstration dataset (for evaluation/testing)")
    submit = SubmitField("Complete Initial Setup")


class ChangePasswordForm(FlaskForm):
    """Authenticated user password update form."""

    current_password = PasswordField("Current Password", validators=[DataRequired()])
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")
