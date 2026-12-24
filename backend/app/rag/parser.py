import os
import pymupdf as fitz  # PyMuPDF
from docx import Document as DocxDocument
from openpyxl import load_workbook
from PIL import Image
from typing import List, Dict, Any
from app.services.ocr_service import OCRService

class DocumentParser:
    """Parses PDF, DOCX, XLSX, text and image files into structured page elements."""

    @staticmethod
    def parse_file(file_path: str, filename: str) -> List[Dict[str, Any]]:
        ext = os.path.splitext(filename)[1].lower()
        if ext == ".pdf":
            return DocumentParser._parse_pdf(file_path)
        elif ext in [".docx", ".doc"]:
            return DocumentParser._parse_docx(file_path)
        elif ext in [".txt", ".log", ".csv", ".json", ".md"]:
            return DocumentParser._parse_txt(file_path)
        elif ext == ".xlsx":
            return DocumentParser._parse_xlsx(file_path)
        elif ext in [".png", ".jpg", ".jpeg"]:
            return DocumentParser._parse_image(file_path)
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def _parse_pdf(file_path: str) -> List[Dict[str, Any]]:
        pages = []
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text = page.get_text("text")
            if not text.strip() and page.get_images():
                # Scanned page: no text layer, so read the rendered page
                # 200 dpi, less for huge pages so that one page cannot exhaust memory
                scale = min(200 / 72, (25_000_000 / (page.rect.width * page.rect.height)) ** 0.5)
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale))
                text = OCRService.extract_text(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            if text.strip():
                pages.append({
                    "page_number": page_num + 1,
                    "section_title": f"Page {page_num + 1}",
                    "content": text.strip()
                })
        doc.close()
        return pages

    @staticmethod
    def _parse_docx(file_path: str) -> List[Dict[str, Any]]:
        doc = DocxDocument(file_path)
        content_blocks = []
        current_section = "Introduction"
        current_text = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            if para.style.name.startswith("Heading"):
                if current_text:
                    content_blocks.append({
                        "page_number": 1,
                        "section_title": current_section,
                        "content": "\n".join([current_section, *current_text])
                    })
                    current_text = []
                current_section = text
            else:
                current_text.append(text)

        if current_text:
            content_blocks.append({
                "page_number": 1,
                "section_title": current_section,
                "content": "\n".join([current_section, *current_text])
            })

        return content_blocks if content_blocks else [{
            "page_number": 1,
            "section_title": "Full Document",
            "content": "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        }]

    @staticmethod
    def _parse_txt(file_path: str) -> List[Dict[str, Any]]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return [{
            "page_number": 1,
            "section_title": "Plain Text Document",
            "content": content.strip()
        }]

    @staticmethod
    def _parse_xlsx(file_path: str) -> List[Dict[str, Any]]:
        """One entry per non-empty sheet, numbered in workbook order."""
        workbook = load_workbook(file_path, read_only=True, data_only=True)
        pages = []
        try:
            for number, sheet in enumerate(workbook.worksheets, start=1):
                rows = []
                for row in sheet.iter_rows(values_only=True):
                    cells = [str(cell) for cell in row if cell is not None]
                    if cells:
                        rows.append(" | ".join(cells))
                if rows:
                    pages.append({
                        "page_number": number,
                        "section_title": sheet.title,
                        "content": "\n".join(rows)
                    })
        finally:
            workbook.close()
        return pages

    @staticmethod
    def _parse_image(file_path: str) -> List[Dict[str, Any]]:
        with Image.open(file_path) as img:
            text = OCRService.extract_text(img)
        return [{
            "page_number": 1,
            "section_title": "Image Text (OCR)",
            "content": text
        }]
