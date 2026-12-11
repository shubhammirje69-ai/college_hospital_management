# Data Flow Diagram (DFD) — CHMS

## Level 0 (Context Diagram)

```mermaid
flowchart LR
    P["Campus Patient / Student / Staff"] -->|"Registration Details / Symptoms"| CHMS["CHMS Core Web Application"]
    CHMS -->|"QR Health ID / Digital Rx PDF"| P
    R["Receptionist"] -->|"Registration, Appointments, Dispensing"| CHMS
    D["Doctor"] -->|"Diagnosis, Treatment, Prescription"| CHMS
    A["Administrator"] -->|"User, Doctor, Inventory & Config Data"| CHMS
    CHMS -->|"Analytics, Reports & Audit Logs"| A
```

## Level 1 (Core Operational Data Flows)

```mermaid
flowchart TD
    Auth["1.0 Authentication & RBAC"] -->|"Verified Session"| Pat["2.0 Patient & QR Module"]
    Auth -->|"Verified Session"| Appt["3.0 Appointment & Visit Intake"]
    Pat -->|"Patient ID"| Appt
    Appt -->|"Visit Record"| Cons["4.0 Clinical Consultation"]
    Cons -->|"Visit & Diagnosis"| Rx["5.0 Digital Prescription"]
    Rx -->|"Finalized Rx"| Disp["6.0 Pharmacy Stock & Distribution"]
    Inv["7.0 Batch Inventory"] -->|"Non-Expired Batches"| Disp
    Pat & Appt & Cons & Inv & Disp -->|"Aggregated DB Queries"| Rep["8.0 Reports & Analytics"]
```
