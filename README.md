# College Hospital Management System (CHMS)

**Tagline:** *Smart Healthcare. Digital Records. Better Campus Care.*

A complete, modular, role-based full-stack **College Hospital Management System (CHMS)** built for an engineering college health centre as a 5th-semester **Computer Science and Business Systems (CSBS)** mini-project under **Visvesvaraya Technological University (VTU), Karnataka, India**.

---

## 1. Project Introduction

Campus health centres handle hundreds of students, teaching staff, non-teaching staff, and authorized campus visitors every month. Traditional paper registers make patient lookup slow, prescriptions hard to archive, and pharmacy stock tracking error-prone. **CHMS** digitizes the entire campus medical workflow — from patient registration and QR-based identification to appointment scheduling, clinical consultations, A4 digital prescriptions, batch-wise pharmacy inventory, and analytical reporting.

## 2. Problem Statement

Paper-based health centre records suffer from:
- Slow retrieval of prior medical history and allergy alerts during emergencies.
- Overlapping doctor appointments and manual queue confusion.
- Illegible handwritten prescriptions with no amendment tracking.
- Lack of batch-level expiry tracking and stockout/negative-stock controls in the campus pharmacy.
- Time-consuming manual compilation of monthly campus health statistics.

## 3. Objectives

- Digitize campus patient records (Students with USN, Staff with Employee ID, and Visitors) with duplicate prevention.
- Enforce strict role-based access control (Administrator, Doctor, Receptionist / Hospital Staff).
- Prevent doctor appointment slot overlaps and support both scheduled and walk-in consultations.
- Enable doctors to record vitals, clinical diagnoses, and A4 PDF digital prescriptions with immutable amendment history.
- Track pharmacy inventory batch-by-batch, block expired medicine distribution, and prevent negative stock via atomic transactions.
- Generate opaque-token QR codes for fast, privacy-preserving patient lookup.
- Provide database-driven analytics and PDF/CSV reporting.

## 4. Existing System vs. Proposed System

| Aspect | Existing Manual System | Proposed CHMS Application |
|---|---|---|
| Patient Records | Paper registers & physical files | Indexed relational database with instant USN/ID/QR search |
| Access Control | Physical lock & key | Server-side RBAC, Werkzeug password hashing, CSRF protection, Audit Logs |
| Appointments | Manual notebook / verbal queue | Conflict-checked slot picker + Walk-in check-in |
| Prescriptions | Handwritten slips | Digital multi-medicine Rx, Draft/Finalized lock, versioned amendments, A4 ReportLab PDF |
| Pharmacy Stock | Periodic manual stock count | Real-time batch stock, expiry block, low-stock alerts, transactional dispensing |
| Reporting | Manual tallying at month-end | Live Chart.js dashboard & instant PDF/CSV exports |

## 5. Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6), Bootstrap 5.3, Bootstrap Icons, Chart.js 4
- **Backend:** Python 3, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF (CSRF), Flask-Migrate, Werkzeug
- **Database:** SQLite (development) with MySQL-compatible SQLAlchemy schema (`DATABASE_URL`)
- **PDF & QR Generation:** ReportLab, `qrcode`, Pillow
- **Testing:** Pytest

## 6. Installation & Execution (Windows / VS Code)

Open PowerShell inside the project root (`college_hospital_management`) and run:

```powershell
# 1. Create and activate Python virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment (optional for development)
Copy-Item .env.example .env

# 4. Initialize database & seed synthetic VTU campus demo data
python run.py --seed

# 5. Start the Flask development server
python run.py
```

Open your browser to `http://127.0.0.1:5000`.

### First-Run Setup vs. Demo Seed Accounts
- If you run `python run.py` **without** `--seed` on an empty database, CHMS automatically redirects you to `/auth/setup` to create your initial Administrator account securely.
- If you run `python run.py --seed` (or `flask seed-demo`), synthetic demonstration data and evaluation accounts are created using `CHMS_DEMO_PASSWORD` (default dev seed password `ChmsDemo@2026`, printed in terminal upon seeding):
  - **Admin:** `admin`
  - **Doctors:** `dr.ananya`, `dr.karthik`
  - **Receptionist:** `reception`
  *(Change or delete demo accounts before any production deployment.)*

## 7. Database Explanation

CHMS defines 13 normalized relational tables in `app/models.py` with foreign keys, unique constraints, non-negative check constraints, and timestamps:
`users`, `doctors`, `patients`, `appointments`, `visits`, `prescriptions`, `prescription_items`, `prescription_amendments`, `medicines`, `medicine_batches`, `stock_movements`, `medicine_distributions`, `audit_logs`, and `system_settings`.

See [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) and [docs/ER_DIAGRAM.md](docs/ER_DIAGRAM.md).

## 8. Application Features & User Roles

| Role | Permitted Capabilities |
|---|---|
| **Administrator** | Full dashboard, user account management, doctor management, patient records, pharmacy catalog & batch stock-in, reports, audit logs, system settings |
| **Doctor** | Assigned & authorized patient medical history, consultation diagnoses & vitals, digital prescriptions (create, finalize, amend, PDF), reports |
| **Receptionist / Staff** | Patient registration & search, QR lookup (basic details only), appointment booking & check-in, walk-in visit intake, medicine distribution |

## 9. Screenshots Section

> *Add screenshots captured from your local demonstration run here (e.g., `docs/screenshots/login.png`, `dashboard.png`, `prescription_pdf.png`, `qr_profile.png`) for your VTU mini-project report.*

## 10. Testing Instructions

Run the automated Pytest suite covering authentication, RBAC, duplicate prevention, appointment conflicts, prescription finalization/amendment/PDF, inventory expiry & negative stock checks, and report exports:

```powershell
.\venv\Scripts\python.exe -m pytest -v
```

## 11. Future Enhancements

- SMS / Email appointment reminders and follow-up alerts.
- Integration with college ERP / VTU student portal SSO.
- Automated barcode/webcam QR scanning via WebRTC `getUserMedia`.
- Laboratory test order and diagnostic report attachment module.
- Multi-campus branch support and MySQL production deployment with Gunicorn/Waitress.
