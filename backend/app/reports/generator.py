"""Structured clinical research report generation (CSV + PDF).

Reports contain aggregate verified metrics only — never patient-level identifiers.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Brand palette aligned with ClinData Shield UI
NAVY = colors.HexColor("#0B1F3A")
TEAL = colors.HexColor("#0D9488")
CYAN = colors.HexColor("#06B6D4")
SLATE = colors.HexColor("#64748B")
LIGHT = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#E2E8F0")
WARN_BG = colors.HexColor("#FEF3C7")
DEMO_BG = colors.HexColor("#FEE2E2")
WHITE = colors.white


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _pct(part: int | float | None, whole: int | float | None) -> str:
    if whole is None or part is None or float(whole) == 0:
        return "—"
    return f"{(float(part) / float(whole)) * 100:.1f}%"


def _safe(v: Any, default: str = "—") -> str:
    if v is None or v == "":
        return default
    return str(v)


def generate_clinical_report(
    result: dict[str, Any],
    output_dir: Path,
    *,
    is_demo_data: bool = False,
) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = _utc_now().strftime("%Y%m%d_%H%M%S")
    data_tag = "DEMO" if is_demo_data else "OFFICIAL"
    base = f"ClinDataShield_{data_tag}_{result.get('query_version', 'query')}_{stamp}"

    csv_path = output_dir / f"{base}.csv"
    pdf_path = output_dir / f"{base}.pdf"
    json_path = output_dir / f"{base}.json"

    _write_structured_csv(csv_path, result, is_demo_data=is_demo_data)
    _write_branded_pdf(pdf_path, result, is_demo_data=is_demo_data)

    envelope = {
        "report_meta": {
            "product": "ClinData Shield",
            "tagline": "Secure. Validate. Analyse. Trust.",
            "generated_at_utc": _utc_now().isoformat(),
            "is_demo_data": is_demo_data,
            "result_source": result.get("result_source", "clinical_engine"),
        },
        "verified_result": result,
    }
    json_path.write_text(json.dumps(envelope, indent=2, default=str), encoding="utf-8")

    return {"csv_path": str(csv_path), "pdf_path": str(pdf_path), "json_path": str(json_path)}


def _write_structured_csv(path: Path, result: dict[str, Any], *, is_demo_data: bool) -> None:
    """Multi-section CSV designed for Excel / Sheets readability."""
    funnel = result.get("funnel") or []
    exclusions = result.get("exclusions") or []
    warnings = result.get("data_quality_warnings") or result.get("warnings") or []
    rules = result.get("rules") or {}
    fingerprints = result.get("dataset_fingerprints") or {}
    total = result.get("total_patients_evaluated")

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)

        w.writerow(["CLINDATA SHIELD — CLINICAL RESEARCH REPORT"])
        w.writerow(["Secure. Validate. Analyse. Trust."])
        w.writerow([])

        w.writerow(["SECTION", "REPORT METADATA"])
        w.writerow(["Field", "Value"])
        w.writerow(["Product", "ClinData Shield"])
        w.writerow(["Generated At (UTC)", _utc_now().isoformat()])
        w.writerow(["Data Classification", "SYNTHETIC DEMO" if is_demo_data else "OFFICIAL COHERENT DATASET"])
        w.writerow(["Result Source", result.get("result_source", "clinical_engine")])
        w.writerow(["Query Version", result.get("query_version")])
        w.writerow(["Query Name", result.get("query_name")])
        w.writerow(["Run ID", result.get("run_id")])
        w.writerow(["Execution Duration (ms)", result.get("execution_duration_ms")])
        w.writerow([])

        w.writerow(["SECTION", "RESEARCH QUESTION"])
        w.writerow(["Question"])
        w.writerow([result.get("query_description") or result.get("query_name") or ""])
        w.writerow([])

        w.writerow(["SECTION", "VERIFIED COHORT SUMMARY"])
        w.writerow(["Metric", "Value", "Notes"])
        w.writerow(
            [
                "Distinct Qualifying Patients",
                result.get("cohort_count"),
                "Deterministic Clinical Data Engine — not LLM-generated",
            ]
        )
        w.writerow(["Total Patients Evaluated", total, ""])
        w.writerow(
            [
                "Cohort Rate",
                _pct(result.get("cohort_count"), total),
                "cohort / patients evaluated",
            ]
        )
        w.writerow([])

        w.writerow(["SECTION", "INCLUSION FUNNEL"])
        w.writerow(["Step Order", "Step ID", "Criterion", "Patient Count", "% of Total", "Drop from Prior"])
        prev = None
        for i, step in enumerate(funnel, start=1):
            count = step.get("count")
            drop = "" if prev is None or count is None else max(int(prev) - int(count), 0)
            w.writerow(
                [
                    i,
                    step.get("step"),
                    step.get("label"),
                    count,
                    _pct(count, total),
                    drop,
                ]
            )
            prev = count
        w.writerow([])

        w.writerow(["SECTION", "EXCLUSIONS AND DATA-QUALITY NOTES"])
        w.writerow(["Reason Code", "Description", "Count", "Interpretation"])
        for ex in exclusions:
            w.writerow(
                [
                    ex.get("reason"),
                    ex.get("label"),
                    ex.get("count"),
                    "Aggregate exclusion / quality signal (may overlap patients across reasons)",
                ]
            )
        if not exclusions:
            w.writerow(["—", "No exclusion rows recorded", 0, ""])
        w.writerow([])

        w.writerow(["SECTION", "APPLIED CLINICAL RULES"])
        w.writerow(["Rule", "Value"])
        for key, value in rules.items():
            w.writerow([key, value])
        if not rules:
            w.writerow(["diagnosis_code", "44054006"])
            w.writerow(["medication", "metformin"])
            w.writerow(["minimum_age", 18])
            w.writerow(["observation_code", "4548-4"])
            w.writerow(["threshold", 5.7])
            w.writerow(["comparison_operator", ">"])
            w.writerow(["date_rule", "strictly_later_calendar_date"])
            w.writerow(["counting_method", "distinct_patient"])
        w.writerow([])

        w.writerow(["SECTION", "DATASET FINGERPRINTS (REPRODUCIBILITY)"])
        w.writerow(["Dataset", "Fingerprint"])
        for name, fp in fingerprints.items():
            w.writerow([name, fp])
        if not fingerprints:
            w.writerow(["—", "Not available"])
        w.writerow([])

        w.writerow(["SECTION", "WARNINGS"])
        w.writerow(["Code", "Severity", "Message", "Count"])
        for warn in warnings:
            if isinstance(warn, dict):
                w.writerow(
                    [
                        warn.get("code"),
                        warn.get("severity"),
                        warn.get("message"),
                        warn.get("count"),
                    ]
                )
            else:
                w.writerow(["—", "info", str(warn), ""])
        if not warnings:
            w.writerow(["—", "info", "No engine warnings", 0])
        w.writerow([])

        w.writerow(["SECTION", "PRIVACY AND LIMITATIONS"])
        w.writerow(["Statement"])
        w.writerow(["This report contains aggregate metrics only. No patient-level identifiers are included."])
        w.writerow(["Pseudonymization is not anonymization. ClinData Shield is a hackathon research prototype."])
        w.writerow(["Not certified for real clinical deployment or PHI processing."])
        if is_demo_data:
            w.writerow(["SYNTHETIC DEMO DATA — do not present these counts as official dataset results."])


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "Brand",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=WHITE,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "tagline": ParagraphStyle(
            "Tagline",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#99F6E4"),
            alignment=TA_LEFT,
            spaceBefore=2,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=14,
            textColor=NAVY,
            spaceBefore=14,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            textColor=TEAL,
            spaceBefore=10,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            textColor=NAVY,
            leading=12,
            spaceAfter=4,
        ),
        "muted": ParagraphStyle(
            "Muted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            textColor=SLATE,
            leading=10,
        ),
        "center_big": ParagraphStyle(
            "CenterBig",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=26,
            textColor=TEAL,
            alignment=TA_CENTER,
            leading=30,
            spaceBefore=0,
            spaceAfter=0,
        ),
        "center_label": ParagraphStyle(
            "CenterLabel",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            textColor=SLATE,
            alignment=TA_CENTER,
            leading=11,
            spaceBefore=0,
            spaceAfter=0,
        ),
        "footer": ParagraphStyle(
            "Footer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7,
            textColor=SLATE,
            alignment=TA_CENTER,
        ),
        "alert": ParagraphStyle(
            "Alert",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=colors.HexColor("#991B1B"),
            alignment=TA_CENTER,
        ),
        "cell": ParagraphStyle(
            "Cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            textColor=NAVY,
            leading=10,
        ),
        "cell_header": ParagraphStyle(
            "CellHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            textColor=WHITE,
            leading=10,
        ),
    }


def _header_table(styles: dict[str, ParagraphStyle], is_demo_data: bool) -> Table:
    left_inner = Table(
        [
            [Paragraph("ClinData Shield", styles["brand"])],
            [Paragraph("Secure. Validate. Analyse. Trust.", styles["tagline"])],
        ],
        colWidths=[4.0 * inch],
    )
    left_inner.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, 0), 0),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 0),
            ]
        )
    )
    right = Paragraph(
        f"{'SYNTHETIC DEMO' if is_demo_data else 'OFFICIAL DATASET'}<br/>Clinical Research Report",
        ParagraphStyle(
            "HeaderRight",
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=WHITE,
            alignment=TA_RIGHT,
            leading=13,
        ),
    )
    table = Table([[left_inner, right]], colWidths=[4.2 * inch, 2.8 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (-1, -1), 16),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
            ]
        )
    )
    return table


def _kpi_cell(value: str, label: str, styles: dict[str, ParagraphStyle]) -> Table:
    """One KPI tile: large value above label (no overlap)."""
    inner = Table(
        [
            [Paragraph(value, styles["center_big"])],
            [Paragraph(label, styles["center_label"])],
        ],
        colWidths=[1.65 * inch],
    )
    inner.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return inner


def _kpi_row(styles: dict[str, ParagraphStyle], result: dict[str, Any]) -> Table:
    total = result.get("total_patients_evaluated")
    cohort = result.get("cohort_count")
    runtime = result.get("execution_duration_ms")
    tiles = [
        _kpi_cell(_safe(cohort, "0"), "Verified Cohort", styles),
        _kpi_cell(_safe(total, "0"), "Patients Evaluated", styles),
        _kpi_cell(_pct(cohort, total), "Cohort Rate", styles),
        _kpi_cell(f"{_safe(runtime, '—')} ms", "Engine Runtime", styles),
    ]
    table = Table([tiles], colWidths=[1.75 * inch] * 4)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
                ("BOX", (0, 0), (-1, -1), 1, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return table


def _styled_table(header: list[str], rows: list[list[Any]], styles: dict[str, ParagraphStyle], col_widths: list[float]) -> Table:
    data = [[Paragraph(h, styles["cell_header"]) for h in header]]
    for row in rows:
        data.append([Paragraph(_safe(c), styles["cell"]) for c in row])
    table = Table(data, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("BACKGROUND", (0, 1), (-1, -1), WHITE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    table.setStyle(TableStyle(style_cmds))
    return table


def _write_branded_pdf(path: Path, result: dict[str, Any], *, is_demo_data: bool) -> None:
    styles = _build_styles()
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="ClinData Shield Clinical Research Report",
        author="ClinData Shield Clinical Data Engine",
    )

    story: list[Any] = []
    story.append(_header_table(styles, is_demo_data))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=3, color=TEAL, spaceAfter=8))

    if is_demo_data:
        banner = Table(
            [[Paragraph("SYNTHETIC DEMO DATA — Not official hackathon dataset results.", styles["alert"])]],
            colWidths=[7 * inch],
        )
        banner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), DEMO_BG),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#FECACA")),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(banner)
        story.append(Spacer(1, 10))

    story.append(Paragraph("Research Question", styles["h1"]))
    story.append(
        Paragraph(
            _safe(result.get("query_description") or result.get("query_name"), "Approved clinical research query"),
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            f"Query version <b>{_safe(result.get('query_version'))}</b> · Run ID <b>{_safe(result.get('run_id'))}</b> · "
            f"Generated {_utc_now().strftime('%Y-%m-%d %H:%M UTC')}",
            styles["muted"],
        )
    )
    story.append(Spacer(1, 8))
    story.append(_kpi_row(styles, result))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "All patient counts were produced by the deterministic Clinical Data Engine. "
            "The AI assistant never invents clinical results.",
            styles["muted"],
        )
    )

    # Funnel
    story.append(Paragraph("Inclusion Funnel", styles["h1"]))
    funnel = result.get("funnel") or []
    total = result.get("total_patients_evaluated")
    funnel_rows = []
    prev = None
    for i, step in enumerate(funnel, start=1):
        count = step.get("count")
        drop = "—" if prev is None or count is None else str(max(int(prev) - int(count), 0))
        funnel_rows.append(
            [str(i), step.get("label"), count, _pct(count, total), drop]
        )
        prev = count
    if funnel_rows:
        story.append(
            _styled_table(
                ["#", "Eligibility Criterion", "Count", "% of Total", "Drop"],
                funnel_rows,
                styles,
                [0.35 * inch, 3.6 * inch, 0.9 * inch, 0.9 * inch, 0.8 * inch],
            )
        )
    else:
        story.append(Paragraph("No funnel steps available.", styles["body"]))

    # Exclusions
    story.append(Paragraph("Exclusions & Data-Quality Notes", styles["h1"]))
    exclusions = result.get("exclusions") or []
    if exclusions:
        ex_rows = [[ex.get("reason"), ex.get("label"), ex.get("count")] for ex in exclusions]
        story.append(
            _styled_table(
                ["Reason Code", "Description", "Count"],
                ex_rows,
                styles,
                [1.7 * inch, 4.3 * inch, 0.8 * inch],
            )
        )
        story.append(
            Paragraph(
                "Exclusion counts are reported as separate quality signals and may overlap across patients.",
                styles["muted"],
            )
        )
    else:
        story.append(Paragraph("No exclusion metrics recorded for this run.", styles["body"]))

    # Rules
    story.append(Paragraph("Applied Clinical Rules", styles["h1"]))
    rules = result.get("rules") or {
        "diagnosis_code": "44054006",
        "medication": "metformin",
        "minimum_age": 18,
        "observation_code": "4548-4",
        "threshold": 5.7,
        "comparison_operator": ">",
        "date_rule": "strictly_later_calendar_date",
        "counting_method": "distinct_patient",
    }
    rule_rows = [[k, v] for k, v in rules.items()]
    story.append(
        _styled_table(
            ["Rule", "Value"],
            rule_rows,
            styles,
            [2.8 * inch, 4.0 * inch],
        )
    )

    # Fingerprints
    story.append(Paragraph("Dataset Fingerprints (Reproducibility)", styles["h1"]))
    fingerprints = result.get("dataset_fingerprints") or {}
    if fingerprints:
        fp_rows = [[k, v] for k, v in fingerprints.items()]
        story.append(
            _styled_table(
                ["Dataset", "SHA-256 Prefix"],
                fp_rows,
                styles,
                [2.2 * inch, 4.6 * inch],
            )
        )
    else:
        story.append(Paragraph("Fingerprints unavailable for this run.", styles["body"]))

    # Privacy
    story.append(Paragraph("Privacy & Limitations", styles["h1"]))
    privacy_box = Table(
        [
            [
                Paragraph(
                    "<b>Aggregate-only report.</b> No patient identifiers, names, DOB, or raw clinical rows are included.<br/>"
                    "<b>Pseudonymization ≠ anonymization.</b> ClinData Shield is a hackathon research prototype and is "
                    "<b>not certified</b> for real clinical deployment or PHI handling.",
                    styles["body"],
                )
            ]
        ],
        colWidths=[7 * inch],
    )
    privacy_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#F59E0B")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(KeepTogether([privacy_box]))
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=6))
    story.append(
        Paragraph(
            "ClinData Shield · Dumroo Hackathon · Mini Clinical Data Platform · "
            "Generated from verified Clinical Data Engine output",
            styles["footer"],
        )
    )

    def _page(canvas, _doc):
        canvas.saveState()
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(2)
        canvas.line(18 * mm, 10 * mm, A4[0] - 18 * mm, 10 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(SLATE)
        canvas.drawString(18 * mm, 6 * mm, "ClinData Shield")
        canvas.drawRightString(A4[0] - 18 * mm, 6 * mm, f"Page {_doc.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_page, onLaterPages=_page)
