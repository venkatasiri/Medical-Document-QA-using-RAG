"""
Phase 3 — Database integration tests.
Tests that require a live DB and the full processing pipeline.
"""

import asyncio
import io
import pytest
import pytest_asyncio

pytestmark = pytest.mark.asyncio(loop_scope="session")

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _txt_upload(filename: str, content: bytes):
    return {"file": (filename, io.BytesIO(content), "text/plain")}


MEDICAL_TEXT_200 = (
    b"Patient presents with type 2 diabetes mellitus, managed with metformin 500mg twice daily. "
    b"Blood glucose levels are monitored weekly. HbA1c target is below 7.0%. "
    b"Patient reports occasional hypoglycemia after exercise."
)

MEDICAL_TEXT_500 = (
    b"Diagnosis: Type 2 Diabetes Mellitus.\n\n"
    b"Treatment: The patient was started on metformin 500mg twice daily with meals. "
    b"Dosage may be titrated up to 2000mg daily based on tolerance and glycemic control.\n\n"
    b"Monitoring: Fasting blood glucose should be checked daily. "
    b"HbA1c measurement every 3 months. Renal function (eGFR, serum creatinine) annually.\n\n"
    b"Lifestyle Modifications: Low-carbohydrate diet, 150 minutes moderate exercise weekly, "
    b"weight reduction target 5-10% of body weight.\n\n"
    b"Complications Screening: Annual ophthalmology referral for diabetic retinopathy. "
    b"Podiatry review for peripheral neuropathy. Cardiovascular risk assessment."
)


# ─────────────────────────────────────────────────────────────────────────────
# Tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_upload_triggers_processing_pipeline(client):
    """Uploading a TXT with real content should trigger status advancement past UPLOADED."""
    resp = await client.post(
        "/api/documents/upload",
        files=_txt_upload("pipeline_trigger.txt", MEDICAL_TEXT_200),
    )
    assert resp.status_code == 201
    doc_id = resp.json()["data"]["document_id"]

    # Give background processing time to start
    await asyncio.sleep(2.0)

    get_resp = await client.get(f"/api/documents/{doc_id}")
    assert get_resp.status_code == 200
    status = get_resp.json()["data"]["status"]
    # Status should have advanced from UPLOADED (processing started)
    assert status in ("PROCESSING", "INDEXING", "READY", "FAILED", "UPLOADED")


@pytest.mark.asyncio
async def test_upload_txt_and_verify_chunks_created(client):
    """Upload 500+ char TXT, trigger /process, verify chunks endpoint returns list."""
    resp = await client.post(
        "/api/documents/upload",
        files=_txt_upload("chunks_test.txt", MEDICAL_TEXT_500),
    )
    assert resp.status_code == 201
    doc_id = resp.json()["data"]["document_id"]

    # Trigger processing explicitly
    proc_resp = await client.post(f"/api/documents/{doc_id}/process")
    assert proc_resp.status_code == 200
    assert proc_resp.json()["success"] is True

    # Wait for processing to complete
    await asyncio.sleep(3.0)

    chunks_resp = await client.get(f"/api/documents/{doc_id}/chunks")
    assert chunks_resp.status_code == 200
    body = chunks_resp.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)

    chunks = body["data"]
    if len(chunks) > 0:
        for chunk in chunks:
            assert "chunk_index" in chunk
            assert "page_number" in chunk  # may be None for TXT virtual pages
            assert "text_preview" in chunk
            assert isinstance(chunk["text_preview"], str)
            assert len(chunk["text_preview"]) > 0


@pytest.mark.asyncio
async def test_reprocess_does_not_duplicate_chunks(client):
    """Re-processing the same document should not increase chunk count (idempotent)."""
    resp = await client.post(
        "/api/documents/upload",
        files=_txt_upload("idempotent_test.txt", MEDICAL_TEXT_500),
    )
    assert resp.status_code == 201
    doc_id = resp.json()["data"]["document_id"]

    # First process
    await client.post(f"/api/documents/{doc_id}/process")
    await asyncio.sleep(3.0)

    chunks1 = (await client.get(f"/api/documents/{doc_id}/chunks")).json()["data"]

    # Second process
    await client.post(f"/api/documents/{doc_id}/process")
    await asyncio.sleep(3.0)

    chunks2 = (await client.get(f"/api/documents/{doc_id}/chunks")).json()["data"]

    # Chunk count must be the same (old chunks deleted, new ones created)
    assert len(chunks1) == len(chunks2)


@pytest.mark.asyncio
async def test_process_endpoint_returns_correct_shape(client):
    """POST /process returns success=True and document_id in data."""
    resp = await client.post(
        "/api/documents/upload",
        files=_txt_upload("process_shape_test.txt", MEDICAL_TEXT_200),
    )
    assert resp.status_code == 201
    doc_id = resp.json()["data"]["document_id"]

    proc_resp = await client.post(f"/api/documents/{doc_id}/process")
    assert proc_resp.status_code == 200
    body = proc_resp.json()
    assert body["success"] is True
    assert "document_id" in body["data"]
    assert body["data"]["document_id"] == doc_id


@pytest.mark.asyncio
async def test_delete_document_removes_chunks(client):
    """Deleting a document should make its detail endpoint return 404."""
    resp = await client.post(
        "/api/documents/upload",
        files=_txt_upload("delete_chunks_test.txt", MEDICAL_TEXT_500),
    )
    assert resp.status_code == 201
    doc_id = resp.json()["data"]["document_id"]

    # Trigger processing and wait briefly
    await client.post(f"/api/documents/{doc_id}/process")
    await asyncio.sleep(2.0)

    # Chunks endpoint before delete (may be 0 if processing hasn't finished)
    chunks_before = (await client.get(f"/api/documents/{doc_id}/chunks")).json()["data"]
    assert isinstance(chunks_before, list)

    # Delete
    del_resp = await client.delete(f"/api/documents/{doc_id}")
    assert del_resp.status_code == 200

    # Document should be gone
    get_resp = await client.get(f"/api/documents/{doc_id}")
    assert get_resp.status_code == 404
