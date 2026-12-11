# Database Schema & MySQL Migration Guide

## 1. Tables Overview

1. `users` — Authenticated accounts (`id`, `username` UNIQUE, `email` UNIQUE, `full_name`, `password_hash`, `role`, `is_active`, `last_login_at`, timestamps).
2. `doctors` — Doctor profiles (`id`, `doctor_code` UNIQUE, `user_id` FK -> `users.id`, `name`, `qualification`, `specialization`, `phone`, `email` UNIQUE, availability fields, `account_status`, timestamps).
3. `patients` — Campus patients (`id`, `patient_code` UNIQUE, `qr_token` UNIQUE, `category`, `full_name`, `usn` UNIQUE, `employee_id` UNIQUE, `department`, `semester`, `phone`, `email`, `date_of_birth`, `gender`, `blood_group`, `allergies`, `address`, emergency contact, `registered_by_id` FK, `registration_date`, timestamps).
4. `appointments` — Scheduled & walk-in bookings (`id`, `appointment_code` UNIQUE, `patient_id` FK, `doctor_id` FK, `appointment_date`, `time_slot`, `visit_type`, `reason`, `status`, `notes`, `created_by_id` FK, timestamps). Indexed on `(doctor_id, appointment_date, time_slot)`.
5. `visits` — Patient visits & clinical consultations (`id`, `visit_code` UNIQUE, `patient_id` FK, `doctor_id` FK, `appointment_id` FK UNIQUE, `visit_datetime`, `visit_mode`, `chief_complaint`, `symptoms`, `bp`, `temperature`, `pulse_rate`, `weight`, `height`, `diagnosis`, `diagnosis_category`, `treatment_notes`, `follow_up_date`, `consultation_status`, `recorded_by_id` FK, timestamps).
6. `prescriptions` — Digital Rx headers (`id`, `prescription_code` UNIQUE, `visit_id` FK, `patient_id` FK, `doctor_id` FK, `prescription_date`, `diagnosis`, `general_instructions`, `status`, `finalized_at`, `finalized_by_id` FK, `version`, timestamps).
7. `prescription_items` — Line items (`id`, `prescription_id` FK, `medicine_id` FK, `medicine_name`, `dosage`, `frequency`, `duration`, `quantity > 0`, `instructions`, timestamps).
8. `prescription_amendments` — Immutable amendment history (`id`, `prescription_id` FK, `version_number`, `amended_by_id` FK, `reason`, `previous_snapshot`, `new_snapshot`, `created_at`).
9. `medicines` — Pharmacy master catalog (`id`, `medicine_code` UNIQUE, `name`, `generic_name`, `category`, `manufacturer`, `unit`, `minimum_stock_level`, `description`, `is_active`, timestamps).
10. `medicine_batches` — Batch stock (`id`, `medicine_id` FK, `batch_number`, `purchase_date`, `expiry_date`, `quantity_received >= 0`, `quantity_available >= 0`, `unit_cost`, timestamps). Unique constraint on `(medicine_id, batch_number)`.
11. `stock_movements` — Inventory ledger (`id`, `medicine_id` FK, `batch_id` FK, `movement_type`, `quantity`, `balance_after`, `reference_type`, `reference_id`, `remarks`, `performed_by_id` FK, timestamps).
12. `medicine_distributions` — Dispensed records (`id`, `distribution_code` UNIQUE, `patient_id` FK, `visit_id` FK, `prescription_id` FK, `medicine_id` FK, `batch_id` FK, `quantity > 0`, `distribution_date`, `distributed_by_id` FK, `notes`, timestamps).
13. `audit_logs` — Security & action trail (`id`, `user_id` FK, `username`, `action`, `entity_type`, `entity_id`, `details`, `ip_address`, `created_at`).
14. `system_settings` — Configurable health centre branding (`id`, `key` UNIQUE, `value`, `description`, `updated_at`).

## 2. Migrating from SQLite to MySQL

All SQLAlchemy string columns include explicit lengths (`String(32)`, `String(120)`, etc.) for full MySQL 8+ compatibility:
1. Install driver: `pip install pymysql cryptography`
2. Create MySQL database: `CREATE DATABASE chms_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;`
3. Set `DATABASE_URL=mysql+pymysql://chms_user:password@localhost:3306/chms_db` in `.env`.
4. Run `flask init-db` (or `flask db upgrade` after initializing Flask-Migrate).
