from __future__ import annotations

from io import BytesIO
import re
from typing import Dict, List

QUESTION_START = re.compile(
    r"^\s*(?:(?:question|q)\s*)?(?:\d{1,3}|[०-९]{1,3})\s*[\.)]\s*\S",
    re.IGNORECASE,
)
MAX_PDF_PAGES = 100


def extract_questions(text: str) -> List[str]:
    questions: List[str] = []
    current: List[str] = []

    for line in text.splitlines():
        cleaned = " ".join(line.split())
        if not cleaned:
            continue
        if QUESTION_START.match(cleaned):
            if current:
                questions.append(" ".join(current))
            current = [cleaned]
        elif current:
            current.append(cleaned)

    if current:
        questions.append(" ".join(current))

    return questions


def extract_pdf_questions(pdf_bytes: bytes, language: str) -> List[Dict[str, object]]:
    try:
        import fitz
        import pytesseract
        from PIL import Image
    except ImportError as error:
        raise RuntimeError("PDF/OCR dependencies are not installed.") from error

    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
    except (fitz.FileDataError, fitz.EmptyFileError) as error:
        raise ValueError("The PDF could not be opened.") from error

    if document.page_count > MAX_PDF_PAGES:
        raise ValueError(f"PDF must have {MAX_PDF_PAGES} pages or fewer.")
    if document.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported.")

    results: List[Dict[str, object]] = []
    for page_index, page in enumerate(document):
        page_text = page.get_text("text")
        questions = extract_questions(page_text)

        if not questions:
            try:
                image_bytes = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).tobytes("png")
                page_text = pytesseract.image_to_string(
                    Image.open(BytesIO(image_bytes)),
                    lang=language,
                    config="--psm 6",
                )
            except pytesseract.TesseractNotFoundError as error:
                raise RuntimeError(
                    "Tesseract OCR is unavailable. Install the OCR engine and requested language data."
                ) from error
            except pytesseract.TesseractError as error:
                raise RuntimeError(
                    f"OCR failed for language '{language}'. Install its Tesseract language data."
                ) from error
            questions = extract_questions(page_text)

        results.extend(
            {"page": page_index + 1, "text": question}
            for question in questions
        )

    document.close()
    return results
