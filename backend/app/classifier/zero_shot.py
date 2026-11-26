from typing import Dict, Any
from app.core.config import get_settings
import json
import logging

settings = get_settings()
logger = logging.getLogger(__name__)

DOCUMENT_TYPES = [
    "Employment Agreement", "Offer Letter", "Appointment Letter", "Service Agreement",
    "Vendor Agreement", "Consulting Agreement", "Rental Agreement", "Lease Agreement",
    "Sale Agreement", "Purchase Agreement", "Loan Agreement", "Mortgage Agreement",
    "Partnership Agreement", "NDA", "Terms and Conditions", "Privacy Policy",
    "Subscription Agreement", "Freelancer Contract", "Internship Agreement",
    "Consumer Agreement", "Insurance Policy", "Legal Notice", "Advocate Notice",
    "Recovery Notice", "Consumer Notice", "Company Notice", "Government Notice", "Other/Unknown"
]

# Expanded keyword map for better heuristic accuracy — avoids slow HF API call
KEYWORD_MAP = {
    "Employment Agreement":  ["employment", "employer", "employee", "salary", "designation", "probation", "joining date", "ctc", "gross salary"],
    "Offer Letter":          ["offer letter", "offer of employment", "pleased to offer", "we are delighted"],
    "Appointment Letter":    ["appointment letter", "appointed as", "you are hereby appointed"],
    "NDA":                   ["non-disclosure", "confidential information", "nda", "non disclosure", "trade secret"],
    "Rental Agreement":      ["rent", "landlord", "tenant", "lease", "monthly rent", "security deposit", "premises"],
    "Lease Agreement":       ["lease", "lessee", "lessor", "leasehold", "tenancy"],
    "Loan Agreement":        ["loan", "borrower", "lender", "interest rate", "principal amount", "repayment", "emi"],
    "Mortgage Agreement":    ["mortgage", "mortgagor", "mortgagee", "property charged"],
    "Service Agreement":     ["service", "services", "scope of work", "deliverables", "service provider", "client"],
    "Vendor Agreement":      ["vendor", "supplier", "purchase order", "vendor agreement", "supply of goods"],
    "Consulting Agreement":  ["consultant", "consulting", "advisory", "retainer", "consulting fees"],
    "Partnership Agreement": ["partner", "partnership", "profit sharing", "llp", "limited liability partnership"],
    "Sale Agreement":        ["sale", "seller", "buyer", "purchase price", "consideration", "conveyance"],
    "Insurance Policy":      ["insurance", "policy", "premium", "insured", "claim", "coverage"],
    "Legal Notice":          ["legal notice", "notice", "advocate", "whereas", "hereinafter", "demand", "cause of action"],
    "Terms and Conditions":  ["terms and conditions", "terms of service", "user agreement", "acceptance"],
    "Privacy Policy":        ["privacy policy", "personal data", "gdpr", "data protection", "cookies"],
    "Government Notice":     ["government of", "ministry", "department of", "official gazette", "g.o.", "circular"],
    "Consumer Agreement":    ["consumer", "consumer protection", "product", "warranty", "return policy"],
    "Internship Agreement":  ["internship", "intern", "stipend", "training period"],
    "Freelancer Contract":   ["freelancer", "freelance", "independent contractor", "project basis"],
}


def classify_document(text: str) -> Dict[str, Any]:
    """
    Fast heuristic-first classification.
    Only calls HF API if heuristic confidence is very low (<0.25).
    This avoids a 5-15 second network call in most cases.
    """
    heuristic = heuristic_classify(text)
    if heuristic.get("confidence", 0) >= 0.25:
        return heuristic

    # Only attempt HF API for very ambiguous documents
    if not settings.HF_API_TOKEN:
        return heuristic

    try:
        from huggingface_hub import InferenceClient
        client = InferenceClient(token=settings.HF_API_TOKEN, timeout=10)
        sample = text[:1500]
        result = client.zero_shot_classification(
            sample,
            list(KEYWORD_MAP.keys())[:10],
            model="facebook/bart-large-mnli",
            hypothesis_template="This document is about {}."
        )

        if hasattr(result, "labels") and hasattr(result, "scores"):
            result = [
                {"label": label, "score": score}
                for label, score in zip(result.labels, result.scores)
            ]
        elif isinstance(result, dict) and "labels" in result and "scores" in result:
            result = [
                {"label": label, "score": score}
                for label, score in zip(result["labels"], result["scores"])
            ]

        top = max(result, key=lambda x: x["score"])
        return {
            "document_type": top["label"],
            "confidence": round(top["score"], 3),
            "all_scores": {r["label"]: round(r["score"], 3) for r in result},
            "method": "hf_zero_shot"
        }
    except Exception as e:
        logger.warning(f"HF classification failed, using heuristic: {e}")
        return heuristic


def heuristic_classify(text: str) -> Dict[str, Any]:
    """Fast keyword-based classification — runs in microseconds."""
    t = text.lower()
    scores = {}
    for doc_type, kws in KEYWORD_MAP.items():
        hit = sum(1 for kw in kws if kw in t)
        scores[doc_type] = hit / len(kws)

    best = max(scores, key=scores.get) if scores else "Other/Unknown"
    conf = scores.get(best, 0.0)

    if conf == 0.0:
        best = "Other/Unknown"

    return {
        "document_type": best,
        "confidence": round(conf, 3),
        "all_scores": scores,
        "method": "heuristic"
    }
