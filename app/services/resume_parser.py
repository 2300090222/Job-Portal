"""Extract raw text from uploaded resumes (PDF/DOCX) for AI matching."""
import os


def extract_text(filepath: str) -> str:
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".pdf":
            return _extract_pdf(filepath)
        elif ext == ".docx":
            return _extract_docx(filepath)
    except Exception as e:
        return f"[Could not parse resume: {e}]"
    return ""


def _extract_pdf(filepath: str) -> str:
    import pdfplumber

    text = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            text.append(page_text)
    return "\n".join(text)


def _extract_docx(filepath: str) -> str:
    import docx

    doc = docx.Document(filepath)
    return "\n".join(p.text for p in doc.paragraphs)
