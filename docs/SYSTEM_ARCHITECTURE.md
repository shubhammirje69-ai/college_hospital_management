# System Architecture, Security & Backup Guide

## 1. Modular Blueprint Architecture
CHMS uses the Flask Application Factory pattern (`app/__init__.py`) with nine isolated Blueprints:
- `auth` — First-run setup, login, logout, password management
- `admin` — Dashboard metrics, user administration, system settings, audit logs
- `patients` — Registration, search, profile, opaque QR identification, clinical summary PDF
- `doctors` — Doctor profiles, duty schedules, availability toggles
- `appointments` — Slot availability API, conflict prevention, check-in
- `consultations` — Walk-in intake, vitals, clinical consultations, prior history
- `prescriptions` — Multi-medicine Rx builder, finalization, amendment versioning, A4 PDF
- `inventory` — Medicine catalog, batch stock-in, expiry write-off, atomic dispensing
- `reports` — Date-ranged analytics, Chart.js datasets, PDF & CSV exports

## 2. Deployment Security Checklist
- Set a strong random `SECRET_KEY` environment variable in production (never rely on fallback keys).
- Set `FLASK_ENV=production` and `SESSION_COOKIE_SECURE=true` behind HTTPS/TLS reverse proxy (Nginx/Caddy).
- Do not run `--seed` with default demo passwords in production; use `/auth/setup` or custom strong passwords.
- Restrict `instance/` directory file permissions so only the application service account can read/write `chms.db`.
- Periodically review `AuditLog` entries for `LOGIN_FAILED` and `UNAUTHORIZED_ACCESS`.
- Keep patient QR codes limited strictly to opaque `qr_token` URLs requiring staff authentication.

## 3. Database Backup Guidance
- **SQLite:** Use SQLite's online backup API or copy `instance/chms.db` during a maintenance window:
  ```powershell
  python -c "import sqlite3; src=sqlite3.connect('instance/chms.db'); dst=sqlite3.connect('instance/chms_backup.db'); src.backup(dst); dst.close(); src.close()"
  ```
- **MySQL:** Schedule automated `mysqldump --single-transaction chms_db > chms_backup.sql` daily to encrypted off-host storage.
