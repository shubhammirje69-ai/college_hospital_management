"""Patient visit and medical consultation blueprint."""

from flask import Blueprint

consultations_bp = Blueprint("consultations", __name__, url_prefix="/consultations")

from app.consultations import routes  # noqa: E402, F401
