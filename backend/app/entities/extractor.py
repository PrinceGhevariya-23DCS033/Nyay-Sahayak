import re
from typing import List, Dict, Any
from datetime import datetime

MONEY_RE = re.compile(r'(?:Rs\.?|INR|₹|USD|\$)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakhs?|crores?|L|Cr))?')
DATE_RE = re.compile(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b')
EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_RE = re.compile(r'\b(?:\+91[\s\-]?)?[6-9]\d{9}\b')
GST_RE = re.compile(r'\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z][Z][0-9A-Z]\b')
PAN_RE = re.compile(r'\b[A-Z]{5}[0-9]{4}[A-Z]\b')

def extract_entities(clauses: List[Dict], full_text: str) -> List[Dict[str, Any]]:
    entities = []
    text_by_clause = {c["clause_id"]: c["clause_text"] for c in clauses}

    for cid, text in text_by_clause.items():
        for match in MONEY_RE.finditer(text):
            entities.append(_entity("MONEY", match.group(), cid, match.start()))
        for match in DATE_RE.finditer(text):
            entities.append(_entity("DATE", match.group(), cid, match.start()))
        for match in EMAIL_RE.finditer(text):
            entities.append(_entity("EMAIL", match.group(), cid, match.start()))
        for match in PHONE_RE.finditer(text):
            entities.append(_entity("PHONE", match.group(), cid, match.start()))
        for match in GST_RE.finditer(text):
            entities.append(_entity("GST", match.group(), cid, match.start()))
        for match in PAN_RE.finditer(text):
            entities.append(_entity("PAN", match.group(), cid, match.start()))

    # Party extraction heuristic: lines starting with "Between" or "Party"
    for line in full_text.split("\n"):
        if re.search(r'^(Between|Party|Mr\.|Ms\.|M/s|Company)', line, re.I):
            clean = line.strip()[:120]
            if len(clean) > 10:
                entities.append(_entity("PARTY", clean, None, 0))

    return entities

def _entity(label: str, value: str, clause_id: Any, position: int) -> Dict[str, Any]:
    return {
        "type": label,
        "value": value,
        "clause_id": clause_id,
        "position": position,
        "confidence": 0.9 if label in ("GST", "PAN", "EMAIL") else 0.75
    }