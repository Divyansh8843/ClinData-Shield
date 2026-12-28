"""LangGraph-controlled AI research workflow.

The LLM never invents clinical counts. Execution uses the deterministic engine only.
Works in demo/fallback mode when LLM_API_KEY is unavailable.
"""

from __future__ import annotations

import json
import re
from typing import Any, TypedDict

from app.ai.prompts.system import (
    CRITERIA_EXTRACTION_PROMPT,
    DICTIONARY_PROMPT,
    EXPLANATION_PROMPT,
    QUALITY_PROMPT,
    SYSTEM_PROMPT,
)
from app.ai.schemas import ExtractedCriteria
from app.clinical.constants import (
    HBA1C_LOINC,
    HBA1C_THRESHOLD_PERCENT,
    MINIMUM_AGE,
    QUERY_DESCRIPTION,
    QUERY_VERSION,
    T2D_SNOMED,
)
from app.config import get_settings


class WorkflowState(TypedDict, total=False):
    question: str
    mode: str
    criteria: dict
    approved: bool
    unsupported_reason: str | None
    result: dict | None
    answer: str
    llm_available: bool
    used_fallback: bool
    quality_json: dict | None
    docs: str | None
    is_demo_data: bool


APPROVED_CRITERIA = ExtractedCriteria()


def _heuristic_extract(question: str) -> ExtractedCriteria:
    q = question.lower()
    keywords = ["metformin", "hba1c", "a1c", "type 2", "t2d", "diabetes", "5.7", "adult"]
    hits = sum(1 for k in keywords if k in q)
    unsupported_signals = [
        "insulin only",
        "type 1",
        "covid",
        "cancer",
        "arbitrary sql",
        "delete",
    ]
    if any(s in q for s in unsupported_signals):
        return ExtractedCriteria(
            supported=False,
            unsupported_reason="Question requests unsupported clinical criteria outside the approved template.",
        )
    if hits >= 2 or "approved" in q or "research question" in q:
        return ExtractedCriteria(supported=True)
    if "how many" in q and ("metformin" in q or "hba1c" in q or "a1c" in q):
        return ExtractedCriteria(supported=True)
    return ExtractedCriteria(
        supported=False,
        unsupported_reason=(
            "Only the approved adult T2D metformin + HbA1c>5.7 research question can be executed. "
            "Rephrase to that question or use the Research Workspace execute button."
        ),
    )


def _llm_extract(question: str) -> ExtractedCriteria | None:
    settings = get_settings()
    if not settings.llm_available:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = _get_llm()
        if llm is None:
            return None
        prompt = CRITERIA_EXTRACTION_PROMPT.format(question=question)
        msg = llm.invoke(
            [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
        )
        content = getattr(msg, "content", str(msg))
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if not match:
            return None
        data = json.loads(match.group(0))
        return ExtractedCriteria.model_validate(data)
    except Exception:  # noqa: BLE001
        return None


def _get_llm():
    settings = get_settings()
    if not settings.llm_available:
        return None
    provider = settings.llm_provider.lower()
    try:
        if provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(api_key=settings.llm_api_key, model=settings.llm_model, temperature=0)
        if provider == "anthropic":
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(api_key=settings.llm_api_key, model=settings.llm_model, temperature=0)
    except Exception:  # noqa: BLE001
        return None
    return None


def _validate_criteria(criteria: ExtractedCriteria) -> tuple[bool, str | None]:
    if not criteria.supported:
        return False, criteria.unsupported_reason
    checks = [
        (criteria.diagnosis_code == T2D_SNOMED, "diagnosis_code must be 44054006"),
        (criteria.medication.lower() == "metformin", "medication must be metformin"),
        (criteria.minimum_age == MINIMUM_AGE, "minimum_age must be 18"),
        (criteria.observation_code == HBA1C_LOINC, "observation_code must be 4548-4"),
        (criteria.threshold == HBA1C_THRESHOLD_PERCENT, "threshold must be 5.7"),
        (criteria.comparison_operator == ">", "comparison_operator must be >"),
        (criteria.date_rule == "strictly_later_calendar_date", "date_rule unsupported"),
        (criteria.counting_method == "distinct_patient", "counting_method unsupported"),
    ]
    for ok, reason in checks:
        if not ok:
            return False, reason
    return True, None


def _explain_without_llm(result: dict[str, Any]) -> str:
    demo = ""
    if result.get("is_demo_data"):
        demo = (
            "SYNTHETIC DEMO DATA — these counts are from clearly labeled sample fixtures, "
            "not official hackathon datasets.\n\n"
        )
    funnel = "\n".join(
        f"- {s.get('label')}: {s.get('count')}" for s in result.get("funnel", [])
    )
    exclusions = "\n".join(
        f"- {e.get('label')}: {e.get('count')}" for e in result.get("exclusions", [])
    )
    return (
        f"{demo}"
        f"Verified result from Clinical Data Engine ({result.get('query_version')}).\n\n"
        f"Research question: {QUERY_DESCRIPTION}\n\n"
        f"Distinct qualifying patients: {result.get('cohort_count')}\n"
        f"Patients evaluated: {result.get('total_patients_evaluated')}\n"
        f"Run ID: {result.get('run_id')}\n"
        f"Duration: {result.get('execution_duration_ms')} ms\n\n"
        f"Inclusion funnel:\n{funnel}\n\n"
        f"Exclusion / quality notes:\n{exclusions}\n\n"
        "Counts were not generated by the language model."
    )


def _llm_explain(result: dict[str, Any]) -> str | None:
    llm = _get_llm()
    if llm is None:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        prompt = EXPLANATION_PROMPT.format(result_json=json.dumps(result, default=str))
        msg = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)])
        return getattr(msg, "content", str(msg))
    except Exception:  # noqa: BLE001
        return None


def run_research_workflow(
    question: str,
    *,
    execute_fn=None,
    mode: str = "research",
    quality_json: dict | None = None,
    docs: str | None = None,
    existing_result: dict | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    state: WorkflowState = {
        "question": question,
        "mode": mode,
        "llm_available": settings.llm_available,
        "used_fallback": False,
        "approved": False,
        "executed": False,  # type: ignore[typeddict-unknown-key]
        "result": existing_result,
        "quality_json": quality_json,
        "docs": docs,
        "is_demo_data": bool(existing_result and existing_result.get("is_demo_data")),
    }

    if mode == "dictionary":
        answer = _dictionary_answer(question, docs or "")
        state["answer"] = answer
        state["used_fallback"] = not settings.llm_available
        return state

    if mode == "quality":
        answer = _quality_answer(quality_json or {})
        state["answer"] = answer
        state["used_fallback"] = not settings.llm_available
        return state

    if mode == "explain" and existing_result:
        explained = _llm_explain(existing_result) if settings.llm_available else None
        state["answer"] = explained or _explain_without_llm(existing_result)
        state["used_fallback"] = explained is None
        state["approved"] = True
        state["is_demo_data"] = bool(existing_result.get("is_demo_data"))
        return state

    # Auto-route clear data-dictionary questions even if user stayed in research mode
    q_lower = question.lower()
    if mode == "research" and any(
        phrase in q_lower
        for phrase in ["what columns", "which columns", "data dictionary", "schema", "list columns", "fields in"]
    ):
        state["answer"] = _dictionary_answer(question, docs or "")
        state["used_fallback"] = not settings.llm_available
        return state

    # research mode
    criteria = _llm_extract(question)
    if criteria is None:
        criteria = _heuristic_extract(question)
        state["used_fallback"] = True

    approved, reason = _validate_criteria(criteria)
    state["criteria"] = criteria.model_dump()
    state["approved"] = approved
    state["unsupported_reason"] = reason

    if not approved:
        state["answer"] = (
            f"I cannot execute that request against the clinical engine.\n\n"
            f"Reason: {reason}\n\n"
            f"Approved question: {QUERY_DESCRIPTION}\n"
            f"Query version: {QUERY_VERSION}"
        )
        return state

    if execute_fn is None:
        state["answer"] = (
            "Criteria validated against the approved template, but no datasets are ready. "
            "Upload/process datasets or load synthetic demo data, then retry."
        )
        return state

    result = execute_fn()
    state["result"] = result
    state["is_demo_data"] = bool(result.get("is_demo_data"))
    explained = _llm_explain(result) if settings.llm_available else None
    state["answer"] = explained or _explain_without_llm(result)
    if explained is None:
        state["used_fallback"] = True
    return state


def _dictionary_answer(question: str, docs: str) -> str:
    llm = _get_llm()
    if llm is not None:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            prompt = DICTIONARY_PROMPT.format(docs=docs, question=question)
            msg = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)])
            return getattr(msg, "content", str(msg))
        except Exception:  # noqa: BLE001
            pass
    return (
        "Data dictionary (fallback):\n"
        "- patients: Id, BIRTHDATE, demographics\n"
        "- conditions: PATIENT, CODE, DESCRIPTION, START\n"
        "- medications: PATIENT, CODE, DESCRIPTION, START\n"
        "- observations: PATIENT, CODE, VALUE, UNITS, DATE\n"
        f"- T2D SNOMED: {T2D_SNOMED}\n"
        f"- HbA1c LOINC: {HBA1C_LOINC}\n"
        f"Question received: {question}"
    )


def _quality_answer(quality_json: dict) -> str:
    llm = _get_llm()
    if llm is not None:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            prompt = QUALITY_PROMPT.format(quality_json=json.dumps(quality_json, default=str))
            msg = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)])
            return getattr(msg, "content", str(msg))
        except Exception:  # noqa: BLE001
            pass
    summary = quality_json.get("summary", quality_json)
    return (
        "Data-quality summary (deterministic fallback):\n"
        f"{json.dumps(summary, indent=2, default=str)}\n\n"
        "This summary uses backend validation metrics only."
    )


# Optional LangGraph compilation when package is available
def build_graph():
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(dict)

        def understand(state: dict) -> dict:
            return state

        def extract(state: dict) -> dict:
            crit = _heuristic_extract(state.get("question", ""))
            state["criteria"] = crit.model_dump()
            return state

        def validate(state: dict) -> dict:
            crit = ExtractedCriteria.model_validate(state.get("criteria") or {})
            ok, reason = _validate_criteria(crit)
            state["approved"] = ok
            state["unsupported_reason"] = reason
            return state

        graph.add_node("understand", understand)
        graph.add_node("extract", extract)
        graph.add_node("validate", validate)
        graph.set_entry_point("understand")
        graph.add_edge("understand", "extract")
        graph.add_edge("extract", "validate")
        graph.add_edge("validate", END)
        return graph.compile()
    except Exception:  # noqa: BLE001
        return None
