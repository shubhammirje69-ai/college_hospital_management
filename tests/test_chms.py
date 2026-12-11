"""Automated integration and security test suite for CHMS."""

from datetime import date, timedelta

from app.extensions import db
from app.models import (
    Appointment,
    Doctor,
    Medicine,
    MedicineBatch,
    MedicineDistribution,
    Patient,
    Prescription,
    PrescriptionAmendment,
    User,
    Visit,
)
from tests.conftest import extract_csrf, login_as


def test_login_logout_and_invalid_login(client):
    """Verify valid login, invalid password rejection, and POST logout."""
    # Invalid login
    resp = client.get("/auth/login")
    token = extract_csrf(resp)
    bad = client.post(
        "/auth/login",
        data={"csrf_token": token, "username": "admin_test", "password": "WrongPassword"},
        follow_redirects=True,
    )
    assert bad.status_code == 401
    assert "Invalid username/email or password" in bad.get_data(as_text=True)

    # Valid login
    ok = login_as(client, "admin_test", "AdminPass123!")
    assert ok.status_code == 200
    assert "Health Centre Operations Dashboard" in ok.get_data(as_text=True)

    # Logout
    logout_token = extract_csrf(ok)
    out = client.post("/auth/logout", data={"csrf_token": logout_token}, follow_redirects=True)
    assert out.status_code == 200
    assert "Sign In to CHMS" in out.get_data(as_text=True)

    # Dashboard requires authentication after logout
    unauth = client.get("/dashboard", follow_redirects=False)
    assert unauth.status_code == 302
    assert "/auth/login" in unauth.location


def test_role_based_access_and_unauthorized_prevention(client, app):
    """Verify server-side RBAC restricts admin, clinical, and reporting routes."""
    # Receptionist cannot access admin users, settings, reports, or prescriptions
    login_as(client, "recep_test", "RecepPass123!")
    assert client.get("/admin/users").status_code == 403
    assert client.get("/admin/settings").status_code == 403
    assert client.get("/reports/").status_code == 403
    assert client.get("/prescriptions/").status_code == 403
    assert client.get("/doctors/new").status_code == 403

    # Receptionist cannot see clinical summary PDF
    with app.app_context():
        p = Patient.query.first()
        pid = p.id
    assert client.get(f"/patients/{pid}/summary.pdf").status_code == 403

    # Logout and test Doctor role
    dash = client.get("/dashboard")
    client.post("/auth/logout", data={"csrf_token": extract_csrf(dash)})

    login_as(client, "doc_test", "DoctorPass123!")
    assert client.get("/admin/users").status_code == 403
    assert client.get("/prescriptions/").status_code == 200
    assert client.get("/reports/").status_code == 200


def test_patient_registration_duplicate_prevention_and_search(client, app):
    """Verify patient creation, duplicate USN rejection, and search filtering."""
    login_as(client, "recep_test", "RecepPass123!")

    # Register a new student
    form_page = client.get("/patients/new")
    token = extract_csrf(form_page)
    res = client.post(
        "/patients/new",
        data={
            "csrf_token": token,
            "category": "Student",
            "full_name": "Kavya Shetty",
            "usn": "1SV24CB099",
            "department": "CSBS",
            "semester": "5",
            "phone": "+91-9988776655",
            "email": "kavya@test.edu",
            "gender": "Female",
            "blood_group": "B+",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert "Kavya Shetty" in res.get_data(as_text=True)

    # Attempt duplicate USN registration
    form_page2 = client.get("/patients/new")
    token2 = extract_csrf(form_page2)
    dup = client.post(
        "/patients/new",
        data={
            "csrf_token": token2,
            "category": "Student",
            "full_name": "Duplicate Person",
            "usn": "1sv24cb099",
            "department": "CSBS",
            "semester": "5",
            "phone": "+91-9988776600",
        },
        follow_redirects=True,
    )
    assert dup.status_code == 409
    assert "already registered" in dup.get_data(as_text=True)

    # Search by USN
    search = client.get("/patients/?q=1SV24CB099")
    assert search.status_code == 200
    assert "Kavya Shetty" in search.get_data(as_text=True)

    # QR token lookup privacy check: QR token must not contain patient name or USN
    with app.app_context():
        p = Patient.query.filter_by(usn="1SV24CB099").first()
        assert "Kavya" not in p.qr_token
        assert "1SV24CB099" not in p.qr_token
        qr_res = client.get(f"/patients/scan/{p.qr_token}", follow_redirects=True)
        assert qr_res.status_code == 200
        assert "Kavya Shetty" in qr_res.get_data(as_text=True)


def test_doctor_management(client, app):
    """Verify admin can create and edit doctor profiles."""
    login_as(client, "admin_test", "AdminPass123!")
    page = client.get("/doctors/new")
    token = extract_csrf(page)
    res = client.post(
        "/doctors/new",
        data={
            "csrf_token": token,
            "name": "Dr. Meera Iyer",
            "qualification": "MBBS, DCH",
            "specialization": "General & Emergency",
            "phone": "+91-9811223344",
            "email": "meera@test.edu",
            "availability_days": "Mon-Fri",
            "availability_start": "10:00",
            "availability_end": "16:00",
            "slot_duration_minutes": "15",
            "user_id": "0",
            "is_available": "y",
            "account_status": "active",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert "Dr. Meera Iyer" in res.get_data(as_text=True)


def test_appointment_booking_and_conflict_prevention(client, app):
    """Verify booking works and overlapping slots for same doctor are blocked."""
    login_as(client, "recep_test", "RecepPass123!")
    with app.app_context():
        p_id = Patient.query.first().id
        d_id = Doctor.query.first().id

    tomorrow = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")

    page = client.get("/appointments/new")
    token = extract_csrf(page)
    ok = client.post(
        "/appointments/new",
        data={
            "csrf_token": token,
            "patient_id": str(p_id),
            "doctor_id": str(d_id),
            "appointment_date": tomorrow,
            "time_slot": "10:00",
            "visit_type": "Scheduled",
            "reason": "Fever checkup",
        },
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert "booked successfully" in ok.get_data(as_text=True)

    # Attempt overlapping booking at same date/slot/doctor
    page2 = client.get("/appointments/new")
    token2 = extract_csrf(page2)
    conflict = client.post(
        "/appointments/new",
        data={
            "csrf_token": token2,
            "patient_id": str(p_id),
            "doctor_id": str(d_id),
            "appointment_date": tomorrow,
            "time_slot": "10:00",
            "visit_type": "Scheduled",
            "reason": "Second overlapping attempt",
        },
        follow_redirects=True,
    )
    assert conflict.status_code == 409
    assert "already booked" in conflict.get_data(as_text=True)


def test_consultation_prescription_finalization_amendment_and_pdf(client, app):
    """Verify visit creation, doctor consultation, prescription finalization, amendment lock, and PDF."""
    login_as(client, "doc_test", "DoctorPass123!")
    with app.app_context():
        p_id = Patient.query.first().id
        d_id = Doctor.query.first().id
        med_id = Medicine.query.first().id

    # Create visit
    v_page = client.get("/consultations/new")
    v_token = extract_csrf(v_page)
    v_res = client.post(
        "/consultations/new",
        data={
            "csrf_token": v_token,
            "patient_id": str(p_id),
            "doctor_id": str(d_id),
            "visit_mode": "Walk-in",
            "chief_complaint": "Headache and mild fever",
            "bp": "120/80",
            "temperature": "100.2 F",
        },
        follow_redirects=True,
    )
    assert v_res.status_code == 200

    with app.app_context():
        visit = Visit.query.first()
        visit_id = visit.id

    # Update clinical consultation
    c_page = client.get(f"/consultations/{visit_id}")
    c_token = extract_csrf(c_page)
    c_res = client.post(
        f"/consultations/{visit_id}",
        data={
            "csrf_token": c_token,
            "chief_complaint": "Headache and mild fever",
            "diagnosis": "Viral Fever",
            "diagnosis_category": "Fever / Viral Infection",
            "treatment_notes": "Rest and hydration",
            "consultation_status": "Completed",
        },
        follow_redirects=True,
    )
    assert c_res.status_code == 200
    assert "Viral Fever" in c_res.get_data(as_text=True)

    # Create and finalize digital prescription
    rx_page = client.get(f"/prescriptions/new/{visit_id}")
    rx_token = extract_csrf(rx_page)
    rx_res = client.post(
        f"/prescriptions/new/{visit_id}",
        data={
            "csrf_token": rx_token,
            "diagnosis": "Viral Fever",
            "general_instructions": "Drink plenty of water",
            "action_mode": "finalize",
            "item_medicine_id[]": [str(med_id)],
            "item_medicine_name[]": ["Paracetamol 500mg"],
            "item_dosage[]": ["500 mg"],
            "item_frequency[]": ["1-0-1"],
            "item_duration[]": ["3 days"],
            "item_quantity[]": ["6"],
            "item_instructions[]": ["After food"],
        },
        follow_redirects=True,
    )
    assert rx_res.status_code == 200
    assert "Finalized" in rx_res.get_data(as_text=True)

    with app.app_context():
        rx = Prescription.query.first()
        rx_id = rx.id
        assert rx.status == "Finalized"
        assert rx.version == 1

    # Direct edit of finalized prescription must redirect to formal amendment
    edit_res = client.get(f"/prescriptions/{rx_id}/edit", follow_redirects=False)
    assert edit_res.status_code == 302
    assert "/amend" in edit_res.location

    # Formal amendment creates immutable PrescriptionAmendment and bumps version to 2
    am_page = client.get(f"/prescriptions/{rx_id}/amend")
    am_token = extract_csrf(am_page)
    am_res = client.post(
        f"/prescriptions/{rx_id}/amend",
        data={
            "csrf_token": am_token,
            "reason": "Extended duration from 3 to 5 days after review",
            "diagnosis": "Viral Fever",
            "general_instructions": "Drink plenty of water",
            "item_medicine_id[]": [str(med_id)],
            "item_medicine_name[]": ["Paracetamol 500mg"],
            "item_dosage[]": ["500 mg"],
            "item_frequency[]": ["1-0-1"],
            "item_duration[]": ["5 days"],
            "item_quantity[]": ["10"],
            "item_instructions[]": ["After food"],
        },
        follow_redirects=True,
    )
    assert am_res.status_code == 200
    with app.app_context():
        rx = db.session.get(Prescription, rx_id)
        assert rx.version == 2
        assert len(rx.amendments) == 1

    # PDF generation succeeds
    pdf = client.get(f"/prescriptions/{rx_id}/pdf")
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert pdf.data.startswith(b"%PDF")


def test_medicine_stock_expiry_and_negative_stock_validation(client, app):
    """Verify expired batch distribution is blocked, negative stock prevented, and valid distribution deducts stock."""
    login_as(client, "admin_test", "AdminPass123!")
    with app.app_context():
        p_id = Patient.query.first().id
        valid_b = MedicineBatch.query.filter_by(batch_number="B-VALID-01").first().id
        exp_b = MedicineBatch.query.filter_by(batch_number="B-EXP-01").first().id

    page = client.get("/inventory/distribute")
    token = extract_csrf(page)

    # 1. Expired batch must be blocked
    exp_res = client.post(
        "/inventory/distribute",
        data={
            "csrf_token": token,
            "patient_id": str(p_id),
            "visit_id": "0",
            "prescription_id": "0",
            "batch_id": str(exp_b),
            "quantity": "5",
        },
        follow_redirects=True,
    )
    assert exp_res.status_code == 400
    assert "Expired medicines cannot be distributed" in exp_res.get_data(as_text=True)

    # 2. Over-quantity (negative stock attempt) must be blocked
    over_res = client.post(
        "/inventory/distribute",
        data={
            "csrf_token": token,
            "patient_id": str(p_id),
            "visit_id": "0",
            "prescription_id": "0",
            "batch_id": str(valid_b),
            "quantity": "500",
        },
        follow_redirects=True,
    )
    assert over_res.status_code == 400
    assert "Negative stock is not allowed" in over_res.get_data(as_text=True)

    # 3. Valid distribution succeeds and reduces batch balance atomically
    ok_res = client.post(
        "/inventory/distribute",
        data={
            "csrf_token": token,
            "patient_id": str(p_id),
            "visit_id": "0",
            "prescription_id": "0",
            "batch_id": str(valid_b),
            "quantity": "10",
            "notes": "Dispensed 10 tablets",
        },
        follow_redirects=True,
    )
    assert ok_res.status_code == 200
    assert "Dispensed 10" in ok_res.get_data(as_text=True)

    with app.app_context():
        b = db.session.get(MedicineBatch, valid_b)
        assert b.quantity_available == 40
        assert MedicineDistribution.query.count() == 1


def test_reports_html_csv_and_pdf_generation(client):
    """Verify reporting dashboard, CSV export, and PDF export work with DB data."""
    login_as(client, "admin_test", "AdminPass123!")

    for rtype in ("visits_daily", "medicine_stock", "expired_medicines", "low_stock"):
        html_res = client.get(f"/reports/?type={rtype}")
        assert html_res.status_code == 200

        csv_res = client.get(f"/reports/export/csv?type={rtype}")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.mimetype

        pdf_res = client.get(f"/reports/export/pdf?type={rtype}")
        assert pdf_res.status_code == 200
        assert pdf_res.mimetype == "application/pdf"
        assert pdf_res.data.startswith(b"%PDF")


def test_first_run_setup_lockout_and_appointment_checkin_and_stock_writeoff(client, app):
    """Verify setup lockout after users exist, appointment check-in, QR PNG, and expired write-off."""
    # Setup route must redirect when users already exist
    setup_res = client.get("/auth/setup", follow_redirects=False)
    assert setup_res.status_code == 302
    assert "/auth/login" in setup_res.location

    login_as(client, "admin_test", "AdminPass123!")
    with app.app_context():
        p = Patient.query.first()
        d = Doctor.query.first()
        p_id, d_id = p.id, d.id
        exp_batch = MedicineBatch.query.filter_by(batch_number="B-EXP-01").first()
        exp_batch_id, med_id = exp_batch.id, exp_batch.medicine_id

    # QR PNG & Clinical Summary PDF
    qr_png = client.get(f"/patients/{p_id}/qr.png")
    assert qr_png.status_code == 200
    assert qr_png.mimetype == "image/png"
    assert qr_png.data.startswith(b"\x89PNG")

    summary_pdf = client.get(f"/patients/{p_id}/summary.pdf")
    assert summary_pdf.status_code == 200
    assert summary_pdf.data.startswith(b"%PDF")

    # Book appointment and check-in
    appt_page = client.get("/appointments/new")
    token = extract_csrf(appt_page)
    client.post(
        "/appointments/new",
        data={
            "csrf_token": token,
            "patient_id": str(p_id),
            "doctor_id": str(d_id),
            "appointment_date": date.today().strftime("%Y-%m-%d"),
            "time_slot": "11:15",
            "visit_type": "Scheduled",
            "reason": "Routine check",
        },
        follow_redirects=True,
    )
    with app.app_context():
        appt_id = Appointment.query.order_by(Appointment.id.desc()).first().id

    appts_list = client.get("/appointments/")
    checkin_token = extract_csrf(appts_list)
    checkin_res = client.post(
        f"/appointments/{appt_id}/check-in",
        data={"csrf_token": checkin_token},
        follow_redirects=True,
    )
    assert checkin_res.status_code == 200
    assert "Checked in patient" in checkin_res.get_data(as_text=True)

    # Write off expired batch
    med_page = client.get(f"/inventory/medicines/{med_id}")
    wo_token = extract_csrf(med_page)
    wo_res = client.post(
        f"/inventory/batches/{exp_batch_id}/write-off",
        data={"csrf_token": wo_token},
        follow_redirects=True,
    )
    assert wo_res.status_code == 200
    with app.app_context():
        b = db.session.get(MedicineBatch, exp_batch_id)
        assert b.quantity_available == 0


def test_receptionist_cannot_see_clinical_diagnosis_on_visit(client, app):
    """Ensure privacy: receptionist sees visit intake but not clinical diagnosis/treatment notes."""
    login_as(client, "doc_test", "DoctorPass123!")
    with app.app_context():
        p_id = Patient.query.first().id
        d_id = Doctor.query.first().id
        v = Visit(
            visit_code="VIS-PRIV-001",
            patient_id=p_id,
            doctor_id=d_id,
            chief_complaint="Stomach ache",
            diagnosis="Confidential Gastritis Diagnosis",
            treatment_notes="Confidential Treatment Advice",
            consultation_status="Completed",
        )
        db.session.add(v)
        db.session.commit()
        v_id = v.id

    doc_dash = client.get("/dashboard")
    client.post("/auth/logout", data={"csrf_token": extract_csrf(doc_dash)})

    login_as(client, "recep_test", "RecepPass123!")
    visit_html = client.get(f"/consultations/{v_id}").get_data(as_text=True)
    assert "Stomach ache" in visit_html
    assert "Confidential Gastritis Diagnosis" not in visit_html
    assert "Confidential Treatment Advice" not in visit_html

