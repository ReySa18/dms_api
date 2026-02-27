"""DMS Backend API - Document Text Extraction."""

from __future__ import annotations

import io

import structlog

logger = structlog.get_logger()


def extract_text(file_content: bytes, file_type: str) -> str:
    """Extract text content from PDF, DOCX, or XLSX files."""
    file_type = file_type.lower()
    try:
        if file_type == "pdf":
            return _extract_pdf(file_content)
        elif file_type == "docx":
            return _extract_docx(file_content)
        elif file_type == "xlsx":
            return _extract_xlsx(file_content)
        else:
            return f"Text extraction not supported for .{file_type}"
    except Exception as e:
        logger.warning("text_extraction_failed", file_type=file_type, error=str(e))
        return f"Unable to extract text: {str(e)}"


def _extract_pdf(content: bytes) -> str:
    from PyPDF2 import PdfReader
    reader = PdfReader(io.BytesIO(content))
    text_parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            text_parts.append(text)
    return "\n\n".join(text_parts) or "No text content found in PDF"


def _extract_docx(content: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(content))
    text_parts = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n\n".join(text_parts) or "No text content found in DOCX"


def _extract_xlsx(content: bytes) -> str:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    text_parts = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        text_parts.append(f"=== Sheet: {sheet} ===")
        for row in ws.iter_rows(values_only=True):
            row_text = "\t".join(str(cell) if cell is not None else "" for cell in row)
            if row_text.strip():
                text_parts.append(row_text)
    return "\n".join(text_parts) or "No content found in XLSX"
