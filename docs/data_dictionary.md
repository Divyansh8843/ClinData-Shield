# Data Dictionary

ClinData Shield expects Synthea-like clinical CSV schemas.

## patients.csv

| Column | Description |
|--------|-------------|
| Id | Patient identifier |
| BIRTHDATE | Date of birth |
| DEATHDATE | Date of death (optional) |
| FIRST / LAST | Names (dropped during pseudonymized processing) |
| GENDER, RACE, ETHNICITY | Demographics |
| ADDRESS, CITY, STATE, ZIP | Location (address dropped in processed export) |
| SSN, DRIVERS, PASSPORT | Direct identifiers (dropped in processed export) |

## conditions.csv

| Column | Description |
|--------|-------------|
| START / STOP | Condition interval |
| PATIENT | Patient Id reference |
| ENCOUNTER | Encounter reference |
| CODE | Condition code (SNOMED) |
| DESCRIPTION | Condition text |

Key code: Type 2 diabetes `44054006`.

## medications.csv

| Column | Description |
|--------|-------------|
| START / STOP | Medication interval |
| PATIENT | Patient Id reference |
| CODE | Medication code (RxNorm) |
| DESCRIPTION | Medication text (primary metformin detection) |
| REASONCODE / REASONDESCRIPTION | Optional indication |

Metformin detection: description contains `metformin`, or known RxNorm codes such as `860975`.

## observations.csv

| Column | Description |
|--------|-------------|
| DATE | Observation timestamp/date |
| PATIENT | Patient Id reference |
| CODE | Observation code (LOINC) |
| DESCRIPTION | Observation text |
| VALUE | Measured value |
| UNITS | Unit of measure |
| TYPE | Value type |

Key code: HbA1c LOINC `4548-4`.

## Relationships

```
patients.Id ← conditions.PATIENT
patients.Id ← medications.PATIENT
patients.Id ← observations.PATIENT
```

## Dataset scale (official coherent CSV set)

Approximate sizes observed locally:

- ~3,539 patients
- ~35k+ conditions
- ~370k+ medications
- ~1.4M+ observations

These are not hardcoded application metrics.
