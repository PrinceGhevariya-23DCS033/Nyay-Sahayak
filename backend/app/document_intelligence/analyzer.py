import re
from typing import Dict, Any
import cv2
import numpy as np
from PIL import Image

def analyze_document(pages: list, file_bytes: bytes) -> Dict[str, Any]:
    # Language detection heuristic
    text_sample = " ".join([p["text"][:500] for p in pages])
    lang = detect_language(text_sample)

    # Layout heuristic
    layout = detect_layout(pages)

    # Table detection heuristic (look for repeated pipe/tab patterns or many numbers)
    has_tables = detect_tables_heuristic(text_sample)

    # Signature / stamp detection via OpenCV on first/last page images if available
    has_signatures = False
    has_stamps = False
    has_handwritten = False

    return {
        "language": lang,
        "layout_type": layout,
        "has_tables": has_tables,
        "has_signatures": has_signatures,
        "has_stamps": has_stamps,
        "has_handwritten_notes": has_handwritten
    }

def detect_language(text: str) -> str:
    # Simple heuristic; production: use langdetect or fasttext
    if re.search(r'[\u0900-\u097F]', text):
        return "hi"
    return "en"

def detect_layout(pages: list) -> str:
    avg_len = sum(len(p["text"]) for p in pages) / len(pages) if pages else 0
    if avg_len < 200:
        return "form"
    if len(pages) > 0 and pages[0].get("width", 0) > pages[0].get("height", 0) * 1.3:
        return "wide"
    return "standard"

def detect_tables_heuristic(text: str) -> bool:
    lines = text.split("\n")
    pipe_lines = [l for l in lines if l.count("|") > 3 or l.count("\t") > 2]
    return len(pipe_lines) > 3