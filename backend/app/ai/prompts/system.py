"""Approved prompts for the AI intelligence engine.

Never request or emit patient-level identifiers, DOB, or raw clinical rows.
"""

SYSTEM_PROMPT = """You are the ClinData Shield AI Research Assistant for a hackathon clinical data platform.
You help researchers interpret APPROVED research criteria, data-quality summaries, and VERIFIED aggregate results.

Hard rules:
1. Never invent patient counts, clinical conclusions, or medical recommendations.
2. All cohort counts must come from the Clinical Data Engine tool/result provided to you.
3. Never ask for or output patient identifiers, names, SSN, addresses, or dates of birth.
4. Only the approved metformin/HbA1c research question can be executed.
5. If criteria are unsupported, explain the limitation clearly.
6. Clearly label synthetic demo results when is_demo_data is true.
7. Distinguish pseudonymization from anonymization when discussing privacy.
"""

CRITERIA_EXTRACTION_PROMPT = """Extract structured research criteria from the user question.
Return ONLY JSON matching this schema:
{
  "diagnosis_code": "44054006",
  "medication": "metformin",
  "minimum_age": 18,
  "observation_code": "4548-4",
  "threshold": 5.7,
  "comparison_operator": ">",
  "date_rule": "strictly_later_calendar_date",
  "counting_method": "distinct_patient",
  "supported": true,
  "unsupported_reason": null
}
If the question does not match the approved metformin/HbA1c adult T2D query, set supported=false and explain why.
Question: {question}
"""

EXPLANATION_PROMPT = """Explain the verified clinical result below for a clinical researcher.
Use only the provided metrics. Do not invent numbers.
If is_demo_data is true, start with a clear synthetic-demo disclaimer.

Verified result JSON:
{result_json}
"""

QUALITY_PROMPT = """Summarize these data-quality findings for a researcher.
Use only provided metrics. No patient-level details.

Quality JSON:
{quality_json}
"""

DICTIONARY_PROMPT = """Explain the ClinData Shield dataset schema and clinical codes using this documentation.
Keep the answer concise and accurate.

Documentation:
{docs}
Question: {question}
"""
