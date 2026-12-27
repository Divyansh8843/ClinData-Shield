# Privacy Design

## Principles

- Synthetic hackathon / coherent demo data only for demonstrations.
- Secrets stay in environment variables.
- Raw datasets are excluded from version control.
- Audit logs never store raw patient identifiers.
- Reports expose aggregates only.
- External LLM calls receive approved schema text and aggregate findings only — never raw rows, DOB, or direct identifiers.

## Pseudonymization

During processing, patient identifiers are replaced with consistent HMAC-SHA256 derived tokens:

```
PSEUDO_<first 16 hex chars of HMAC(key, original_id)>
```

Direct identifier columns (`SSN`, `DRIVERS`, `PASSPORT`, `FIRST`, `LAST`, `MAIDEN`, `ADDRESS`) are dropped from processed exports.

## Important limitation

**Pseudonymization is not anonymization.**

If the secret key or linkage materials are compromised, re-identification may be possible. ClinData Shield is a hackathon research prototype and is **not certified** for real clinical deployment or PHI handling.

## Demo labeling

Synthetic sample fixtures and any results derived from them are clearly labeled `is_demo_data` / “SYNTHETIC DEMO DATA” so they are never presented as official dataset results.
