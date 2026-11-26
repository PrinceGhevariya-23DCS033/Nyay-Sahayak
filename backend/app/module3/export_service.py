"""
Module 3 — Document Export Service
=====================================
Generates DOCX and PDF from legal document text.
Maintains professional formatting:
  - Title, date, recipient, subject
  - Numbered paragraphs
  - Headings
  - Signature area

Dependencies (already in venv): python-docx, reportlab or fpdf2
Falls back gracefully if a library is missing.
"""
from __future__ import annotations

import io
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# DOCX export
# ---------------------------------------------------------------------------

def export_docx(document_text: str, title: str = "Legal Document") -> bytes:
    """
    Convert a legal document (plain text / markdown-like) to DOCX bytes.
    Returns raw bytes suitable for a file-download response.
    """
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        logger.error("[EXPORT] python-docx not installed. Cannot generate DOCX.")
        raise RuntimeError("python-docx library is required for DOCX export. Install it with: pip install python-docx")

    doc = Document()

    # ---- Page margins ----
    for section in doc.sections:
        section.top_margin = Inches(1.2)
        section.bottom_margin = Inches(1.2)
        section.left_margin = Inches(1.4)
        section.right_margin = Inches(1.2)

    # ---- Title block ----
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_para.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(14)
    run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)
    doc.add_paragraph()

    # ---- Body text ----
    lines = document_text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            # Blank line → small spacer paragraph
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(2)
            i += 1
            continue

        # Detect headings: ALL CAPS lines, or lines ending with ":"
        if _is_heading(line):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(line.strip())
            run.bold = True
            run.font.size = Pt(11)
            run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)

        elif line.strip().startswith(("•", "-", "*")):
            # Bullet point
            p = doc.add_paragraph(style="List Bullet")
            _add_formatted_run(p, line.strip().lstrip("•-* "))

        elif re.match(r"^\d+\.", line.strip()):
            # Numbered item
            p = doc.add_paragraph(style="List Number")
            _add_formatted_run(p, re.sub(r"^\d+\.\s*", "", line.strip()))

        else:
            # Normal paragraph
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            _add_formatted_run(p, line.strip())

        i += 1

    # ---- Save to bytes ----
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    # ALL CAPS (ignoring spaces, punctuation, numbers)
    alpha = re.sub(r"[^a-zA-Z]", "", stripped)
    if alpha and alpha == alpha.upper() and len(stripped) < 80:
        return True
    # Ends with colon and reasonably short
    if stripped.endswith(":") and len(stripped) < 60:
        return True
    return False


def _add_formatted_run(p, text: str) -> None:
    """Add text with inline bold/italic markdown support."""
    from docx.shared import Pt
    # Pattern: **bold** or *italic*
    parts = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("*") and part.endswith("*"):
            run = p.add_run(part[1:-1])
            run.italic = True
        else:
            p.add_run(part)


# ---------------------------------------------------------------------------
# PDF export
# ---------------------------------------------------------------------------

def export_pdf(document_text: str, title: str = "Legal Document") -> bytes:
    """
    Convert legal document text to PDF bytes.
    Tries fpdf2 first, then falls back to a plain-text PDF via reportlab.
    Returns raw bytes suitable for a file-download response.
    """
    try:
        return _export_pdf_fpdf(document_text, title)
    except ImportError:
        pass

    try:
        return _export_pdf_reportlab(document_text, title)
    except ImportError:
        pass

    raise RuntimeError(
        "No PDF library available. Install fpdf2 (pip install fpdf2) "
        "or reportlab (pip install reportlab)."
    )


def _export_pdf_fpdf(document_text: str, title: str) -> bytes:
    from fpdf import FPDF  # type: ignore

    pdf = FPDF()
    # set_margins(l, t, r) must be called before add_page
    pdf.set_margins(left=25, top=20, right=20)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # Title — after center-aligned multi_cell, x lands at the right edge;
    # always reset x to l_margin before subsequent writes.
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(26, 26, 46)
    pdf.multi_cell(0, 8, title.upper(), align="C")
    pdf.set_x(pdf.l_margin)
    pdf.ln(5)

    pdf.set_font("Helvetica", size=10)
    pdf.set_text_color(0, 0, 0)

    lines = document_text.split("\n")
    for line in lines:
        stripped = line.rstrip()

        if not stripped.strip():
            pdf.ln(3)
            continue

        # Reset x to left margin before every write (fpdf2 can drift x after multi_cell)
        pdf.set_x(pdf.l_margin)

        if _is_heading(stripped):
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(26, 26, 46)
            pdf.ln(3)
            pdf.set_x(pdf.l_margin)
            _pdf_write_line(pdf, stripped.strip())
            pdf.ln(2)
            pdf.set_font("Helvetica", size=10)
            pdf.set_text_color(0, 0, 0)
        else:
            _pdf_write_line(pdf, stripped)

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def _pdf_write_line(pdf, text: str) -> None:
    """Write a single line, handling latin-1 encoding safely."""
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    if not safe.strip():
        pdf.ln(3)
        return
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 6, safe)


def _export_pdf_reportlab(document_text: str, title: str) -> bytes:
    from reportlab.lib.pagesizes import A4  # type: ignore
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer  # type: ignore
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle  # type: ignore
    from reportlab.lib.units import cm  # type: ignore
    from reportlab.lib import colors  # type: ignore

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=3.5 * cm,
        rightMargin=2.5 * cm,
        topMargin=3 * cm,
        bottomMargin=3 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=14, spaceAfter=12)
    heading_style = ParagraphStyle("heading", parent=styles["Heading2"], fontSize=11, spaceAfter=4, spaceBefore=8)
    body_style = ParagraphStyle("body", parent=styles["Normal"], fontSize=10, spaceAfter=4, leading=14)

    story = []
    story.append(Paragraph(title.upper(), title_style))
    story.append(Spacer(1, 0.3 * cm))

    for line in document_text.split("\n"):
        stripped = line.rstrip()
        if not stripped.strip():
            story.append(Spacer(1, 0.15 * cm))
        elif _is_heading(stripped):
            story.append(Paragraph(stripped.strip(), heading_style))
        else:
            story.append(Paragraph(stripped.strip(), body_style))

    doc.build(story)
    return buf.getvalue()
