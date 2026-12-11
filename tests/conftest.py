"""Pytest fixtures for College Hospital Management System (CHMS)."""

from datetime import date, timedelta
import re

import pytest

from app import create_app
from app.extensions import db
from app.models import Doctor, Medicine, MedicineBatch, Patient, User
from app.seed import seed_default_settings


@pytest.fixture
def app():
    """Create isolated Flask test app with in-memory SQLite database."""
    test_app = create_app("testing")
    with test_app.app_context():
        db.drop_all()
        db.create_all()
        seed_default_settings()

        admin = User(
            username="admin_test",
            email="admin@test.edu",
            full_name="Test Admin",
            role="admin",
            is_active=True,
        )
        admin.set_password("AdminPass123!")

        doc_user = User(
            username="doc_test",
            email="doc@test.edu",
            full_name="Dr. Test Rao",
            role="doctor",
            is_active=True,
        )
        doc_user.set_password("DoctorPass123!")

        recep = User(
            username="recep_test",
            email="recep@test.edu",
            full_name="Test Receptionist",
            role="receptionist",
            is_active=True,
        )
        recep.set_password("RecepPass123!")

        db.session.add_all([admin, doc_user, recep])
        db.session.flush()

        doctor = Doctor(
            doctor_code="DOC-001",
            user_id=doc_user.id,
            name="Dr. Test Rao",
            qualification="MBBS, MD",
            specialization="General Medicine",
            phone="+91-9876543210",
            email="doc@test.edu",
            availability_days="Mon-Sat",
            availability_start="09:00",
            availability_end="17:00",
            slot_duration_minutes=15,
            is_available=True,
            account_status="active",
        )
        db.session.add(doctor)

        patient = Patient(
            patient_code="CHMS-P-0001",
            category="Student",
            full_name="Aarav Test",
            usn="1SV24CB001",
            department="CSBS",
            semester=5,
            phone="+91-9900112233",
            email="aarav@test.edu",
            gender="Male",
            blood_group="O+",
        )
        db.session.add(patient)

        med = Medicine(
            medicine_code="MED-001",
            name="Paracetamol 500mg",
            generic_name="Acetaminophen",
            category="Analgesic & Antipyretic",
            unit="Tablets",
            minimum_stock_level=10,
        )
        db.session.add(med)
        db.session.flush()

        valid_batch = MedicineBatch(
            medicine_id=med.id,
            batch_number="B-VALID-01",
            purchase_date=date.today() - timedelta(days=10),
            expiry_date=date.today() + timedelta(days=180),
            quantity_received=50,
            quantity_available=50,
        )
        expired_batch = MedicineBatch(
            medicine_id=med.id,
            batch_number="B-EXP-01",
            purchase_date=date.today() - timedelta(days=400),
            expiry_date=date.today() - timedelta(days=5),
            quantity_received=20,
            quantity_available=20,
        )
        db.session.add_all([valid_batch, expired_batch])
        db.session.commit()

        yield test_app

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Flask test client."""
    return app.test_client()


def extract_csrf(response) -> str:
    """Extract CSRF token from HTML response."""
    html = response.get_data(as_text=True)
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match, "CSRF token not found in HTML response"
    return match.group(1)


def login_as(client, username: str, password: str):
    """Authenticate test client through the CSRF-protected login form."""
    get_resp = client.get("/auth/login")
    token = extract_csrf(get_resp)
    return client.post(
        "/auth/login",
        data={
            "csrf_token": token,
            "username": username,
            "password": password,
        },
        follow_redirects=True,
    )
