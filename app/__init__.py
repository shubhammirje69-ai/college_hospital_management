"""Flask application factory and CLI commands for CHMS."""

from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template

from config import config_map
from app.extensions import csrf, db, login_manager, migrate
from app.models import User


def create_app(config_name: str = "default") -> Flask:
    """Create and configure the Flask application instance."""
    load_dotenv()

    app = Flask(__name__, instance_relative_config=True)
    cfg = config_map.get(config_name, config_map["default"])
    app.config.from_object(cfg)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register blueprints
    from app.auth import auth_bp
    from app.admin import admin_bp
    from app.patients import patients_bp
    from app.doctors import doctors_bp
    from app.appointments import appointments_bp
    from app.consultations import consultations_bp
    from app.prescriptions import prescriptions_bp
    from app.inventory import inventory_bp
    from app.reports import reports_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(patients_bp)
    app.register_blueprint(doctors_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(consultations_bp)
    app.register_blueprint(prescriptions_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)

    # Context processor for branding across all templates
    @app.context_processor
    def inject_branding():
        from app.utils import get_health_centre_info

        try:
            info = get_health_centre_info()
        except Exception:
            info = {
                "health_centre_name": app.config.get(
                    "HEALTH_CENTRE_NAME", "Engineering College Health Centre"
                ),
                "college_name": app.config.get(
                    "COLLEGE_NAME", "VTU Affiliated Engineering College"
                ),
                "phone": app.config.get("HEALTH_CENTRE_PHONE", ""),
                "email": app.config.get("HEALTH_CENTRE_EMAIL", ""),
                "address": app.config.get("HEALTH_CENTRE_ADDRESS", ""),
            }
        return {"hc_info": info}

    # Custom error handlers
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # Ensure tables exist cleanly on startup if not using migrations yet
    with app.app_context():
        from app import models  # noqa: F401

        db.create_all()

    # CLI commands
    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        print("Database tables initialized successfully.")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Seed synthetic VTU campus demonstration data."""
        from app.seed import seed_demo_data

        accounts = seed_demo_data()
        print("Synthetic campus demo data seeded successfully.")
        if accounts:
            print("Created demo accounts (development/evaluation only):")
            for role_key, creds in accounts.items():
                print(f"  - {role_key}: {creds}")

    return app
