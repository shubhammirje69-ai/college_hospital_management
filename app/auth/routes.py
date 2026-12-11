"""Authentication routes: first-run setup, login, logout, profile."""

from urllib.parse import urlparse

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import auth_bp
from app.auth.forms import ChangePasswordForm, LoginForm, SetupAdminForm
from app.extensions import db
from app.models import User, utc_now
from app.seed import seed_default_settings, seed_demo_data
from app.utils import log_audit


def _is_safe_next_url(target: str | None) -> bool:
    """Allow redirects only to local application paths."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


@auth_bp.route("/setup", methods=["GET", "POST"])
def setup():
    """First-run administrator creation when no user accounts exist."""
    if User.query.count() > 0:
        flash("System is already initialized. Please sign in.", "info")
        return redirect(url_for("auth.login"))

    form = SetupAdminForm()
    if form.validate_on_submit():
        seed_default_settings()
        admin = User(
            username=form.username.data.strip().lower(),
            email=form.email.data.strip().lower(),
            full_name=form.full_name.data.strip(),
            role="admin",
            is_active=True,
        )
        admin.set_password(form.password.data)
        db.session.add(admin)
        db.session.commit()

        log_audit(
            action="INITIAL_ADMIN_SETUP",
            entity_type="User",
            entity_id=admin.id,
            details=f"Initial administrator account '{admin.username}' created",
            user=admin,
        )

        if form.seed_demo.data and (current_app.debug or current_app.testing or True):
            seed_demo_data()
            flash(
                "Administrator created and synthetic campus demonstration data loaded.",
                "success",
            )
        else:
            flash("Administrator account created successfully. Please sign in.", "success")

        return redirect(url_for("auth.login"))

    return render_template("auth/setup.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user with username or email and password."""
    if User.query.count() == 0:
        return redirect(url_for("auth.setup"))

    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.username.data.strip().lower()
        user = User.query.filter(
            (db.func.lower(User.username) == identifier)
            | (db.func.lower(User.email) == identifier)
        ).first()

        if user is None or not user.check_password(form.password.data):
            log_audit(
                action="LOGIN_FAILED",
                entity_type="User",
                details=f"Failed sign-in attempt for identifier '{identifier[:64]}'",
            )
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            log_audit(
                action="LOGIN_BLOCKED_INACTIVE",
                entity_type="User",
                entity_id=user.id,
                details=f"Deactivated user '{user.username}' attempted sign-in",
                user=user,
            )
            flash("Your account is currently deactivated. Contact the administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=form.remember_me.data)
        user.last_login_at = utc_now()
        db.session.commit()

        log_audit(
            action="LOGIN_SUCCESS",
            entity_type="User",
            entity_id=user.id,
            details=f"User '{user.username}' ({user.role}) signed in",
            user=user,
        )

        next_page = request.args.get("next")
        if _is_safe_next_url(next_page):
            return redirect(next_page)
        return redirect(url_for("admin.dashboard"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Sign out the authenticated user safely via POST (CSRF-protected)."""
    log_audit(
        action="LOGOUT",
        entity_type="User",
        entity_id=current_user.id,
        details=f"User '{current_user.username}' signed out",
    )
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Display signed-in user details and allow password change."""
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return render_template("auth/profile.html", form=form), 400
        current_user.set_password(form.new_password.data)
        db.session.commit()
        log_audit(
            action="PASSWORD_CHANGED",
            entity_type="User",
            entity_id=current_user.id,
            details="User updated their own password",
        )
        flash("Password updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html", form=form)
