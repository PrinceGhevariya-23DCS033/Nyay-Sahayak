import fitz  # PyMuPDF
from PIL import Image
import io
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_bytes: bytes) -> Dict[str, Any]:
    """
    Fast PDF text extraction:
    - For text-based PDFs: direct extraction (instant, no OCR needed)
    - For scanned PDFs: lightweight OCR stub (can plug PaddleOCR later)
    - Uses a lower DPI (150 instead of 300) for faster pixmap generation
    """
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []
    full_text = ""
    confidence_accum = []

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)

        # Fast direct text extraction first — no image needed
        text = page.get_text("text")  # "text" mode is fastest

        if text.strip():
            # Text PDF — instant, no OCR needed
            confidence = 95.0
        else:
            # Scanned page — run lightweight OCR
            confidence = 0.0
            text = _ocr_page(page)
            if text.strip():
                confidence = 60.0  # OCR result

        pages.append({
            "page_number": page_num + 1,
            "text": text,
            "confidence": confidence,
            "width": page.rect.width,
            "height": page.rect.height
        })
        full_text += f"\n--- Page {page_num + 1} ---\n{text}"
        confidence_accum.append(confidence)

    doc.close()
    avg_conf = sum(confidence_accum) / len(confidence_accum) if confidence_accum else 0.0
    return {
        "full_text": full_text,
        "pages": pages,
        "ocr_confidence": avg_conf,
        "page_count": len(pages)
    }


def _ocr_page(page) -> str:
    """
    Lightweight OCR for scanned pages.
    Uses 150 DPI (vs 300) for 4x faster rendering.
    Tries pytesseract first, falls back to placeholder.
    """
    try:
        # Lower DPI = 4x fewer pixels = much faster
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")

        try:
            import pytesseract
            from PIL import Image
            img = Image.open(io.BytesIO(img_bytes))
            text = pytesseract.image_to_string(img, lang="eng+hin", config="--psm 3")
            return text
        except ImportError:
            pass

        # Fallback placeholder
        return "[Scanned page - OCR not available. Install pytesseract for OCR support.]"
    except Exception as e:
        logger.warning(f"OCR page failed: {e}")
        return ""


def ocr_image(img: Image.Image) -> tuple:
    """Legacy compatibility wrapper."""
    try:
        import pytesseract
        text = pytesseract.image_to_string(img, lang="eng+hin", config="--psm 3")
        return text, 60.0
    except Exception:
        return "[OCR required - scanned image detected]", 0.0


def extract_images_from_pdf(file_bytes: bytes) -> List[Dict]:
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    images = []
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        for img_index, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base_image = doc.extract_image(xref)
            images.append({
                "page": page_num + 1,
                "index": img_index,
                "ext": base_image["ext"],
                "bytes": base_image["image"]
            })
    doc.close()
    return images