# Software Requirements Specification (SRS) — CHMS

## 1. Purpose
This Software Requirements Specification defines the functional, non-functional, security, and data requirements for the **College Hospital Management System (CHMS)** designed for an engineering college health centre under VTU, Karnataka.

## 2. Scope
CHMS replaces manual paper workflows with a web-based full-stack application supporting:
- Role-based authentication and authorization (`admin`, `doctor`, `receptionist`)
- Campus patient registration (Students, Teaching Staff, Non-Teaching Staff, Visitors)
- Opaque-token QR patient identification
- Doctor schedule and appointment conflict management
- Clinical visit intake, vitals, and doctor-authored diagnoses
- Multi-medicine digital prescriptions with finalization lock, amendment audit trail, and A4 PDF export
- Batch-wise medicine inventory, expiry blocking, and atomic patient medicine distribution
- Analytics dashboard and PDF/CSV hospital reports

## 3. Functional Requirements
- **FR-1 Authentication & RBAC:** Users must authenticate via hashed credentials (`Werkzeug`). First-run setup creates an initial admin when zero users exist. Server decorators enforce role permissions on every restricted route.
- **FR-2 Patient Management:** Unique Patient IDs (`CHMS-P-XXXX`), unique USN for students, unique Employee ID for staff, search, category/department filtering, and opaque QR tokens.
- **FR-3 Doctor & Appointment Management:** Manage doctor profiles, schedules, availability toggles, and prevent overlapping active appointments for the same doctor, date, and time slot.
- **FR-4 Consultations:** Support scheduled check-ins and walk-in visits, vitals capture, manual doctor entry of diagnosis and treatment notes (no automated medical diagnosis generation), and viewing prior history by clinical staff.
- **FR-5 Digital Prescriptions:** Multi-medicine Rx builder, Draft/Finalized lifecycle, immutable amendment history (`prescription_amendments`), and A4 ReportLab PDF export.
- **FR-6 Pharmacy & Distribution:** Batch-level stock tracking, low-stock and expiry alerts, prevention of negative stock, blocking distribution of expired batches, and transactional ledger entries (`stock_movements`).
- **FR-7 Reports:** Date-filtered clinical and pharmacy reports with Chart.js visualizations, CSV export, and PDF export.

## 4. Non-Functional Requirements
- **Security:** CSRF protection on all state-changing forms, ORM parameterized queries, HTTPOnly/SameSite session cookies, audit logging, and privacy-scoped views (receptionists cannot view clinical diagnoses).
- **Portability:** SQLite for local development with explicit string lengths and standard SQL constraints compatible with MySQL migration.
- **Usability:** Responsive Bootstrap 5 SaaS interface across desktop, tablet, and mobile viewports.
