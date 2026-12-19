"""Document scanning. REAL tests (``real_ai``) run Tesseract on synthetic documents rendered
at test time (tests/fixtures/documents.py); validation tests need no OCR engine."""
import pytest
from fastapi.testclient import TestClient

from backend.app.services.ocr.document_reader import DocumentReader

# The synthetic documents are rendered with Pillow, part of the optional intake packages
# (setup_intake.bat). Without them the module is skipped instead of failing collection.
pytest.importorskip("PIL", reason="optional intake packages not installed (setup_intake.bat)")
from tests.fixtures import documents

READER = DocumentReader()
needs_ocr = pytest.mark.skipif(not READER.status()["available"], reason="Tesseract OCR unavailable")


def scan(client, data, name="doc.png", consent="true", language="eng"):
    return client.post("/api/ocr/scan", files={"document": (name, data, "application/octet-stream")},
                       data={"consent": consent, "language": language})


def fields(body):
    return {row["field"]: row for row in body["analysis"]["fields"]}


def test_rejects_wrong_type_by_signature_even_with_image_name(app, client):
    response = scan(client, b"MZ\x90\x00 executable pretending to be an image", name="photo.jpg")
    assert response.status_code == 422 and "JPG, PNG or PDF" in response.json()["message"]


def test_rejects_oversized_and_needs_consent(app, client):
    assert scan(client, b"\x89PNG\r\n\x1a\n" + b"\0" * (10 * 1024 * 1024 + 5)).status_code == 413
    assert scan(client, documents.prescription_png(), consent="false").status_code == 422


def test_rejects_too_many_pdf_pages(app, client):
    response = scan(client, documents.many_page_pdf(6), name="long.pdf")
    assert response.status_code in (422, 503)
    if response.status_code == 422:
        assert "limit is 5" in response.json()["message"]


def test_observer_cannot_scan(app):
    from tests.conftest import login
    with TestClient(app) as observer:
        login(observer, "observer")
        assert scan(observer, documents.prescription_png()).status_code == 403


@needs_ocr
@pytest.mark.real_ai
def test_printed_prescription(app, client):
    body = scan(client, documents.prescription_png()).json()
    assert body["unreadable"] is False and body["pages"][0]["quality"]["mean_confidence"] > 0.75
    found = fields(body)
    assert found["age"]["value"] == "52" and found["gender"]["value"] == "male"
    assert "Hypertension" in found["conditions"]["value"] and "Diabetes" in found["conditions"]["value"]
    assert found["allergies"]["value"] == "Penicillin"
    # Everything from a document needs review.
    assert all(row["needs_review"] for row in body["analysis"]["fields"])
    assert body["analysis"]["document"]["document_date"] == "2025-03-12"


@needs_ocr
@pytest.mark.real_ai
def test_incorrect_medication_name_is_flagged_not_corrected(app, client):
    body = scan(client, documents.prescription_png()).json()
    medication = fields(body)["medications"]
    flagged = [o for o in medication["options"] if "Metformin" in o["value"]]
    assert flagged and flagged[0]["needs_review"]
    assert any("Read as 'metfornin'" in note for source in flagged[0]["sources"] for note in source["notes"])


@needs_ocr
@pytest.mark.real_ai
def test_historical_vitals_never_become_current(app, client):
    body = scan(client, documents.prescription_png()).json()
    assert not any(row["field"].startswith("vitals.") for row in body["analysis"]["fields"])
    historical = {item["field"]: item for item in body["analysis"]["historical"]}
    assert historical["vitals.systolic"]["value"] == 150 and historical["vitals.systolic"]["temporal"] == "historical"
    assert historical["vitals.systolic"]["document_date"] == "2025-03-12"


@needs_ocr
@pytest.mark.real_ai
def test_skewed_and_rotated_photos_are_corrected():
    skewed = READER.read(documents.skewed_jpeg())
    assert abs(skewed["pages"][0]["deskew_angle"]) > 1 and "Amlodipine" in skewed["text"]
    flipped = READER.read(documents.upside_down_png())
    assert flipped["pages"][0]["rotation"] == 180 and "Amlodipine" in flipped["text"]


@needs_ocr
@pytest.mark.real_ai
def test_blurred_document_marked_unreadable(app, client):
    body = scan(client, documents.blurred_png()).json()
    assert body["unreadable"] is True
    assert any("blurred" in w for w in body["warnings"])
    assert not body["analysis"]["fields"]  # nothing is guessed from an unreadable image


@needs_ocr
@pytest.mark.real_ai
def test_pdf_text_layer_and_scanned_pdf(app, client):
    digital = scan(client, documents.text_pdf(), name="summary.pdf").json()
    assert digital["pages"][0]["method"] == "text_layer"
    found = fields(digital)
    assert found["conditions"]["value"] == "Asthma" and "Salbutamol" in found["medications"]["value"]
    assert found["allergies"]["value"] == "No known allergies (reported)"
    assert {item["field"] for item in digital["analysis"]["historical"]} == {"vitals.spo2"}
    scanned = scan(client, documents.scanned_pdf(), name="scan.pdf").json()
    assert scanned["pages"][0]["method"] == "ocr" and "Amlodipine" in scanned["text"]


@needs_ocr
@pytest.mark.real_ai
@pytest.mark.parametrize("extension", ["jpg", "jpeg"])
def test_report_photo(client, extension):
    report = documents.render(["FICTIONAL MEDICAL REPORT", "Patient Name: Test Case   Age: 42",
                               "Date: 12/03/2025", "BP 150/96 mmHg   Pulse 88", "Allergies: Penicillin"])
    response = scan(client, documents.encode(report, "JPEG"), name="report." + extension)
    assert response.status_code == 200
    body = response.json()
    assert "Penicillin" in body["text"] and fields(body)["allergies"]["needs_review"]
    assert not any(field.startswith("vitals.") for field in fields(body))
    assert any(row["field"] == "vitals.systolic" for row in body["analysis"]["historical"])


def test_missing_executable(monkeypatch, client):
    monkeypatch.setenv("OPD_TESSERACT_CMD", "missing-demo-tesseract.exe")
    assert not client.get("/api/intake/capabilities").json()["ocr"]["available"]
    assert scan(client, documents.prescription_png()).status_code == 503


@needs_ocr
def test_large_pdf_rejected_before_rasterising(client):
    import pymupdf
    with pymupdf.open() as pdf:
        pdf.new_page(width=8000, height=8000)
        result = scan(client, pdf.tobytes(), name="large.pdf")
    assert result.status_code == 422
    assert "too large" in result.json()["message"]
