from app.ai.guidance_engine import GuidanceEngine


def test_india_code_error_still_attempts_final_llm(monkeypatch):
    engine = GuidanceEngine()
    llm_calls = []

    monkeypatch.setattr(
        "app.ai.guidance_engine.situation_analyzer.analyze",
        lambda situation, state=None: {
            "state": None, "city": None, "missing_facts": [],
            "legal_problem_candidates": ["online purchase"],
            "facts": [], "events": [], "relationships": [],
            "documents": [], "user_goal": "understand remedies",
        },
    )
    monkeypatch.setattr(
        "app.ai.guidance_engine.legal_research_planner.plan",
        lambda *args, **kwargs: {
            "legal_questions": ["What remedy exists?"],
            "act_queries": ["consumer refund remedy"],
            "judgment_queries": [], "constitutional_queries": [],
            "facts_to_clarify": [],
            "jurisdiction": {"country": "India", "state": None, "city": None},
            "potential_legal_domains": ["online purchase"],
            "situation": "test",
        },
    )
    monkeypatch.setattr("app.ai.guidance_engine.legal_rag.retrieve_sync", lambda *args, **kwargs: {
        "acts": [], "constitutional_refs": [], "judgments": [],
        "current_law_checks": [], "retrieval_errors": ["INDIACODE_ERROR"],
        "source_statuses": {"indiacode": "INDIACODE_ERROR"}, "total": 0,
    })
    monkeypatch.setattr("app.ai.guidance_engine.model_router.invoke", lambda *args, **kwargs: (
        llm_calls.append(kwargs.get("task_type")) or {"content": "IndiaCode was unavailable; no verified legal conclusion."}
    ))
    monkeypatch.setattr("app.ai.guidance_engine.procedure_planner.plan", lambda **kwargs: {"steps": []})

    result = engine.analyze("A seller did not deliver my online order.")

    assert llm_calls == ["guidance"]
    assert result["research_status"] == "RETRIEVAL_ERROR"
