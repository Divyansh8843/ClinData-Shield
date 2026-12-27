# Clinical Calculation Methodology

## Research question

> How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

## Query version

`metformin_hba1c_v1`

## Exact rules

1. Type 2 diabetes diagnosis must match SNOMED `44054006` (any diagnosis date).
2. Metformin medication records are identified by description containing `metformin` (case-insensitive) or approved RxNorm codes.
3. Earliest valid metformin `START` date is used per patient.
4. Age at that date accounts for whether the birthday has occurred.
5. Require age `>= 18`.
6. HbA1c observations use LOINC `4548-4`.
7. Units: `%` / `percent` / `pct` used as-is; `mmol/mol` converted with NGSP% = `(0.09148 * IFCC) + 2.152`.
8. Unknown/incompatible units are excluded and reported — never silently compared.
9. Require normalized HbA1c `> 5.7` (exact `5.7` excluded).
10. Observation calendar date must be strictly later than first metformin date (same-day excluded).
11. Count each qualifying patient once.
12. Missing/invalid data is excluded and reported.

## Boundary cases

| Case | Outcome |
|------|---------|
| HbA1c exactly 5.7 | Exclude |
| Same calendar day observation | Exclude |
| Turns 18 after first metformin | Exclude |
| Multiple qualifying observations | Count patient once |
| Multiple metformin starts | Use earliest valid start |
| Missing birth date | Exclude + flag |
| Missing T2D diagnosis | Exclude |
| Invalid patient references | Report |
| Unknown units | Do not compare |

## Result payload

- Cohort count
- Total patients evaluated
- Sequential funnel counts
- Exclusion counts/reasons
- Data-quality warnings
- Query version, run ID, fingerprints, duration

## Implementation

Runtime SQL is executed by `backend/app/clinical/engine.py`. The reviewed outline lives in `sql/metformin_hba1c_v1.sql`.
