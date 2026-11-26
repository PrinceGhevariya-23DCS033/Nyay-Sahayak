import re
from typing import List, Dict, Any

CLAUSE_PATTERN = re.compile(
    r'(?:^|\n)\s*(?:(?:Clause|Section|Article|\d+[.\d]*)\s*[.:—-]?\s*)?'
    r'([A-Z][A-Za-z\s\-]{3,60})[.:—-]?\s*\n'
    r'(.{100,4000}?)(?=\n(?:Clause|Section|Article|\d+[.\d]*)\s*[.:—-]?\s*[A-Z]|\Z)',
    re.DOTALL | re.MULTILINE
)

def segment_clauses(full_text: str, page_markers: list) -> List[Dict[str, Any]]:
    clauses = []
    matches = list(CLAUSE_PATTERN.finditer(full_text))

    if not matches:
        # Fallback: split by double newlines with length heuristic
        chunks = [c.strip() for c in re.split(r'\n\s*\n', full_text) if len(c.strip()) > 150]
        for i, chunk in enumerate(chunks):
            clauses.append(_build_clause(i+1, f"Section {i+1}", chunk, page_markers))
        return clauses

    for i, m in enumerate(matches):
        heading = m.group(1).strip()
        body = m.group(2).strip()
        clauses.append(_build_clause(i+1, heading, body, page_markers, m.start()))

    return clauses

def _build_clause(idx: int, heading: str, text: str, page_markers: list, char_pos: int = 0) -> Dict[str, Any]:
    page = 1
    for pm in page_markers:
        if char_pos >= pm["char_start"]:
            page = pm["page"]
    return {
        "clause_id": f"C{idx:03d}",
        "page_number": page,
        "section_number": f"{idx}",
        "heading": heading,
        "subheading": "",
        "clause_text": text,
        "coordinates": None,
        "confidence": 0.85 if len(text) > 200 else 0.6
    }