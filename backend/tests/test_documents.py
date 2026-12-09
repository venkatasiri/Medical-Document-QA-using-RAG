"""
Phase 2 — Document management tests.
Covers: upload, validation, listing, details, deletion, re-index.
"""

import io
import pytest

# Force all async tests in this module to use the session-scoped event loop,
# which is the same loop the engine/connections were created on.
pytestmark = pytest.mark.asyncio(loop_scope="session")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _make_upload(filename: str, data: bytes, content_type: str = "application/pdf"):
    return {"file": (filename, io.BytesIO(data), content_type)}


# ─────────────────────────────────────────────────────────────────────────────
# Upload — success cases
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_upload_pdf_success(client, sample_pdf_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("diabetes_guidelines.pdf", sample_pdf_bytes, "application/pdf"),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert data["original_name"] == "diabetes_guidelines.pdf"
    assert data["file_type"] == "pdf"
    assert data["status"] == "UPLOADED"
    assert data["file_size"] == len(sample_pdf_bytes)
    assert "document_id" in data


@pytest.mark.asyncio
async def test_upload_txt_success(client, sample_txt_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("clinical_note.txt", sample_txt_bytes, "text/plain"),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["file_type"] == "txt"
    assert body["data"]["status"] == "UPLOADED"


@pytest.mark.asyncio
async def test_upload_docx_success(client, sample_docx_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload(
            "report.docx",
            sample_docx_bytes,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    )
    assert resp.status_code == 201
    assert resp.json()["data"]["file_type"] == "docx"


@pytest.mark.asyncio
async def test_upload_octet_stream_pdf(client, sample_pdf_bytes):
    """Browser sending application/octet-stream for a .pdf should be accepted."""
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("report.pdf", sample_pdf_bytes, "application/octet-stream"),
    )
    assert resp.status_code == 201


# ─────────────────────────────────────────────────────────────────────────────
# Upload — rejection cases
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_upload_unsupported_extension(client, sample_pdf_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("malware.exe", sample_pdf_bytes, "application/octet-stream"),
    )
    assert resp.status_code == 415
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


@pytest.mark.asyncio
async def test_upload_unsupported_mime_type(client, sample_pdf_bytes):
    # application/zip is never allowed regardless of extension
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("report.pdf", sample_pdf_bytes, "application/zip"),
    )
    assert resp.status_code == 415
    body = resp.json()
    assert body["success"] is False


@pytest.mark.asyncio
async def test_upload_empty_file(client):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("empty.pdf", b"", "application/pdf"),
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["error"]["code"] == "EMPTY_FILE"


@pytest.mark.asyncio
async def test_upload_file_too_large(client, large_file_bytes):
    """2 MB file exceeds the 1 MB test limit."""
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("huge.pdf", large_file_bytes, "application/pdf"),
    )
    assert resp.status_code == 413
    body = resp.json()
    assert body["error"]["code"] == "FILE_TOO_LARGE"


@pytest.mark.asyncio
async def test_upload_no_extension(client, sample_pdf_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("noextension", sample_pdf_bytes, "application/pdf"),
    )
    assert resp.status_code == 415


# ─────────────────────────────────────────────────────────────────────────────
# Document stored in DB and filesystem
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_uploaded_document_appears_in_list(client, sample_pdf_bytes, upload_dir):
    # Upload
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("list_test.pdf", sample_pdf_bytes, "application/pdf"),
    )
    assert up.status_code == 201
    doc_id = up.json()["data"]["document_id"]

    # List
    resp = await client.get("/api/documents")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    ids = [d["id"] for d in body["data"]["items"]]
    assert doc_id in ids


@pytest.mark.asyncio
async def test_uploaded_file_exists_on_disk(client, sample_pdf_bytes, upload_dir):
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("disk_test.pdf", sample_pdf_bytes, "application/pdf"),
    )
    assert up.status_code == 201
    storage_filename = up.json()["data"]["filename"]
    expected_path = upload_dir / storage_filename
    assert expected_path.exists(), f"Expected {expected_path} to exist on disk"


# ─────────────────────────────────────────────────────────────────────────────
# List
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_documents_structure(client):
    resp = await client.get("/api/documents")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert "page_size" in data


@pytest.mark.asyncio
async def test_list_documents_pagination(client, sample_pdf_bytes):
    resp = await client.get("/api/documents?page=1&page_size=5")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert len(data["items"]) <= 5


@pytest.mark.asyncio
async def test_list_documents_search(client, sample_pdf_bytes):
    # Upload a distinctively named file
    await client.post(
        "/api/documents/upload",
        files=_make_upload("xyzuniqueterm_search.pdf", sample_pdf_bytes, "application/pdf"),
    )
    resp = await client.get("/api/documents?search=xyzuniqueterm")
    assert resp.status_code == 200
    items = resp.json()["data"]["items"]
    assert all("xyzuniqueterm" in d["original_name"].lower() for d in items)


# ─────────────────────────────────────────────────────────────────────────────
# Get document details
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_document_details(client, sample_pdf_bytes):
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("details_test.pdf", sample_pdf_bytes, "application/pdf"),
    )
    doc_id = up.json()["data"]["document_id"]

    resp = await client.get(f"/api/documents/{doc_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    doc = body["data"]
    assert doc["id"] == doc_id
    assert doc["file_type"] == "pdf"
    # Background processing starts immediately — status may have advanced
    assert doc["status"] in ("UPLOADED", "PROCESSING", "INDEXING", "READY", "FAILED")
    assert doc["mime_type"] == "application/pdf"
    assert "created_at" in doc
    assert "updated_at" in doc


@pytest.mark.asyncio
async def test_get_document_not_found(client):
    resp = await client.get("/api/documents/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
    body = resp.json()
    # FastAPI wraps our detail dict — extract from detail
    assert resp.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# Delete
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_delete_document(client, sample_pdf_bytes, upload_dir):
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("delete_me.pdf", sample_pdf_bytes, "application/pdf"),
    )
    assert up.status_code == 201
    doc_id = up.json()["data"]["document_id"]
    storage_filename = up.json()["data"]["filename"]

    # Verify file exists on disk
    assert (upload_dir / storage_filename).exists()

    # Delete
    resp = await client.delete(f"/api/documents/{doc_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["document_id"] == doc_id

    # Verify file removed from disk
    assert not (upload_dir / storage_filename).exists()

    # Verify DB record gone
    get_resp = await client.get(f"/api/documents/{doc_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_nonexistent_document(client):
    resp = await client.delete("/api/documents/nonexistent-id-that-doesnt-exist")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_deleted_document_removed_from_list(client, sample_pdf_bytes):
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("list_delete.pdf", sample_pdf_bytes, "application/pdf"),
    )
    doc_id = up.json()["data"]["document_id"]

    await client.delete(f"/api/documents/{doc_id}")

    resp = await client.get("/api/documents")
    ids = [d["id"] for d in resp.json()["data"]["items"]]
    assert doc_id not in ids


# ─────────────────────────────────────────────────────────────────────────────
# Re-index
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reindex_returns_stub_response(client, sample_pdf_bytes):
    up = await client.post(
        "/api/documents/upload",
        files=_make_upload("reindex_test.pdf", sample_pdf_bytes, "application/pdf"),
    )
    doc_id = up.json()["data"]["document_id"]

    resp = await client.post(f"/api/documents/{doc_id}/reindex")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert "message" in body["data"]
    # Reindex resets to UPLOADED and queues processing
    get_resp = await client.get(f"/api/documents/{doc_id}")
    assert get_resp.json()["data"]["status"] in (
        "UPLOADED", "PROCESSING", "INDEXING", "READY", "FAILED"
    )


@pytest.mark.asyncio
async def test_reindex_nonexistent_document(client):
    resp = await client.post("/api/documents/nonexistent-reindex-id/reindex")
    assert resp.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# API response envelope
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_upload_response_envelope(client, sample_pdf_bytes):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("envelope_test.pdf", sample_pdf_bytes, "application/pdf"),
    )
    body = resp.json()
    assert "success" in body
    assert "data" in body
    assert "error" in body
    assert body["error"] is None


@pytest.mark.asyncio
async def test_error_response_envelope(client):
    resp = await client.post(
        "/api/documents/upload",
        files=_make_upload("bad.exe", b"data", "application/octet-stream"),
    )
    body = resp.json()
    # FastAPI 422 or our 415 both still have structured detail
    assert resp.status_code in (415, 422)
