# Use-Case Diagram — CHMS

```mermaid
flowchart LR
    Admin["Administrator"]
    Doctor["Doctor"]
    Reception["Receptionist / Staff"]

    UC1(["Manage Users & Settings"])
    UC2(["Manage Doctors & Schedules"])
    UC3(["Register & Search Patients"])
    UC4(["Scan Patient QR Code"])
    UC5(["Book & Check-In Appointments"])
    UC6(["Record Vitals & Walk-in Visits"])
    UC7(["Record Diagnosis & Consultations"])
    UC8(["Create, Finalize & Amend Prescriptions"])
    UC9(["Manage Medicine Stock & Batches"])
    UC10(["Distribute Medicines to Patients"])
    UC11(["View Analytics & Export Reports"])

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11

    Doctor --> UC4
    Doctor --> UC5
    Doctor --> UC6
    Doctor --> UC7
    Doctor --> UC8
    Doctor --> UC10
    Doctor --> UC11

    Reception --> UC3
    Reception --> UC4
    Reception --> UC5
    Reception --> UC6
    Reception --> UC10
```
