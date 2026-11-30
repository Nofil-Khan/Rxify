"""Tests for the isolated RxRank V5 components: Adapters, Unified Retriever, Inventory Bridge, and API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from services.rxrank_v5 import default_rxrank_v5_service
from services.rxrank_v5.domain import CatalogEntry
from services.rxrank_v5.inventory_bridge import (
    ConservativeInventoryBridge,
    _parse_cdci_salts,
    _parse_pg_salts,
)
from services.rxrank_v5.normalizer import (
    compare_evidence,
    extract_product_name,
    observed_form,
    observed_strength,
)


def test_normalizer_parity_with_v5():
    assert extract_product_name("Tab. pan top 40mg") == "pan top"
    assert extract_product_name("AzithraI 5O0 mg tab") == "AzithraI"
    assert extract_product_name("Amoxyclav 500/125 mg") == "Amoxyclav"
    assert observed_strength("Sugistran l2.5 mg oral capsule") is None
    assert observed_strength("Budotone 400 mcg inhaler") == "0.4"
    assert observed_strength("Amoxyclav 500/125 mg") is None
    assert observed_strength("Amoxyclav 500 mg + 125 mg") is None
    assert observed_strength("Ofloxacin 3 mg/mL eye drops") is None
    assert observed_form("Tab. pan top 40mg") == "tablet"
    assert observed_form("Ofloxacin 3 mg/mL eye drops") == "eye_drops"
    assert compare_evidence("500", "500") == "MATCH"
    assert compare_evidence("250", "500") == "CONFLICT"
    assert compare_evidence(None, "500") == "UNKNOWN"


def test_cdci_and_pg_salt_parsing():
    cdci_salts = _parse_cdci_salts(
        "Levocetirizine dihydrochloride 5 mg and montelukast (as montelukast sodium) 10 mg oral tablet"
    )
    pg_salts = _parse_pg_salts("montelukast / levocetirizine", "10 MG / 5 MG")
    assert set(cdci_salts.keys()) == {"levocetirizine", "montelukast"}
    assert set(pg_salts.keys()) == {"levocetirizine", "montelukast"}
    assert cdci_salts["levocetirizine"].lower() == "5 mg"
    assert pg_salts["levocetirizine"].lower() == "5 mg"


def test_conservative_inventory_bridge_strict_support():
    bridge = ConservativeInventoryBridge()

    # 1. Exact single salt + strength + form -> BRIDGED
    good_acetaminophen = CatalogEntry(
        source="cdci",
        source_id="test_pcm_650",
        postgres_medicine_id=None,
        rxcui=None,
        brand_name="Dolo 650 mg oral tablet",
        product_name="Dolo",
        product_key="dolo",
        generic_name="Paracetamol 650 mg oral tablet",
        strength_key="650",
        strength_display="650 mg",
        form_key="tablet",
        form_display="Oral tablet",
        is_branded=True,
    )
    res_good = bridge.resolve(good_acetaminophen)
    assert res_good.status == "bridged"
    assert res_good.medicine_id is not None

    # 2. Combo salt swapped order + clavulanic acid synonym -> BRIDGED to Clavam 625 / Amox+Clav 500/125
    good_combo = CatalogEntry(
        source="cdci",
        source_id="test_combo_625",
        postgres_medicine_id=None,
        rxcui=None,
        brand_name="Amoxyclav 500 mg + 125 mg oral tablet",
        product_name="Amoxyclav",
        product_key="amoxyclav",
        generic_name="Amoxicillin 500 mg and clavulanic acid (as clavulanate potassium) 125 mg oral tablet",
        strength_key=None,
        strength_display=None,
        form_key="tablet",
        form_display="Oral tablet",
        is_branded=True,
    )
    res_combo = bridge.resolve(good_combo)
    assert res_combo.status == "bridged"
    assert res_combo.medicine_id is not None

    # 3. Unmatched dosage form or missing scalar evidence -> MUST refuse silently bridging
    missing_dose = CatalogEntry(
        source="cdci",
        source_id="test_unspec",
        postgres_medicine_id=None,
        rxcui=None,
        brand_name="UnknownDose oral tablet",
        product_name="UnknownDose",
        product_key="unknowndose",
        generic_name="Paracetamol oral tablet",
        strength_key=None,
        strength_display=None,
        form_key="tablet",
        form_display="Oral tablet",
        is_branded=True,
    )
    res_missing = bridge.resolve(missing_dose)
    assert res_missing.status == "unbridged_strength_or_form_mismatch"
    assert res_missing.medicine_id is None

    # 4. Non-existent salt -> unbridged_missing_catalog
    fake_salt = CatalogEntry(
        source="cdci",
        source_id="test_fake",
        postgres_medicine_id=None,
        rxcui=None,
        brand_name="FakeMed 100 mg oral tablet",
        product_name="FakeMed",
        product_key="fakemed",
        generic_name="Zzznotarealdrug 100 mg oral tablet",
        strength_key="100",
        strength_display="100 mg",
        form_key="tablet",
        form_display="Oral tablet",
        is_branded=True,
    )
    res_fake = bridge.resolve(fake_salt)
    assert res_fake.status == "unbridged_missing_catalog"
    assert res_fake.medicine_id is None


def test_unified_retriever_and_api_routes():
    client = TestClient(app)

    status_resp = client.get("/api/rxrank-v5/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["model_available"] is True
    assert status_data["cdci_catalog_available"] is True

    # Test Combined mode on real Gemini OCR typo query
    pred_resp = client.post(
        "/api/rxrank-v5/predict",
        json={
            "raw_query": "Tab. pan top 40mg",
            "catalog_mode": "combined",
            "top_families": 10,
            "hide_conflicts": True,
            "resolve_bridge": True,
            "compare_current_matcher": True,
        },
    )
    assert pred_resp.status_code == 200
    pred = pred_resp.json()
    assert pred["search_name"] == "pan top"
    assert pred["observed_strength_mg"] == "4E+1"
    assert pred["observed_form"] == "tablet"
    assert len(pred["candidates"]) > 0
    top1 = pred["candidates"][0]
    assert "pantop" in top1["product_name"].lower()
    assert top1["bridge"] is not None

    # Test Postgres-only adapter finds hyper-local seeded clinic brand
    pg_resp = client.post(
        "/api/rxrank-v5/predict",
        json={
            "raw_query": "Stous clos",
            "catalog_mode": "postgres_rxnorm",
            "top_families": 10,
            "hide_conflicts": True,
            "resolve_bridge": True,
        },
    )
    assert pg_resp.status_code == 200
    pg_pred = pg_resp.json()
    assert pg_pred["sources_searched"] == ["postgres_rxnorm"]
    assert len(pg_pred["candidates"]) > 0
    assert pg_pred["candidates"][0]["bridge"]["status"] == "direct"

    # Test batch endpoint and OCR samples
    batch_resp = client.post(
        "/api/rxrank-v5/predict-batch",
        json={
            "queries": [
                {"raw_query": "Doxolin 400 mg"},
                {"raw_query": "Tab. pan top 40mg"},
            ],
            "catalog_mode": "combined",
        },
    )
    assert batch_resp.status_code == 200
    assert batch_resp.json()["count"] == 2

    samples_resp = client.get("/api/rxrank-v5/ocr-samples")
    assert samples_resp.status_code == 200
    assert len(samples_resp.json()["curated"]) >= 10


def test_compose_ocr_query_and_ocr_predict_endpoint(monkeypatch):
    # Verify _compose_ocr_query cleanly appends units/forms without duplication
    assert default_rxrank_v5_service._compose_ocr_query({
        "raw_name": "Indocls 100", "dosage": "100 mg", "form": None
    }) == "Indocls 100 mg"
    assert default_rxrank_v5_service._compose_ocr_query({
        "raw_name": "Pan rup", "dosage": "40 mg", "form": "tablet"
    }) == "Pan rup 40 mg tablet"

    client = TestClient(app)

    # Reject disguised non-image payloads via magic bytes check
    bad_resp = client.post(
        "/api/rxrank-v5/ocr-predict",
        files={"file": ("bad.jpg", b"not-a-real-jpeg-file-content", "image/jpeg")},
    )
    assert bad_resp.status_code == 400

    # Mock Gemini extraction output on valid JPEG magic bytes header
    def fake_extract(image_bytes: bytes, mime_type: str):
        return {
            "doctor_name": "Dr. Anupam Thakur",
            "clinic_name": "Chest & T.B. Clinic",
            "diagnosis": "Hypertension",
            "issue_date": "2026-04-11",
            "notes": None,
            "medications": [
                {"raw_name": "Tab. pan top", "dosage": "40 mg", "form": "tablet", "frequency": "once daily", "extraction_confidence": "medium"},
                {"raw_name": "Doxolin 400", "dosage": "400 mg", "form": None, "frequency": "twice daily", "extraction_confidence": "high"},
            ],
        }

    from app import gemini as gemini_mod
    monkeypatch.setattr(gemini_mod, "extract_prescription_data", fake_extract)

    fake_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    ok_resp = client.post(
        "/api/rxrank-v5/ocr-predict",
        files={"file": ("rx.jpg", fake_jpeg, "image/jpeg")},
        data={"catalog_mode": "combined", "resolve_bridge": "true", "compare_current_matcher": "true"},
    )
    assert ok_resp.status_code == 200
    payload = ok_resp.json()
    assert payload["doctor_name"] == "Dr. Anupam Thakur"
    assert payload["medication_count"] == 2
    assert payload["medications"][0]["raw_name"] == "Tab. pan top"
    assert "pantop" in payload["medications"][0]["top_candidates"][0]["product_name"].lower()
    assert payload["medications"][0]["top_candidates"][0]["bridge"]["medicine_id"] == 314200
    assert payload["medications"][1]["top_candidates"][0]["bridge"]["status"] in {"direct", "bridged"}
