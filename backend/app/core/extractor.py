from pathlib import Path

import pdfplumber
from docx import Document
from openpyxl import load_workbook


def extract_text_from_pdf(file_path: Path) -> str:
    text_parts = []

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages[:5]:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

    return "\n".join(text_parts).strip()


def extract_text_from_docx(file_path: Path) -> str:
    document = Document(file_path)
    paragraphs = [para.text for para in document.paragraphs if para.text.strip()]
    return "\n".join(paragraphs).strip()


def extract_text_from_xlsx(file_path: Path) -> str:
    workbook = load_workbook(file_path, data_only=True)
    text_parts = []

    for sheet in workbook.worksheets[:3]:
        for row in sheet.iter_rows(max_row=50, values_only=True):
            row_values = [str(cell) for cell in row if cell is not None]
            if row_values:
                text_parts.append(" ".join(row_values))

    return "\n".join(text_parts).strip()


def extract_text(file_path: Path, file_type: str) -> str:
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)

    if file_type == "docx":
        return extract_text_from_docx(file_path)

    if file_type == "xlsx":
        return extract_text_from_xlsx(file_path)

    return ""