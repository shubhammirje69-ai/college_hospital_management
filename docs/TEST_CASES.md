# Test Cases — CHMS

| Test ID | Module | Scenario | Expected Result | Automated Test |
|---|---|---|---|---|
| TC-01 | Authentication | Valid user login & POST logout | Session created, redirected to dashboard; cleared on logout | `test_login_logout_and_invalid_login` |
| TC-02 | Authentication | Invalid password login | HTTP 401, error toast, `LOGIN_FAILED` audit entry | `test_login_logout_and_invalid_login` |
| TC-03 | RBAC | Receptionist accesses `/admin/users`, `/reports/`, `/prescriptions/` | HTTP 403 Forbidden + `UNAUTHORIZED_ACCESS` logged | `test_role_based_access_and_unauthorized_prevention` |
| TC-04 | Patients | Register student with valid USN | Patient created with `CHMS-P-XXXX` and opaque QR token | `test_patient_registration_duplicate_prevention_and_search` |
| TC-05 | Patients | Register duplicate USN (case-insensitive) | HTTP 409 Conflict, duplicate blocked | `test_patient_registration_duplicate_prevention_and_search` |
| TC-06 | QR Security | Inspect `qr_token` & scan endpoint | QR contains no PII/medical data; login required to open | `test_patient_registration_duplicate_prevention_and_search` |
| TC-07 | Doctors | Admin creates new doctor profile | Doctor created with unique `DOC-XXX` code | `test_doctor_management` |
| TC-08 | Appointments | Book valid slot & attempt overlapping slot | First succeeds; second blocked with HTTP 409 | `test_appointment_booking_and_conflict_prevention` |
| TC-09 | Consultations | Create walk-in visit & record clinical diagnosis | Visit saved with vitals, diagnosis & status | `test_consultation_prescription_finalization_amendment_and_pdf` |
| TC-10 | Prescriptions | Finalize Rx, block silent edit, record amendment | Finalized Rx redirects edit to amend; version increments | `test_consultation_prescription_finalization_amendment_and_pdf` |
| TC-11 | Prescriptions | Download A4 Prescription PDF | Valid `%PDF` binary returned | `test_consultation_prescription_finalization_amendment_and_pdf` |
| TC-12 | Inventory | Attempt to distribute expired medicine batch | HTTP 400, blocked with expiry warning | `test_medicine_stock_expiry_and_negative_stock_validation` |
| TC-13 | Inventory | Attempt distribution exceeding batch stock | HTTP 400, negative stock prevented | `test_medicine_stock_expiry_and_negative_stock_validation` |
| TC-14 | Inventory | Valid distribution inside transaction | Batch balance deducted, distribution & movement logged | `test_medicine_stock_expiry_and_negative_stock_validation` |
| TC-15 | Reports | Generate HTML, CSV, and PDF reports | HTTP 200 for report types, valid CSV and `%PDF` outputs | `test_reports_html_csv_and_pdf_generation` |
