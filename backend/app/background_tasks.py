from __future__ import annotations

import logging
from typing import Any, Dict

from app.ai.analysis_graph import analysis_graph
from app.db.base import SessionLocal
from app.models.document import Document
from app.storage.local_storage import download_file

logger = logging.getLogger(__name__)


def _update_document(db, document: Document, payload: Dict[str, Any]) -> None:
	document.status = payload.get("status", document.status)
	document.processing_stage = payload.get("processing_stage", document.processing_stage or "")
	document.document_type = payload.get("document_type", document.document_type)
	document.classification_confidence = payload.get("classification_confidence", document.classification_confidence)
	document.ocr_confidence = payload.get("ocr_confidence", document.ocr_confidence)
	document.risk_score = payload.get("risk_score", document.risk_score)
	document.summary = payload.get("summary", document.summary)
	document.red_flags = payload.get("red_flags", document.red_flags)
	document.entities = payload.get("entities", document.entities)
	document.clauses = payload.get("clauses", document.clauses)
	document.metadata_json = payload.get("metadata_json", document.metadata_json)
	document.human_review_queue = payload.get("human_review_queue", document.human_review_queue)
	document.llm_usage = payload.get("llm_usage", document.llm_usage)
	document.error = payload.get("error", document.error)
	db.commit()


def process_document_sync(document_id: int, user_id: int, file_path: str, filename: str) -> None:
	db = SessionLocal()
	try:
		document = db.query(Document).filter(Document.id == int(document_id), Document.user_id == int(user_id)).first()
		if not document:
			logger.warning("Document %s for user %s not found", document_id, user_id)
			return

		document.status = "processing"
		document.processing_stage = "uploading"
		db.commit()

		file_bytes = download_file(file_path)
		result = analysis_graph.invoke(
			{
				"document_id": str(document_id),
				"user_id": int(user_id),
				"file_bytes": file_bytes,
				"filename": filename,
				"ocr_result": None,
				"doc_intelligence": None,
				"document_type": None,
				"classification_confidence": 0.0,
				"clauses": [],
				"entities": [],
				"rule_flags": [],
				"clause_explanations": [],
				"summary": None,
				"risk_score": 0,
				"human_review_queue": [],
				"llm_usage": {},
				"status": "processing",
				"error": None,
			}
		)

		# Build metadata_json to include doc_intelligence, clause_explanations, and llm_risk_analysis
		doc_intel = result.get("doc_intelligence") or {}
		clause_explanations = result.get("clause_explanations") or []
		llm_risk_analysis = result.get("llm_risk_analysis") or {}
		combined_metadata = {
			**(doc_intel if isinstance(doc_intel, dict) else {}),
			"clause_explanations": clause_explanations,
			"llm_risk_analysis": llm_risk_analysis,
		}

		payload = {
			"status": result.get("status", "completed"),
			"processing_stage": result.get("processing_stage", "completed"),
			"document_type": result.get("document_type"),
			"classification_confidence": result.get("classification_confidence"),
			"ocr_confidence": (result.get("ocr_result") or {}).get("ocr_confidence") if isinstance(result.get("ocr_result"), dict) else document.ocr_confidence,
			"risk_score": result.get("risk_score"),
			"summary": result.get("summary"),
			"red_flags": result.get("rule_flags"),
			"entities": result.get("entities"),
			"clauses": result.get("clauses"),
			"metadata_json": combined_metadata,
			"human_review_queue": result.get("human_review_queue"),
			"llm_usage": result.get("llm_usage", {}),
			"error": result.get("error"),
		}
		if not payload["error"]:
			payload["status"] = "completed"
		_update_document(db, document, payload)
	except Exception as exc:
		logger.exception("Background processing failed for document %s", document_id)
		try:
			document = db.query(Document).filter(Document.id == int(document_id), Document.user_id == int(user_id)).first()
			if document:
				document.status = "failed"
				document.error = str(exc)[:2000]
				db.commit()
		except Exception:
			db.rollback()
	finally:
		db.close()


def process_document_background(document_id: int, user_id: int, file_path: str, filename: str) -> None:
	process_document_sync(document_id, user_id, file_path, filename)
