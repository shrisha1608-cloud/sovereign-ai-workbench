"""Phase 1: uploads are really parsed and indexed, or really reported as failed."""
import io
import json
import os
import shutil
import subprocess
import sys
import uuid
import zipfile

import pymupdf
import pytest
from docx import Document as DocxDocument
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings
from conftest import wait_for_indexing
from app.database.models import Document, DocumentChunk
from app.database.session import SessionLocal
needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")


@pytest.fixture()
def headers(make_user):
    return make_user().headers


@pytest.fixture()
def upload(client):
    def do(headers, name, data, mime="application/octet-stream"):
        res = client.post("/api/documents/upload", headers=headers, files={"file": (name, data, mime)})
        return wait_for_indexing(client, headers, res)
    return do


def text_image(text="PUMP PRESSURE 2150"):
    img = Image.new("RGB", (1000, 220), "white")
    ImageDraw.Draw(img).text((40, 70), text, fill="black", font=ImageFont.load_default(size=64))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def pdf_bytes(text="Rated bearing temperature is 85 C."):
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), text)
    return doc.tobytes()


def scanned_pdf_bytes():
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "Typed cover page.")
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 550, 160), stream=text_image())
    return doc.tobytes()


def docx_bytes():
    doc = DocxDocument()
    doc.add_heading("Lubrication", 1)
    doc.add_paragraph("Use ISO VG 320 oil.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def xlsx_bytes():
    wb = Workbook()
    wb.active.title = "Limits"
    wb.active.append(["parameter", "limit"])
    wb.active.append(["vibration", 6.5])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.mark.parametrize("name,make,expected", [
    ("manual.pdf", pdf_bytes, "85 C"),
    ("lube.docx", docx_bytes, "ISO VG 320"),
    ("limits.xlsx", xlsx_bytes, "6.5"),
    ("notes.txt", lambda: b"Shaft alignment checked.", "Shaft alignment"),
    ("nul.txt", lambda: b"Before\x00After", "BeforeAfter"),  # PostgreSQL rejects NUL bytes
    ("sensor.csv", lambda: b"t,temp\n1,71.5\n2,72.0\n", "71.5"),
    pytest.param("plate.png", text_image, "2150", marks=needs_tesseract),
    pytest.param("scan.pdf", scanned_pdf_bytes, "2150", marks=needs_tesseract),
])
def test_upload_is_indexed_with_the_files_own_text(headers, name, make, expected, client, upload):
    res = upload(headers, name, make())
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "INDEXED"
    assert body["chunk_count"] > 0

    chunks = client.get(f"/api/documents/{body['id']}/chunks", headers=headers).json()
    assert len(chunks) == body["chunk_count"]
    assert expected in " ".join(c["content"] for c in chunks)


def test_scanned_page_keeps_its_page_number(headers, client, upload):
    if shutil.which("tesseract") is None:
        pytest.skip("tesseract is not installed")
    doc_id = upload(headers, "scan2.pdf", scanned_pdf_bytes()).json()["id"]
    chunks = client.get(f"/api/documents/{doc_id}/chunks", headers=headers).json()
    assert [c["page_number"] for c in chunks if "2150" in c["content"]] == [2]


def test_uploaded_chunks_reach_the_search_index(headers, upload):
    from app.rag.vector_store import vector_store

    body = upload(headers, "indexed.txt", b"Relief valve opens at 40 bar.").json()
    assert vector_store.count(body["id"]) == body["chunk_count"] > 0


def test_search_finds_a_unique_keyword(headers, client, upload):
    marker = f"zylotron{uuid.uuid4().hex[:8]}"
    doc_id = upload(headers, "search.txt", f"The {marker} valve opens at 40 bar.".encode()).json()["id"]
    res = client.get("/api/search", headers=headers, params={"q": marker})
    assert res.status_code == 200, res.text
    assert doc_id in [r["document_id"] for r in res.json()["results"]]


def assert_failed(res):
    detail = res.json()
    assert detail["status"] == "FAILED" and detail["error"]
    db = SessionLocal()
    try:
        doc = db.get(Document, detail["id"])
        assert doc.status == "FAILED"
        assert doc.chunk_count == 0
        assert db.query(DocumentChunk).filter_by(document_id=doc.id).count() == 0
    finally:
        db.close()
    return detail


def truncated_zip_document(make):
    """A real Office file whose main part is no longer valid XML."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(make())) as src, zipfile.ZipFile(out, "w") as dst:
        for item in src.namelist():
            dst.writestr(item, b"<broken" if item in ("word/document.xml", "xl/workbook.xml") else src.read(item))
    return out.getvalue()


@pytest.mark.parametrize("name,make", [
    ("broken.pdf", lambda: b"%PDF-1.7 this is not a real document"),
    ("broken.docx", lambda: truncated_zip_document(docx_bytes)),
    ("broken.xlsx", lambda: truncated_zip_document(xlsx_bytes)),
    ("broken.png", lambda: text_image()[:200]),
])
def test_corrupt_file_reports_failure(headers, upload, name, make):
    assert_failed(upload(headers, name, make()))


def test_file_without_text_reports_failure(headers, upload):
    doc = pymupdf.open()
    doc.new_page()
    detail = assert_failed(upload(headers, "blank.pdf", doc.tobytes()))
    assert "no readable text" in detail["error"].lower()


def test_missing_ocr_is_an_error_not_invented_text(headers, monkeypatch, upload):
    import pytesseract

    def missing(*args, **kwargs):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_string", missing)
    assert_failed(upload(headers, "bearing.png", text_image()))


def test_index_failure_leaves_no_partial_document(headers, monkeypatch, upload):
    from app.rag.vector_store import vector_store

    def boom(*args):
        raise RuntimeError("secret internal path /srv/index")

    monkeypatch.setattr(vector_store, "add", boom)
    detail = assert_failed(upload(headers, "ok.txt", b"Good text"))
    assert "secret" not in json.dumps(detail)


def test_demo_seed_indexes_manual_even_if_the_pdf_already_exists(client, make_user, monkeypatch):
    """The repo ships the demo PDF, so a fresh database must still ingest it."""
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    admin = make_user("ADMIN").headers
    name = "Gas_Turbine_MACHINE-001_Maintenance_Manual.pdf"
    assert client.post("/api/demo/seed", headers=admin).status_code == 200
    db = SessionLocal()
    try:
        for doc in db.query(Document).filter_by(filename=name):
            db.delete(doc)
        db.commit()
        assert client.post("/api/demo/seed", headers=admin).status_code == 200
        doc = db.query(Document).filter_by(filename=name).one()
        assert doc.status == "INDEXED" and doc.chunk_count > 0
    finally:
        db.close()


def test_ingestion_makes_no_outbound_network_calls(tmp_path):
    """Run in a fresh process, as the server does, and record every host it looks up."""
    script = """
import socket
hosts = []
real = socket.getaddrinfo
def spy(host, *args, **kwargs):
    hosts.append(host)
    raise OSError("network blocked by test")
socket.getaddrinfo = spy
from app.services.embedding_service import EmbeddingService
EmbeddingService.embed_text("Bearing temperature")
from app.rag.vector_store import vector_store
vector_store.count()
print("HOSTS", hosts)
"""
    env = {**os.environ, "HF_HOME": str(tmp_path), "QDRANT_URL": "", "QDRANT_PATH": str(tmp_path / "qdrant")}
    for name in ("HF_HUB_OFFLINE", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(name, None)
    out = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=120)
    assert "HOSTS []" in out.stdout, out.stdout + out.stderr[-1500:]
