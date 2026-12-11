"""Shared utilities: RBAC decorators, audit logging, code generators, QR helpers."""

import base64
from datetime import datetime
from functools import wraps
from io import BytesIO

from flask import abort, current_app, flash, redirect, request, url_for
from flask_login import current_user
import qrcode

from app.extensions import db
from app.models import AuditLog, SystemSetting


def role_required(*roles: str):
    """Enforce server-side role-based access control on route handlers."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login", next=request.url))
            if not current_user.is_active:
                flash("Your account is deactivated. Contact the administrator.", "danger")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                log_audit(
                    action="UNAUTHORIZED_ACCESS",
                    entity_type="Route",
                    entity_id=request.endpoint or request.path,
                    details=f"Role '{current_user.role}' attempted access to {request.path}",
                )
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


def log_audit(
    action: str,
    entity_type: str | None = None,
    entity_id: str | int | None = None,
    details: str | None = None,
    user=None,
) -> None:
    """Persist a privacy-conscious security/operational audit log entry."""
    actor = user
    if actor is None and current_user and getattr(current_user, "is_authenticated", False):
        actor = current_user

    ip_addr = None
    try:
        ip_addr = request.remote_addr
    except RuntimeError:
        ip_addr = None

    entry = AuditLog(
        user_id=actor.id if actor else None,
        username=actor.username if actor else "anonymous",
        action=action[:80],
        entity_type=entity_type[:40] if entity_type else None,
        entity_id=str(entity_id)[:64] if entity_id is not None else None,
        details=details[:500] if details else None,
        ip_address=ip_addr[:45] if ip_addr else None,
    )
    db.session.add(entry)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()


def generate_sequence_code(
    prefix: str,
    model_cls,
    field_name: str,
    with_date: bool = False,
    width: int = 4,
) -> str:
    """Generate a unique readable identifier such as CHMS-P-0001 or VIS-20261210-001."""
    if with_date:
        date_part = datetime.now().strftime("%Y%m%d")
        full_prefix = f"{prefix}-{date_part}-"
    else:
        full_prefix = f"{prefix}-"

    column = getattr(model_cls, field_name)
    latest = (
        db.session.query(column)
        .filter(column.like(f"{full_prefix}%"))
        .order_by(column.desc())
        .first()
    )
    next_num = 1
    if latest and latest[0]:
        tail = latest[0][len(full_prefix) :]
        if tail.isdigit():
            next_num = int(tail) + 1
    return f"{full_prefix}{next_num:0{width}d}"


def get_setting(key: str, default: str = "") -> str:
    """Fetch setting from database or fallback to Flask config/default."""
    row = SystemSetting.query.filter_by(key=key).first()
    if row:
        return row.value
    return str(current_app.config.get(key.upper(), default))


def get_health_centre_info() -> dict[str, str]:
    """Return health centre header details for prescriptions, PDFs, and UI."""
    return {
        "health_centre_name": get_setting(
            "health_centre_name",
            current_app.config.get("HEALTH_CENTRE_NAME", "Engineering College Health Centre"),
        ),
        "college_name": get_setting(
            "college_name",
            current_app.config.get("COLLEGE_NAME", "VTU Affiliated Engineering College"),
        ),
        "phone": get_setting(
            "health_centre_phone",
            current_app.config.get("HEALTH_CENTRE_PHONE", "+91-80-23456789"),
        ),
        "email": get_setting(
            "health_centre_email",
            current_app.config.get("HEALTH_CENTRE_EMAIL", "healthcentre@college.edu.in"),
        ),
        "address": get_setting(
            "health_centre_address",
            current_app.config.get(
                "HEALTH_CENTRE_ADDRESS", "Campus Medical Wing, Academic Block Road, Karnataka"
            ),
        ),
    }


def generate_qr_png_bytes(payload: str) -> bytes:
    """Create a crisp PNG QR code from an opaque identifier/URL payload."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_base64(payload: str) -> str:
    """Return base64-encoded PNG data URI for embedding QR in templates or PDFs."""
    raw = generate_qr_png_bytes(payload)
    return base64.b64encode(raw).decode("ascii")
