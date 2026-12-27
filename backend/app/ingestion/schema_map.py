"""Schema mappings for supported clinical CSV datasets."""

from __future__ import annotations

from typing import Any

DATASET_SCHEMAS: dict[str, dict[str, Any]] = {
    "patients": {
        "required": ["Id", "BIRTHDATE"],
        "optional": [
            "DEATHDATE",
            "SSN",
            "FIRST",
            "LAST",
            "GENDER",
            "RACE",
            "ETHNICITY",
            "ADDRESS",
            "CITY",
            "STATE",
            "ZIP",
        ],
        "date_columns": ["BIRTHDATE", "DEATHDATE"],
        "id_column": "Id",
        "detect_columns": {"Id", "BIRTHDATE"},
    },
    "conditions": {
        "required": ["START", "PATIENT", "CODE", "DESCRIPTION"],
        "optional": ["STOP", "ENCOUNTER"],
        "date_columns": ["START", "STOP"],
        "id_column": "PATIENT",
        "detect_columns": {"PATIENT", "CODE", "DESCRIPTION", "START"},
    },
    "medications": {
        "required": ["START", "PATIENT", "CODE", "DESCRIPTION"],
        "optional": [
            "STOP",
            "PAYER",
            "ENCOUNTER",
            "BASE_COST",
            "PAYER_COVERAGE",
            "DISPENSES",
            "TOTALCOST",
            "REASONCODE",
            "REASONDESCRIPTION",
        ],
        "date_columns": ["START", "STOP"],
        "id_column": "PATIENT",
        "detect_columns": {"PATIENT", "CODE", "DESCRIPTION", "START", "DISPENSES"},
    },
    "observations": {
        "required": ["DATE", "PATIENT", "CODE", "DESCRIPTION", "VALUE", "UNITS"],
        "optional": ["ENCOUNTER", "TYPE"],
        "date_columns": ["DATE"],
        "id_column": "PATIENT",
        "detect_columns": {"DATE", "PATIENT", "CODE", "VALUE", "UNITS"},
    },
}


FILENAME_HINTS = {
    "patient": "patients",
    "patients": "patients",
    "condition": "conditions",
    "conditions": "conditions",
    "medication": "medications",
    "medications": "medications",
    "observation": "observations",
    "observations": "observations",
}


def detect_dataset_type(filename: str, columns: list[str]) -> str | None:
    stem = filename.lower().replace(".csv", "").replace(".parquet", "")
    for hint, dtype in FILENAME_HINTS.items():
        if hint in stem:
            return dtype

    colset = {c.lower() for c in columns}
    best_type = None
    best_score = 0
    for dtype, schema in DATASET_SCHEMAS.items():
        expected = {c.lower() for c in schema["detect_columns"]}
        score = len(expected & colset)
        if score > best_score:
            best_score = score
            best_type = dtype
    if best_score >= 3:
        return best_type
    return None


def validate_required_columns(dataset_type: str, columns: list[str]) -> list[str]:
    schema = DATASET_SCHEMAS.get(dataset_type)
    if not schema:
        return [f"Unknown dataset type: {dataset_type}"]
    colset = {c.lower() for c in columns}
    missing = [c for c in schema["required"] if c.lower() not in colset]
    return [f"Missing required column: {c}" for c in missing]
