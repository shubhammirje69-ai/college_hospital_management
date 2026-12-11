# Entity-Relationship (ER) Diagram — CHMS

```mermaid
erDiagram
    USERS ||--o| DOCTORS : "links account"
    USERS ||--o{ PATIENTS : "registers"
    USERS ||--o{ AUDIT_LOGS : "generates"
    USERS ||--o{ MEDICINE_DISTRIBUTIONS : "dispenses"

    PATIENTS ||--o{ APPOINTMENTS : "books"
    DOCTORS ||--o{ APPOINTMENTS : "assigned"

    PATIENTS ||--o{ VISITS : "attends"
    DOCTORS ||--o{ VISITS : "consults"
    APPOINTMENTS ||--o| VISITS : "checks in"

    VISITS ||--o{ PRESCRIPTIONS : "produces"
    PATIENTS ||--o{ PRESCRIPTIONS : "receives"
    DOCTORS ||--o{ PRESCRIPTIONS : "signs"

    PRESCRIPTIONS ||--|{ PRESCRIPTION_ITEMS : "contains"
    PRESCRIPTIONS ||--o{ PRESCRIPTION_AMENDMENTS : "tracks versions"
    MEDICINES ||--o{ PRESCRIPTION_ITEMS : "referenced by"

    MEDICINES ||--o{ MEDICINE_BATCHES : "stocked in"
    MEDICINE_BATCHES ||--o{ STOCK_MOVEMENTS : "logs"
    MEDICINE_BATCHES ||--o{ MEDICINE_DISTRIBUTIONS : "dispensed from"
    PATIENTS ||--o{ MEDICINE_DISTRIBUTIONS : "receives"
    PRESCRIPTIONS ||--o{ MEDICINE_DISTRIBUTIONS : "fulfills"
```
