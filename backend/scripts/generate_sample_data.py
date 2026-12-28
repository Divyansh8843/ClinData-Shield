"""Generate clearly labeled SYNTHETIC demo CSVs with known expected cohort count = 3.

These are NOT official hackathon datasets. Demo results must be labeled as synthetic.
"""

from __future__ import annotations

import csv
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
OUT = ROOT / "data" / "sample"
BACKEND_OUT = BACKEND / "data" / "sample"
FIXTURE_OUT = BACKEND / "tests" / "fixtures"


def _patient(pid: str, birth: str, first: str = "Demo", last: str = "Patient") -> dict:
    return {
        "Id": pid,
        "BIRTHDATE": birth,
        "DEATHDATE": "",
        "SSN": "",
        "DRIVERS": "",
        "PASSPORT": "",
        "PREFIX": "",
        "FIRST": first,
        "LAST": last,
        "SUFFIX": "",
        "MAIDEN": "",
        "MARITAL": "M",
        "RACE": "white",
        "ETHNICITY": "nonhispanic",
        "GENDER": "M",
        "BIRTHPLACE": "Demo City",
        "ADDRESS": "1 Demo St",
        "CITY": "Demo",
        "STATE": "MA",
        "COUNTY": "Demo",
        "ZIP": "00000",
        "LAT": "0",
        "LON": "0",
        "HEALTHCARE_EXPENSES": "0",
        "HEALTHCARE_COVERAGE": "0",
    }


def _condition(pid: str, code: str, desc: str, start: str) -> dict:
    return {
        "START": start,
        "STOP": "",
        "PATIENT": pid,
        "ENCOUNTER": f"enc-{pid}",
        "CODE": code,
        "DESCRIPTION": desc,
    }


def _med(pid: str, start: str, code: str = "860975", desc: str = "Metformin hydrochloride 500 MG") -> dict:
    return {
        "START": start,
        "STOP": "",
        "PATIENT": pid,
        "PAYER": "payer-1",
        "ENCOUNTER": f"enc-{pid}",
        "CODE": code,
        "DESCRIPTION": desc,
        "BASE_COST": "10",
        "PAYER_COVERAGE": "8",
        "DISPENSES": "1",
        "TOTALCOST": "10",
        "REASONCODE": "44054006",
        "REASONDESCRIPTION": "Diabetes mellitus type 2",
    }


def _obs(pid: str, date: str, value: str, units: str = "%", code: str = "4548-4") -> dict:
    return {
        "DATE": date,
        "PATIENT": pid,
        "ENCOUNTER": f"enc-{pid}",
        "CODE": code,
        "DESCRIPTION": "Hemoglobin A1c/Hemoglobin.total in Blood",
        "VALUE": value,
        "UNITS": units,
        "TYPE": "numeric",
    }


def build_rows() -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    patients: list[dict] = []
    conditions: list[dict] = []
    medications: list[dict] = []
    observations: list[dict] = []

    # --- Qualifying patients (expected cohort members) ---
    # Q1: adult T2D, metformin 2018-01-15, HbA1c 6.2 on 2018-06-01
    patients.append(_patient("Q1", "1980-05-10", "Qual", "One"))
    conditions.append(_condition("Q1", "44054006", "Diabetes mellitus type 2", "2015-01-01"))
    medications.append(_med("Q1", "2018-01-15"))
    medications.append(_med("Q1", "2019-01-15"))  # later start ignored
    observations.append(_obs("Q1", "2018-06-01", "6.2"))
    observations.append(_obs("Q1", "2018-09-01", "7.1"))  # multiple obs, still count 1

    # Q2: qualifies via mmol/mol unit conversion (~7.5%)
    # IFCC 58 mmol/mol -> NGSP ≈ 7.46%
    patients.append(_patient("Q2", "1975-03-20", "Qual", "Two"))
    conditions.append(_condition("Q2", "44054006", "Diabetes mellitus type 2", "2010-06-01"))
    medications.append(_med("Q2", "2017-03-01"))
    observations.append(_obs("Q2", "2017-08-15", "58", "mmol/mol"))

    # Q3: adult who turned 18 before metformin start
    patients.append(_patient("Q3", "2000-01-01", "Qual", "Three"))
    conditions.append(_condition("Q3", "44054006", "Diabetes mellitus type 2", "2019-01-01"))
    medications.append(_med("Q3", "2019-02-01"))  # age 19
    observations.append(_obs("Q3", "2019-05-01", "5.8"))

    # --- Non-qualifying edge cases ---
    # U18: under 18 at first metformin
    patients.append(_patient("U18", "2010-06-01", "Under", "Eighteen"))
    conditions.append(_condition("U18", "44054006", "Diabetes mellitus type 2", "2020-01-01"))
    medications.append(_med("U18", "2020-06-01"))
    observations.append(_obs("U18", "2020-09-01", "8.0"))

    # LATE18: turns 18 AFTER first metformin
    # Birthday 2005-12-31, metformin 2023-06-01 -> age 17
    patients.append(_patient("LATE18", "2005-12-31", "Late", "Birthday"))
    conditions.append(_condition("LATE18", "44054006", "Diabetes mellitus type 2", "2022-01-01"))
    medications.append(_med("LATE18", "2023-06-01"))
    observations.append(_obs("LATE18", "2023-09-01", "8.0"))

    # EQ57: HbA1c exactly 5.7 excluded
    patients.append(_patient("EQ57", "1970-01-01", "Exact", "Threshold"))
    conditions.append(_condition("EQ57", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("EQ57", "2015-01-01"))
    observations.append(_obs("EQ57", "2016-01-01", "5.7"))

    # BEFORE: observation before metformin
    patients.append(_patient("BEFORE", "1965-01-01", "Before", "Obs"))
    conditions.append(_condition("BEFORE", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("BEFORE", "2018-06-01"))
    observations.append(_obs("BEFORE", "2018-01-01", "9.0"))

    # SAMEDAY: observation same calendar date as metformin
    patients.append(_patient("SAMEDAY", "1960-01-01", "Same", "Day"))
    conditions.append(_condition("SAMEDAY", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("SAMEDAY", "2018-06-15"))
    observations.append(_obs("SAMEDAY", "2018-06-15T23:59:59", "9.0"))

    # NOBIRTH: missing birth date
    patients.append(_patient("NOBIRTH", "", "No", "Birth"))
    conditions.append(_condition("NOBIRTH", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("NOBIRTH", "2018-01-01"))
    observations.append(_obs("NOBIRTH", "2019-01-01", "8.0"))

    # NODX: metformin + HbA1c but no T2D diagnosis
    patients.append(_patient("NODX", "1972-01-01", "No", "Diagnosis"))
    conditions.append(_condition("NODX", "38341003", "Hypertension", "2010-01-01"))
    medications.append(_med("NODX", "2018-01-01"))
    observations.append(_obs("NODX", "2019-01-01", "8.0"))

    # BADUNIT: incompatible unit
    patients.append(_patient("BADUNIT", "1971-01-01", "Bad", "Unit"))
    conditions.append(_condition("BADUNIT", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("BADUNIT", "2018-01-01"))
    observations.append(_obs("BADUNIT", "2019-01-01", "8.0", "mg/dL"))

    # Extra patient with no clinical events
    patients.append(_patient("EXTRA", "1990-01-01", "Extra", "Person"))

    # Invalid patient reference (broken FK)
    conditions.append(_condition("GHOST", "44054006", "Diabetes mellitus type 2", "2010-01-01"))
    medications.append(_med("GHOST", "2018-01-01"))
    observations.append(_obs("GHOST", "2019-01-01", "8.0"))

    # Duplicate medication row for Q1 (duplicate detection)
    medications.append(_med("Q1", "2018-01-15"))

    return patients, conditions, medications, observations


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    patients, conditions, medications, observations = build_rows()
    for base in (OUT, BACKEND_OUT, FIXTURE_OUT):
        write_csv(base / "patients.csv", patients)
        write_csv(base / "conditions.csv", conditions)
        write_csv(base / "medications.csv", medications)
        write_csv(base / "observations.csv", observations)
        readme = base / "README_SYNTHETIC_DEMO.txt"
        readme.write_text(
            "SYNTHETIC DEMO DATA — NOT OFFICIAL HACKATHON DATASETS\n"
            "Expected cohort count for metformin_hba1c_v1 = 3 (patients Q1, Q2, Q3).\n",
            encoding="utf-8",
        )
    print(f"Wrote synthetic demo CSVs to {OUT}, {BACKEND_OUT}, and {FIXTURE_OUT}")
    print("Expected cohort count: 3")


if __name__ == "__main__":
    main()
