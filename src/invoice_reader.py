from __future__ import annotations

from dataclasses import dataclass

import pdfplumber


@dataclass
class TextExtractionResult:
    text: str
    method: str
    warnings: list[str]


def _extract_text_pdfplumber(pdf_path: str) -> str:
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            text += page_text + "\n"
    return text.strip()


def _extract_text_ocr(pdf_path: str) -> tuple[str, str | None]:
    try:
        import pypdfium2 as pdfium  # type: ignore
        import pytesseract  # type: ignore
    except ImportError:
        return "", "OCR dependencies missing (install pypdfium2 + pytesseract)."

    text_chunks: list[str] = []
    try:
        pdf = pdfium.PdfDocument(pdf_path)
        for index in range(len(pdf)):
            page = pdf[index]
            bitmap = page.render(scale=2.0)
            pil_image = bitmap.to_pil()
            page_text = pytesseract.image_to_string(pil_image)
            if page_text:
                text_chunks.append(page_text)
    except Exception as exc:  # pragma: no cover - environment specific
        return "", f"OCR extraction failed: {exc}"

    return "\n".join(text_chunks).strip(), None


def extract_text_from_pdf(
    pdf_path: str,
    min_chars_for_direct_parse: int = 40,
    enable_ocr_fallback: bool = True,
) -> TextExtractionResult:
    warnings: list[str] = []

    direct_text = _extract_text_pdfplumber(pdf_path)
    if len(direct_text) >= min_chars_for_direct_parse:
        return TextExtractionResult(text=direct_text, method="pdfplumber", warnings=warnings)

    if not enable_ocr_fallback:
        if direct_text:
            warnings.append("Direct text extracted but below minimum length threshold.")
        return TextExtractionResult(text=direct_text, method="pdfplumber", warnings=warnings)

    ocr_text, ocr_warning = _extract_text_ocr(pdf_path)
    if ocr_warning:
        warnings.append(ocr_warning)

    if len(ocr_text) > len(direct_text):
        return TextExtractionResult(text=ocr_text, method="ocr", warnings=warnings)

    return TextExtractionResult(text=direct_text, method="pdfplumber", warnings=warnings)

