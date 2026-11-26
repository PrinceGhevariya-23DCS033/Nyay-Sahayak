from app.ai.situation_analyzer import situation_analyzer
from app.ai.rag.legal_rag import LegalRAG
from app.ai.legal_research_planner import LegalResearchPlanner
from app.legal_sources.registry import source_registry
import asyncio
import importlib


LANDLORD = (
    "My landlord in Gujarat is not returning my ₹30,000 security deposit. "
    "I moved out 60 days ago. The agreement says the deposit should be returned "
    "within 30 days. The landlord says he is keeping it because the walls need painting."
)


def test_landlord_situation_extracts_research_driving_facts():
    facts = situation_analyzer.analyze(LANDLORD)
    assert facts["state"] == "Gujarat"
    assert "tenant-landlord" in facts["relationships"]
    assert facts["amounts"] == ["₹30,000"]
    assert "rental/contract agreement" in facts["documents"]
    assert any("painting" in event for event in facts["events"])
    assert facts["user_goal"]
    assert len(facts["missing_facts"]) <= 4


def test_landlord_queries_include_facts_issue_and_jurisdiction():
    facts = situation_analyzer.analyze(LANDLORD)
    queries = situation_analyzer.research_queries(LANDLORD, facts)
    assert "security deposit tenant landlord refund Gujarat" in queries
    assert "tenant security deposit deduction repairs Gujarat" in queries


def test_employment_situation_is_not_classified_as_tenancy():
    facts = situation_analyzer.analyze("My employer has not paid me for 3 months in Maharashtra.")
    assert facts["state"] == "Maharashtra"
    assert "employee-employer" in facts["relationships"]
    assert "unpaid wages or salary" in facts["legal_problem_candidates"]
    assert "tenant-landlord" not in facts["relationships"]


def test_eviction_notice_keeps_jurisdiction_and_procedure_issue():
    facts = situation_analyzer.analyze("My landlord sent me an eviction notice in Gujarat.")
    assert facts["state"] == "Gujarat"
    assert "notice validity and procedure" in facts["legal_problem_candidates"]


def test_builder_possession_is_property_issue():
    facts = situation_analyzer.analyze("My builder has not given possession of my flat in Karnataka.")
    assert facts["state"] == "Karnataka"
    assert "homebuyer-builder" in facts["relationships"]
    assert "real estate possession" in facts["legal_problem_candidates"]


def test_employment_restraint_is_separate_issue():
    facts = situation_analyzer.analyze("My employer says I cannot join another company for 2 years in Delhi.")
    assert facts["state"] == "Delhi"
    assert "contractual restraint on employment" in facts["legal_problem_candidates"]


def test_missing_state_remains_unspecified():
    facts = situation_analyzer.analyze("My landlord is withholding my security deposit.")
    assert facts["state"] is None


def test_state_search_falls_back_to_india_wide(monkeypatch):
    calls = []
    central_result = {"verified": True, "content": "central provision"}

    def fake_search(query, state=None, db=None):
        calls.append(state)
        return [] if state == "Gujarat" else [central_result]

    rag_module = importlib.import_module("app.ai.rag.legal_rag")
    monkeypatch.setattr(rag_module.act_search, "search", fake_search)
    results = asyncio.run(LegalRAG()._run_act_search("security deposit", "Gujarat", None))

    assert calls == ["Gujarat", None]
    assert results == [central_result]


def test_planner_generates_short_queries_in_one_call(monkeypatch):
    calls = []

    def fake_invoke(messages, task_type):
        calls.append((messages, task_type))
        return {"content": '["online purchase non delivery", "consumer refund compensation", "non delivery consumer judgment"]'}

    monkeypatch.setattr("app.ai.legal_research_planner.model_router.invoke", fake_invoke)
    plan = LegalResearchPlanner().plan(
        "I ordered a laptop online and it was never delivered.",
        facts={
            "state": None,
            "city": None,
            "legal_problem_candidates": ["online purchase", "consumer refund", "deficiency in service"],
            "events": ["online order not delivered"],
            "relationships": ["consumer-seller"],
            "user_goal": "understand the applicable law and next steps",
            "missing_facts": [],
        },
    )

    queries = plan["search_queries"]
    assert len(calls) == 1
    assert calls[0][1] == "routing"
    assert all(3 <= len(query.split()) <= 8 for query in queries)
    assert all("ordered a laptop" not in query for query in queries)
    assert plan["act_queries"] == queries
    assert plan["judgment_queries"] == queries


def test_module2_source_registry_is_indiacode_only():
    assert source_registry.list_providers() == ["indiacode_ecourts"]