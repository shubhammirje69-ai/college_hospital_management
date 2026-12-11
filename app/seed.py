"""Synthetic development data seeder for CHMS (VTU Campus Demonstration)."""

from datetime import date, datetime, timedelta
import os

from app.extensions import db
from app.models import (
    Appointment,
    Doctor,
    Medicine,
    MedicineBatch,
    MedicineDistribution,
    Patient,
    Prescription,
    PrescriptionItem,
    StockMovement,
    SystemSetting,
    User,
    Visit,
)
from app.utils import log_audit


def seed_default_settings() -> None:
    """Ensure baseline health centre configuration settings exist."""
    defaults = [
        (
            "health_centre_name",
            "VTU Campus Health Centre",
            "Official name displayed on prescriptions and reports",
        ),
        (
            "college_name",
            "Sri Vidya Institute of Technology (VTU Affiliated)",
            "Parent engineering college name",
        ),
        (
            "health_centre_phone",
            "+91-80-28604123",
            "Health centre emergency & reception contact number",
        ),
        (
            "health_centre_email",
            "healthcentre@svit-campus.edu.in",
            "Official health centre contact email",
        ),
        (
            "health_centre_address",
            "Medical Wing, Ground Floor, Campus Avenue, Bengaluru - 560064",
            "Health centre campus address",
        ),
    ]
    for key, value, desc in defaults:
        if not SystemSetting.query.filter_by(key=key).first():
            db.session.add(SystemSetting(key=key, value=value, description=desc))
    db.session.commit()


def seed_demo_data(admin_password: str | None = None) -> dict[str, str]:
    """Populate realistic synthetic campus data if database has no patients/users yet."""
    seed_default_settings()

    demo_pwd = admin_password or os.environ.get("CHMS_DEMO_PASSWORD", "ChmsDemo@2026")
    created_accounts: dict[str, str] = {}

    if User.query.count() == 0:
        admin = User(
            username="admin",
            email="admin@svit-campus.edu.in",
            full_name="Rajeshwari Kulkarni (Admin)",
            role="admin",
            is_active=True,
        )
        admin.set_password(demo_pwd)

        doc_user_1 = User(
            username="dr.ananya",
            email="ananya.rao@svit-campus.edu.in",
            full_name="Dr. Ananya Rao",
            role="doctor",
            is_active=True,
        )
        doc_user_1.set_password(demo_pwd)

        doc_user_2 = User(
            username="dr.karthik",
            email="karthik.sharma@svit-campus.edu.in",
            full_name="Dr. Karthik Sharma",
            role="doctor",
            is_active=True,
        )
        doc_user_2.set_password(demo_pwd)

        recep = User(
            username="reception",
            email="reception@svit-campus.edu.in",
            full_name="Meenakshi Hegde",
            role="receptionist",
            is_active=True,
        )
        recep.set_password(demo_pwd)

        db.session.add_all([admin, doc_user_1, doc_user_2, recep])
        db.session.commit()
        created_accounts = {
            "admin": f"admin / {demo_pwd}",
            "doctor_1": f"dr.ananya / {demo_pwd}",
            "doctor_2": f"dr.karthik / {demo_pwd}",
            "receptionist": f"reception / {demo_pwd}",
        }
    else:
        admin = User.query.filter_by(role="admin").first()
        doc_user_1 = User.query.filter_by(username="dr.ananya").first()
        doc_user_2 = User.query.filter_by(username="dr.karthik").first()
        recep = User.query.filter_by(role="receptionist").first()

    if Doctor.query.count() == 0:
        d1 = Doctor(
            doctor_code="DOC-001",
            user_id=doc_user_1.id if doc_user_1 else None,
            name="Dr. Ananya Rao",
            qualification="MBBS, MD (General Medicine)",
            specialization="General Medicine",
            phone="+91-9845011223",
            email="ananya.rao@svit-campus.edu.in",
            availability_days="Mon-Sat",
            availability_start="09:00",
            availability_end="16:30",
            slot_duration_minutes=15,
            is_available=True,
            account_status="active",
        )
        d2 = Doctor(
            doctor_code="DOC-002",
            user_id=doc_user_2.id if doc_user_2 else None,
            name="Dr. Karthik Sharma",
            qualification="MBBS, D.Ortho",
            specialization="Orthopaedics & Sports Injury",
            phone="+91-9845022334",
            email="karthik.sharma@svit-campus.edu.in",
            availability_days="Mon-Fri",
            availability_start="10:00",
            availability_end="17:00",
            slot_duration_minutes=15,
            is_available=True,
            account_status="active",
        )
        d3 = Doctor(
            doctor_code="DOC-003",
            name="Dr. Deepa Menon",
            qualification="MBBS, DGO",
            specialization="Family & Preventive Care",
            phone="+91-9845033445",
            email="deepa.menon@svit-campus.edu.in",
            availability_days="Tue, Thu, Sat",
            availability_start="09:30",
            availability_end="14:00",
            slot_duration_minutes=15,
            is_available=True,
            account_status="active",
        )
        db.session.add_all([d1, d2, d3])
        db.session.commit()
    else:
        d1, d2 = Doctor.query.order_by(Doctor.id.asc()).limit(2).all()

    today = date.today()

    if Patient.query.count() == 0:
        patients_data = [
            Patient(
                patient_code="CHMS-P-0001",
                category="Student",
                full_name="Aarav Deshmukh",
                usn="1SV24CB001",
                department="CSBS",
                semester=5,
                phone="+91-9900112201",
                email="aarav.cb24@svit-campus.edu.in",
                date_of_birth=date(2005, 4, 14),
                gender="Male",
                blood_group="O+",
                allergies="None known",
                address="Hostel Block B, Room 214",
                emergency_contact_name="Suresh Deshmukh",
                emergency_contact_phone="+91-9845111001",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=25),
            ),
            Patient(
                patient_code="CHMS-P-0002",
                category="Student",
                full_name="Sneha Nair",
                usn="1SV24CS042",
                department="CSE",
                semester=5,
                phone="+91-9900112202",
                email="sneha.cs24@svit-campus.edu.in",
                date_of_birth=date(2005, 8, 22),
                gender="Female",
                blood_group="A+",
                allergies="Sulfa drugs",
                address="Girls Hostel Wing A, Room 108",
                emergency_contact_name="Prakash Nair",
                emergency_contact_phone="+91-9845111002",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=20),
            ),
            Patient(
                patient_code="CHMS-P-0003",
                category="Student",
                full_name="Rohan Gowda",
                usn="1SV23EC019",
                department="ECE",
                semester=7,
                phone="+91-9900112203",
                email="rohan.ec23@svit-campus.edu.in",
                date_of_birth=date(2004, 1, 9),
                gender="Male",
                blood_group="B+",
                allergies="Dust allergy",
                address="Yelahanka New Town, Bengaluru",
                emergency_contact_name="Manjunath Gowda",
                emergency_contact_phone="+91-9845111003",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=14),
            ),
            Patient(
                patient_code="CHMS-P-0004",
                category="Student",
                full_name="Pooja Joshi",
                usn="1SV24CB018",
                department="CSBS",
                semester=5,
                phone="+91-9900112204",
                email="pooja.cb24@svit-campus.edu.in",
                date_of_birth=date(2005, 11, 3),
                gender="Female",
                blood_group="AB+",
                allergies="None known",
                address="Girls Hostel Wing B, Room 302",
                emergency_contact_name="Anil Joshi",
                emergency_contact_phone="+91-9845111004",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=7),
            ),
            Patient(
                patient_code="CHMS-P-0005",
                category="Teaching Staff",
                full_name="Prof. Vikram Bhat",
                employee_id="EMP-FAC-104",
                department="CSBS",
                phone="+91-9900112205",
                email="vikram.bhat@svit-campus.edu.in",
                date_of_birth=date(1982, 6, 18),
                gender="Male",
                blood_group="O+",
                allergies="Penicillin",
                address="Faculty Quarters Q-12, Campus",
                emergency_contact_name="Kavya Bhat",
                emergency_contact_phone="+91-9845111005",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=18),
            ),
            Patient(
                patient_code="CHMS-P-0006",
                category="Non-Teaching Staff",
                full_name="Mahesh Kumar",
                employee_id="EMP-STF-211",
                department="Mechanical Lab",
                phone="+91-9900112206",
                email="mahesh.lab@svit-campus.edu.in",
                date_of_birth=date(1978, 3, 27),
                gender="Male",
                blood_group="A-",
                allergies="None known",
                address="Doddaballapur Road, Bengaluru",
                emergency_contact_name="Lakshmi Kumar",
                emergency_contact_phone="+91-9845111006",
                registered_by_id=recep.id if recep else None,
                registration_date=today - timedelta(days=3),
            ),
            Patient(
                patient_code="CHMS-P-0007",
                category="Visitor",
                full_name="Sandeep Verma",
                department="Campus Guest",
                phone="+91-9900112207",
                email="sandeep.verma@example.com",
                date_of_birth=date(1990, 9, 12),
                gender="Male",
                blood_group="B-",
                address="Guest House Room 4",
                emergency_contact_name="Neha Verma",
                emergency_contact_phone="+91-9845111007",
                registered_by_id=recep.id if recep else None,
                registration_date=today,
            ),
        ]
        db.session.add_all(patients_data)
        db.session.commit()
    else:
        patients_data = Patient.query.order_by(Patient.id.asc()).all()

    if Medicine.query.count() == 0:
        meds_spec = [
            ("MED-001", "Paracetamol 500mg", "Acetaminophen", "Analgesic & Antipyretic", "Micro Labs", "Tablets", 50, "B-PCM-26A", 300, 260, 320),
            ("MED-002", "Azithromycin 500mg", "Azithromycin", "Antibiotic", "Cipla", "Tablets", 30, "B-AZM-26B", 120, 85, 240),
            ("MED-003", "Cetirizine 10mg", "Cetirizine Hydrochloride", "Antihistamine", "Dr. Reddy's", "Tablets", 40, "B-CTZ-26C", 180, 35, 190),
            ("MED-004", "Pantoprazole 40mg", "Pantoprazole Sodium", "Gastrointestinal", "Sun Pharma", "Tablets", 40, "B-PNT-26D", 150, 110, 210),
            ("MED-005", "ORS Electral Sachet", "Oral Rehydration Salts", "Gastrointestinal", "FDC Ltd", "Sachets", 30, "B-ORS-26E", 200, 18, 150),
            ("MED-006", "Povidone-Iodine Solution", "Povidone Iodine 5%", "First Aid & Antiseptic", "Win-Medicare", "Bottles", 10, "B-PVI-25Z", 24, 14, 90),
            ("MED-007", "Amoxicillin 250mg (Expired Batch)", "Amoxicillin Trihydrate", "Antibiotic", "Alkem", "Capsules", 25, "B-AMX-24X", 50, 22, -15),
        ]
        created_meds = []
        for code, name, gen, cat, mfg, unit, min_lvl, batch_no, recv, avail, exp_days in meds_spec:
            med = Medicine(
                medicine_code=code,
                name=name,
                generic_name=gen,
                category=cat,
                manufacturer=mfg,
                unit=unit,
                minimum_stock_level=min_lvl,
            )
            db.session.add(med)
            db.session.flush()
            batch = MedicineBatch(
                medicine_id=med.id,
                batch_number=batch_no,
                manufacturer=mfg,
                purchase_date=today - timedelta(days=90),
                expiry_date=today + timedelta(days=exp_days),
                quantity_received=recv,
                quantity_available=avail,
                unit_cost=4.5,
            )
            db.session.add(batch)
            db.session.flush()
            db.session.add(
                StockMovement(
                    medicine_id=med.id,
                    batch_id=batch.id,
                    movement_type="IN",
                    quantity=recv,
                    balance_after=recv,
                    reference_type="Purchase",
                    remarks="Initial campus pharmacy stock",
                    performed_by_id=admin.id if admin else None,
                )
            )
            created_meds.append((med, batch))
        db.session.commit()
    else:
        created_meds = [(m, m.batches[0]) for m in Medicine.query.all() if m.batches]

    if Appointment.query.count() == 0 and len(patients_data) >= 5:
        apts = [
            Appointment(
                appointment_code=f"APT-{today.strftime('%Y%m%d')}-0001",
                patient_id=patients_data[0].id,
                doctor_id=d1.id,
                appointment_date=today,
                time_slot="09:30",
                visit_type="Scheduled",
                reason="Mild fever and sore throat since yesterday",
                status="Completed",
                created_by_id=recep.id if recep else None,
            ),
            Appointment(
                appointment_code=f"APT-{today.strftime('%Y%m%d')}-0002",
                patient_id=patients_data[2].id,
                doctor_id=d2.id,
                appointment_date=today,
                time_slot="10:30",
                visit_type="Scheduled",
                reason="Ankle sprain during basketball practice",
                status="Completed",
                created_by_id=recep.id if recep else None,
            ),
            Appointment(
                appointment_code=f"APT-{today.strftime('%Y%m%d')}-0003",
                patient_id=patients_data[3].id,
                doctor_id=d1.id,
                appointment_date=today,
                time_slot="15:00",
                visit_type="Scheduled",
                reason="Follow-up migraine evaluation",
                status="Confirmed",
                created_by_id=recep.id if recep else None,
            ),
            Appointment(
                appointment_code=f"APT-{(today + timedelta(days=1)).strftime('%Y%m%d')}-0004",
                patient_id=patients_data[4].id,
                doctor_id=d1.id,
                appointment_date=today + timedelta(days=1),
                time_slot="11:00",
                visit_type="Scheduled",
                reason="Annual blood pressure checkup",
                status="Scheduled",
                created_by_id=recep.id if recep else None,
            ),
        ]
        db.session.add_all(apts)
        db.session.commit()

    if Visit.query.count() == 0 and len(patients_data) >= 6:
        now = datetime.now()
        v1 = Visit(
            visit_code=f"VIS-{today.strftime('%Y%m%d')}-0001",
            patient_id=patients_data[0].id,
            doctor_id=d1.id,
            visit_datetime=now - timedelta(hours=3),
            visit_mode="Scheduled",
            chief_complaint="Fever and throat irritation",
            symptoms="Low-grade fever (100.4 F), dry cough, fatigue",
            bp="118/78 mmHg",
            temperature="100.4 F",
            pulse_rate=88,
            weight=64.5,
            height=172.0,
            diagnosis="Acute Viral Pharyngitis",
            diagnosis_category="Fever / Viral Infection",
            treatment_notes="Rest, warm saline gargle, hydration, antipyretic as prescribed.",
            follow_up_date=today + timedelta(days=3),
            consultation_status="Completed",
            recorded_by_id=doc_user_1.id if doc_user_1 else None,
        )
        v2 = Visit(
            visit_code=f"VIS-{today.strftime('%Y%m%d')}-0002",
            patient_id=patients_data[2].id,
            doctor_id=d2.id,
            visit_datetime=now - timedelta(hours=2),
            visit_mode="Scheduled",
            chief_complaint="Right ankle pain and mild swelling",
            symptoms="Pain on weight bearing after sports activity",
            bp="122/80 mmHg",
            temperature="98.4 F",
            pulse_rate=76,
            weight=70.0,
            height=175.0,
            diagnosis="Grade I Right Ankle Sprain",
            diagnosis_category="Injury / First Aid",
            treatment_notes="RICE protocol, crepe bandage compression, analgesic for 3 days.",
            follow_up_date=today + timedelta(days=5),
            consultation_status="Completed",
            recorded_by_id=doc_user_2.id if doc_user_2 else None,
        )
        v3 = Visit(
            visit_code=f"VIS-{(today - timedelta(days=2)).strftime('%Y%m%d')}-0003",
            patient_id=patients_data[1].id,
            doctor_id=d1.id,
            visit_datetime=now - timedelta(days=2),
            visit_mode="Walk-in",
            chief_complaint="Acidity and mild abdominal discomfort",
            symptoms="Epigastric burning after irregular meals",
            bp="110/72 mmHg",
            temperature="98.6 F",
            pulse_rate=74,
            weight=54.0,
            height=162.0,
            diagnosis="Acute Gastritis",
            diagnosis_category="Gastrointestinal",
            treatment_notes="Avoid spicy food, take Pantoprazole before breakfast.",
            consultation_status="Completed",
            recorded_by_id=doc_user_1.id if doc_user_1 else None,
        )
        v4 = Visit(
            visit_code=f"VIS-{(today - timedelta(days=4)).strftime('%Y%m%d')}-0004",
            patient_id=patients_data[5].id,
            doctor_id=d2.id,
            visit_datetime=now - timedelta(days=4),
            visit_mode="Walk-in",
            chief_complaint="Minor abrasion on left forearm",
            symptoms="Superficial cut in workshop, cleaned immediately",
            bp="126/82 mmHg",
            temperature="98.5 F",
            pulse_rate=78,
            diagnosis="Superficial Forearm Abrasion",
            diagnosis_category="Injury / First Aid",
            treatment_notes="Antiseptic dressing applied; keep dry for 48 hours.",
            consultation_status="Completed",
            recorded_by_id=doc_user_2.id if doc_user_2 else None,
        )
        v5 = Visit(
            visit_code=f"VIS-{today.strftime('%Y%m%d')}-0005",
            patient_id=patients_data[3].id,
            doctor_id=d1.id,
            visit_datetime=now - timedelta(minutes=25),
            visit_mode="Walk-in",
            chief_complaint="Sneezing and nasal congestion",
            symptoms="Allergic rhinitis symptoms since morning",
            bp="114/74 mmHg",
            temperature="98.6 F",
            pulse_rate=80,
            consultation_status="Waiting",
            recorded_by_id=recep.id if recep else None,
        )
        db.session.add_all([v1, v2, v3, v4, v5])
        db.session.commit()

        # Sample finalized prescription & distribution for v1
        med_pcm = Medicine.query.filter_by(medicine_code="MED-001").first()
        med_ors = Medicine.query.filter_by(medicine_code="MED-005").first()
        rx1 = Prescription(
            prescription_code=f"RX-{today.strftime('%Y%m%d')}-0001",
            visit_id=v1.id,
            patient_id=patients_data[0].id,
            doctor_id=d1.id,
            prescription_date=v1.visit_datetime,
            diagnosis=v1.diagnosis,
            general_instructions="Drink warm fluids and take adequate rest for 2 days.",
            status="Finalized",
            finalized_at=v1.visit_datetime,
            finalized_by_id=doc_user_1.id if doc_user_1 else None,
            version=1,
        )
        db.session.add(rx1)
        db.session.flush()
        db.session.add(
            PrescriptionItem(
                prescription_id=rx1.id,
                medicine_id=med_pcm.id if med_pcm else None,
                medicine_name="Paracetamol 500mg",
                dosage="500 mg",
                frequency="1-0-1 (After food)",
                duration="3 days",
                quantity=6,
                instructions="Take only if fever exceeds 99.5 F",
            )
        )
        if med_ors:
            db.session.add(
                PrescriptionItem(
                    prescription_id=rx1.id,
                    medicine_id=med_ors.id,
                    medicine_name="ORS Electral Sachet",
                    dosage="1 sachet in 1L water",
                    frequency="Sip throughout day",
                    duration="2 days",
                    quantity=2,
                    instructions="Finish within 24 hours of mixing",
                )
            )
        if med_pcm and med_pcm.batches:
            pcm_batch = med_pcm.batches[0]
            pcm_batch.quantity_available -= 6
            db.session.add(
                MedicineDistribution(
                    distribution_code=f"DST-{today.strftime('%Y%m%d')}-0001",
                    patient_id=patients_data[0].id,
                    visit_id=v1.id,
                    prescription_id=rx1.id,
                    medicine_id=med_pcm.id,
                    batch_id=pcm_batch.id,
                    quantity=6,
                    distribution_date=v1.visit_datetime,
                    distributed_by_id=admin.id if admin else doc_user_1.id,
                    notes="Dispensed per finalized prescription",
                )
            )
            db.session.add(
                StockMovement(
                    medicine_id=med_pcm.id,
                    batch_id=pcm_batch.id,
                    movement_type="OUT",
                    quantity=6,
                    balance_after=pcm_batch.quantity_available,
                    reference_type="Distribution",
                    remarks=f"Dispensed to {patients_data[0].patient_code}",
                    performed_by_id=admin.id if admin else None,
                )
            )
        db.session.commit()

    log_audit(
        action="SEED_DEMO_DATA",
        entity_type="System",
        details="Initialized synthetic campus demonstration dataset",
        user=admin,
    )
    return created_accounts
