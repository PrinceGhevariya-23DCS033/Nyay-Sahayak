from typing import Dict, Any
import logging
import concurrent.futures
from langgraph.graph import StateGraph, END
from app.ai.schemas import PipelineState
from app.ocr.extractor import extract_text_from_pdf
from app.document_intelligence.analyzer import analyze_document
from app.classifier.zero_shot import classify_document
from app.clause_engine.segmenter import segment_clauses
from app.entities.extractor import extract_entities
from app.rules.engine import run_rule_engine
from app.ai.clause_explainer import explain_clauses_batch
from app.ai.summarizer import summarize_document
from app.ai.vectorstore import vector_manager
from app.risk_engine.scorer import calculate_risk_score
from app.human_review.service import flag_for_review
from app.db.base import SessionLocal
from app.models.document import Document

logger = logging.getLogger(__name__)

STAGES = [
    "ocr",
    "document_intelligence",
    "classification",
    "clause_segmentation",
    "entity_extraction",
    "rule_engine",
    "clause_explanation",
    "summarization",
    "risk_scoring",
    "human_review_queue",
    "vector_indexing",
    "finalizing",
]


def _update_stage(doc_id: str, stage: str, error: str = None):
    """Update document processing stage in DB for real-time frontend visibility."""
    try:
        db = SessionLocal()
        doc = db.query(Document).filter(Document.id == int(doc_id)).first()
        if doc:
            doc.processing_stage = stage
            if error:
                doc.error = error[:2000]
            db.commit()
    except Exception as e:
        logger.warning(f"Failed to update stage {stage} for doc {doc_id}: {e}")
    finally:
        try:
            db.close()
        except Exception:
            pass


def node_ocr(state: PipelineState) -> PipelineState:
    """
    Stage 1: OCR — extract text from PDF.
    For text PDFs: instant (PyMuPDF direct).
    For scanned: lightweight OCR.
    """
    doc_id = state["document_id"]
    _update_stage(doc_id, "ocr")
    try:
        result = extract_text_from_pdf(state["file_bytes"])
        state["ocr_result"] = result
        logger.info(f"[Doc {doc_id}] OCR done: {result['page_count']} pages, conf={result['ocr_confidence']:.1f}%")
    except Exception as e:
        logger.error(f"OCR failed: {e}")
        state["ocr_result"] = {"full_text": "", "pages": [], "ocr_confidence": 0, "page_count": 0}
        state["error"] = f"ocr: {str(e)}"
        _update_stage(doc_id, "ocr_failed", str(e))
    return state


def node_parallel_intel_classify(state: PipelineState) -> PipelineState:
    """
    Stage 2 (Parallel): Run document_intelligence + classification concurrently.
    Both depend only on OCR result, so they can run at the same time.
    Saves the time of whichever is slower.
    """
    doc_id = state["document_id"]
    _update_stage(doc_id, "analyzing")

    text = state.get("ocr_result", {}).get("full_text", "")
    pages = state.get("ocr_result", {}).get("pages", [])

    def _run_doc_intel():
        try:
            if pages:
                return analyze_document(pages, state["file_bytes"])
            return {"language": "en", "layout_type": "unknown", "has_tables": False,
                    "has_signatures": False, "has_stamps": False, "has_handwritten_notes": False}
        except Exception as e:
            logger.warning(f"Doc intelligence failed: {e}")
            return {"language": "en", "layout_type": "unknown", "has_tables": False,
                    "has_signatures": False, "has_stamps": False, "has_handwritten_notes": False}

    def _run_classify():
        try:
            if text:
                return classify_document(text)
            return {"document_type": "Other/Unknown", "confidence": 0.0}
        except Exception as e:
            logger.warning(f"Classification failed: {e}")
            return {"document_type": "Other/Unknown", "confidence": 0.0}

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        fut_intel = executor.submit(_run_doc_intel)
        fut_cls = executor.submit(_run_classify)
        di = fut_intel.result()
        cls = fut_cls.result()

    state["doc_intelligence"] = di
    state["document_type"] = cls.get("document_type", "Other/Unknown")
    state["classification_confidence"] = cls.get("confidence", 0.0)
    logger.info(f"[Doc {doc_id}] Classified as '{state['document_type']}' ({state['classification_confidence']:.2f})")
    return state


def node_segment(state: PipelineState) -> PipelineState:
    """Stage 3: Clause segmentation — fast regex/rule-based, no LLM needed."""
    doc_id = state["document_id"]
    _update_stage(doc_id, "clause_segmentation")
    try:
        text = state.get("ocr_result", {}).get("full_text", "")
        pages = state.get("ocr_result", {}).get("pages", [])
        if text:
            markers = [{"page": p["page_number"], "char_start": text.find(p["text"])} for p in pages]
            state["clauses"] = segment_clauses(text, markers)
        else:
            state["clauses"] = []
        logger.info(f"[Doc {doc_id}] Segmented {len(state['clauses'])} clauses")
    except Exception as e:
        logger.warning(f"Segmentation failed: {e}")
        state["clauses"] = []
    return state


def node_parallel_entities_rules(state: PipelineState) -> PipelineState:
    """
    Stage 4 (Parallel): Run entity_extraction + rule_engine concurrently.
    Both depend only on clauses, so they can run at the same time.
    """
    doc_id = state["document_id"]
    _update_stage(doc_id, "analysis")

    clauses = state.get("clauses", [])
    full_text = state.get("ocr_result", {}).get("full_text", "")

    def _run_entities():
        try:
            return extract_entities(clauses, full_text)
        except Exception as e:
            logger.warning(f"Entity extraction failed: {e}")
            return []

    def _run_rules():
        try:
            return run_rule_engine(clauses)
        except Exception as e:
            logger.warning(f"Rule engine failed: {e}")
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        fut_ent = executor.submit(_run_entities)
        fut_rules = executor.submit(_run_rules)
        state["entities"] = fut_ent.result()
        state["rule_flags"] = fut_rules.result()

    logger.info(f"[Doc {doc_id}] Extracted {len(state['entities'])} entities, {len(state['rule_flags'])} flags")
    return state


def node_parallel_llm_tasks(state: PipelineState) -> PipelineState:
    """
    Stage 5 (Parallel): Run clause_explanation + summarization concurrently.
    Both need LLM but are independent of each other.
    This is the biggest time saver — cuts LLM wait time nearly in half.
    """
    doc_id = state["document_id"]
    _update_stage(doc_id, "ai_analysis")

    def _run_explain():
        try:
            flagged_ids = {f["clause_id"] for f in state.get("rule_flags", [])}
            flagged_clauses = [c for c in state.get("clauses", []) if c["clause_id"] in flagged_ids]
            if not flagged_clauses:
                return []
            # Limit to top 10 flagged clauses for speed
            flagged_clauses = flagged_clauses[:10]
            doc_type = state.get("document_type", "Unknown")
            explanations = []
            batch_size = 10  # Larger batch = fewer LLM calls
            for i in range(0, len(flagged_clauses), batch_size):
                batch = flagged_clauses[i:i + batch_size]
                explanations.extend(explain_clauses_batch(batch, doc_type))
            return explanations
        except Exception as e:
            logger.warning(f"Clause explanation failed: {e}")
            return []

    def _run_summarize():
        try:
            full_text = state.get("ocr_result", {}).get("full_text", "")
            clauses = state.get("clauses", [])
            doc_type = state.get("document_type", "Unknown")
            if full_text:
                return summarize_document(full_text, clauses, doc_type)
            return {"executive_summary": "No text extracted", "detailed_summary": "", "one_minute_summary": "", "eli5": ""}
        except Exception as e:
            logger.warning(f"Summarization failed: {e}")
            return {"executive_summary": "Summary generation failed", "detailed_summary": "", "one_minute_summary": "", "eli5": ""}

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        fut_explain = executor.submit(_run_explain)
        fut_summarize = executor.submit(_run_summarize)
        state["clause_explanations"] = fut_explain.result()
        state["summary"] = fut_summarize.result()

    logger.info(f"[Doc {doc_id}] AI analysis done: {len(state['clause_explanations'])} explanations")
    return state


def node_parallel_risk_review(state: PipelineState) -> PipelineState:
    """
    Stage 6 (Parallel): Risk scoring + human review queue — both pure computation, run together.
    """
    doc_id = state["document_id"]
    _update_stage(doc_id, "risk_scoring")

    def _calc_risk():
        try:
            return calculate_risk_score(
                state.get("rule_flags", []),
                state.get("clause_explanations", []),
                document_type=state.get("document_type", "Unknown"),
                clauses=state.get("clauses", [])
            )
        except Exception as e:
            logger.warning(f"Risk calculation failed: {e}")
            return {"risk_score": 0, "overall_risk_explanation": ""}

    def _queue_review():
        try:
            return flag_for_review(state.get("rule_flags", []), state.get("clause_explanations", []))
        except Exception as e:
            logger.warning(f"Human review queue failed: {e}")
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        fut_risk = executor.submit(_calc_risk)
        fut_review = executor.submit(_queue_review)
        risk_res = fut_risk.result()
        if isinstance(risk_res, dict):
            state["risk_score"] = risk_res.get("risk_score", 0)
            state["llm_risk_analysis"] = risk_res
        else:
            state["risk_score"] = int(risk_res)
            state["llm_risk_analysis"] = {"risk_score": state["risk_score"]}

        state["human_review_queue"] = fut_review.result()

    logger.info(f"[Doc {doc_id}] Risk score: {state['risk_score']}")
    return state


def node_index_doc(state: PipelineState) -> PipelineState:
    """Stage 7: Vector indexing — non-blocking, best effort."""
    doc_id = state["document_id"]
    _update_stage(doc_id, "vector_indexing")
    try:
        vector_manager.index_clauses(state["document_id"], state.get("clauses", []))
    except Exception as e:
        logger.warning(f"Vector indexing failed (non-critical): {e}")
    return state


def node_finalize(state: PipelineState) -> PipelineState:
    """Stage 8: Mark as done."""
    doc_id = state["document_id"]
    _update_stage(doc_id, "finalizing")
    state["status"] = "completed"
    return state


# ─── Build optimized graph ────────────────────────────────────────────────────
# Pipeline structure:
#   ocr
#    └─ parallel(doc_intel + classify)
#        └─ segment
#            └─ parallel(entities + rules)
#                └─ parallel(explain_clauses + summarize)
#                    └─ parallel(risk_score + human_review)
#                        └─ vector_index
#                            └─ finalize

builder = StateGraph(PipelineState)
builder.add_node("ocr", node_ocr)
builder.add_node("intel_classify", node_parallel_intel_classify)
builder.add_node("segment", node_segment)
builder.add_node("entities_rules", node_parallel_entities_rules)
builder.add_node("llm_tasks", node_parallel_llm_tasks)
builder.add_node("risk_review", node_parallel_risk_review)
builder.add_node("index_doc", node_index_doc)
builder.add_node("finalize", node_finalize)

builder.set_entry_point("ocr")
builder.add_edge("ocr", "intel_classify")
builder.add_edge("intel_classify", "segment")
builder.add_edge("segment", "entities_rules")
builder.add_edge("entities_rules", "llm_tasks")
builder.add_edge("llm_tasks", "risk_review")
builder.add_edge("risk_review", "index_doc")
builder.add_edge("index_doc", "finalize")
builder.add_edge("finalize", END)

analysis_graph = builder.compile()
