"""Isolated RxRank V5 testing API router (does not alter main prescription workflows)."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Literal, Optional

import psycopg2.extras
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app import gemini as gemini_service
from database.db import get_conn
from services.rxrank_v5 import CatalogMode, default_rxrank_v5_service

router = APIRouter(prefix="/api/rxrank-v5", tags=["rxrank-v5-lab"])

_ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}
_MAX_IMAGE_BYTES = 20 * 1024 * 1024


def _is_valid_image_bytes(data: bytes) -> bool:
    """Verify magic bytes for common prescription image formats."""
    if len(data) < 12:
        return False
    if data[:3] == b"\xff\xd8\xff":
        return True
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    if b"ftyp" in data[4:20]:
        return True
    return False

_CURATED_OCR_BENCHMARKS: List[Dict[str, Any]] = [
    {"raw_query": "Doxolin 400 mg", "actual": "Doxolin 400 (Doxofylline 400mg Tablet)", "source_rx": "Chest Clinic"},
    {"raw_query": "Indocls 100 mg", "actual": "Indocap 100 / Indoclo 100 (Indomethacin 100mg)", "source_rx": "Chest Clinic"},
    {"raw_query": "Budotone N cup to miel 400 mcg inhaler", "actual": "Buditone N 400mcg (Budesonide 400mcg)", "source_rx": "Chest Clinic"},
    {"raw_query": "Stous clos", "actual": "Stonclos (Montelukast 10mg + Levocetirizine 5mg)", "source_rx": "Chest Clinic"},
    {"raw_query": "Cap Radyle D", "actual": "Radyle-D (Rabeprazole 20mg + Domperidone 30mg)", "source_rx": "Chest Clinic"},
    {"raw_query": "Pollyton", "actual": "Polluton (Acebrophylline 100mg Tablet)", "source_rx": "Chest Clinic"},
    {"raw_query": "Tab. pan top 40mg", "actual": "Pantop 40 (Pantoprazole 40mg Tablet)", "source_rx": "Medical College"},
    {"raw_query": "Pan rup 40 mg", "actual": "Pantop 40 (Pantoprazole 40mg Tablet)", "source_rx": "Medical College"},
    {"raw_query": "Amoxyclew 625 mg", "actual": "Amoxyclav 625 (Amoxicillin 500mg + Clavulanate 125mg)", "source_rx": "Medical College"},
    {"raw_query": "Tab. Amoxyclav 625 mg", "actual": "Amoxyclav 625 (Amoxicillin 500mg + Clavulanate 125mg)", "source_rx": "Medical College"},
    {"raw_query": "Tab. Ondansetron 4mg", "actual": "Ondansetron 4mg Tablet", "source_rx": "Medical College"},
    {"raw_query": "Tab. PCM 650mg", "actual": "Paracetamol / Acetaminophen 650mg Tablet", "source_rx": "Medical College"},
    {"raw_query": "Tab. Calceit + D3", "actual": "Calcitriol + Vitamin D3 Tablet", "source_rx": "Medical College"},
    {"raw_query": "Syp. ambroxol", "actual": "Ambroxol Oral Syrup", "source_rx": "Medical College"},
    {"raw_query": "AzithraI 5O0 mg tab", "actual": "Azithromycin 500mg Tablet (OCR L/0 noise)", "source_rx": "Synthetic OCR"},
    {"raw_query": "Moxystat 500 mg oral capsule", "actual": "Moxystat 500mg Capsule", "source_rx": "V5 Dashboard"},
]


class RxRankPredictRequest(BaseModel):
    raw_query: str = Field(..., min_length=1, max_length=250)
    catalog_mode: CatalogMode = "combined"
    override_name: Optional[str] = Field(None, max_length=120)
    top_families: int = Field(10, ge=2, le=50)
    hide_conflicts: bool = True
    margin_threshold: float = Field(0.05, ge=0.0, le=0.5)
    limit: int = Field(40, ge=1, le=100)
    resolve_bridge: bool = True
    compare_current_matcher: bool = True


class BatchQueryItem(BaseModel):
    raw_query: str = Field(..., min_length=1, max_length=250)
    override_name: Optional[str] = Field(None, max_length=120)
    actual: Optional[str] = Field(None, max_length=200)


class RxRankBatchRequest(BaseModel):
    queries: List[BatchQueryItem] = Field(..., min_length=1, max_length=50)
    catalog_mode: Literal["combined", "cdci", "postgres_rxnorm"] = "combined"
    top_families: int = Field(10, ge=2, le=50)
    hide_conflicts: bool = True
    compare_current_matcher: bool = True


@router.get("/status")
def get_rxrank_status() -> Dict[str, Any]:
    """Return V5 model metadata, validation benchmarks, and catalog index status."""
    return default_rxrank_v5_service.get_status()


@router.post("/predict")
def predict_candidates(body: RxRankPredictRequest) -> Dict[str, Any]:
    """Run unified retrieval, V5 scoring, and conservative PostgreSQL inventory bridging."""
    try:
        return default_rxrank_v5_service.predict(
            raw_query=body.raw_query,
            catalog_mode=body.catalog_mode,
            override_name=body.override_name,
            top_families=body.top_families,
            hide_conflicts=body.hide_conflicts,
            margin_threshold=body.margin_threshold,
            limit=body.limit,
            resolve_bridge=body.resolve_bridge,
            compare_current_matcher=body.compare_current_matcher,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RxRank V5 inference error: {exc}") from exc


@router.post("/predict-batch")
def predict_batch(body: RxRankBatchRequest) -> Dict[str, Any]:
    """Run batch evaluation over up to 50 raw OCR queries."""
    try:
        items = [q.model_dump() for q in body.queries]
        results = default_rxrank_v5_service.predict_batch(
            queries=items,
            catalog_mode=body.catalog_mode,
            top_families=body.top_families,
            hide_conflicts=body.hide_conflicts,
            compare_current_matcher=body.compare_current_matcher,
        )
        return {"catalog_mode": body.catalog_mode, "count": len(results), "results": results}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RxRank V5 batch error: {exc}") from exc


@router.get("/ocr-samples")
def get_ocr_samples() -> Dict[str, Any]:
    """Return de-identified historical OCR medication tokens + curated benchmark set."""
    db_samples: List[Dict[str, Any]] = []
    try:
        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT DISTINCT ON (pm.name, pm.dosage)
                           pm.name, pm.dosage, pm.match_status,
                           COALESCE(m.brand_name, m.generic_name) AS current_match_name,
                           m.medicine_id
                    FROM prescription_medicine pm
                    LEFT JOIN medicine m ON m.medicine_id = pm.medicine_id
                    WHERE pm.name IS NOT NULL AND TRIM(pm.name) <> ''
                    ORDER BY pm.name, pm.dosage, pm.prescription_medicine_id DESC
                    LIMIT 30
                    """
                )
                for r in cur.fetchall():
                    raw_combined = f"{r['name']} {r['dosage']}".strip() if r.get("dosage") else r["name"]
                    db_samples.append({
                        "raw_query": raw_combined,
                        "name": r["name"],
                        "dosage": r.get("dosage"),
                        "current_match_status": r.get("match_status"),
                        "current_match_name": r.get("current_match_name"),
                        "current_medicine_id": r.get("medicine_id"),
                    })
    except Exception:
        db_samples = []

    return {
        "curated": _CURATED_OCR_BENCHMARKS,
        "db_recent": db_samples,
    }


@router.post("/ocr-predict")
async def ocr_and_predict(
    file: UploadFile = File(...),
    catalog_mode: CatalogMode = Form("combined"),
    top_families: int = Form(10, ge=2, le=50),
    hide_conflicts: bool = Form(True),
    margin_threshold: float = Form(0.05, ge=0.0, le=0.5),
    resolve_bridge: bool = Form(True),
    compare_current_matcher: bool = Form(True),
) -> Dict[str, Any]:
    """Run stateless Gemini Vision OCR on an uploaded image and rank every drug with RxRank V5."""
    content_type = (file.content_type or "image/jpeg").lower()
    if content_type not in _ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {content_type}")

    image_bytes = await file.read()
    if len(image_bytes) > _MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 20 MB upload limit.")
    if not _is_valid_image_bytes(image_bytes):
        raise HTTPException(status_code=400, detail="File header does not match a valid image format.")

    t_ocr = time.perf_counter()
    extracted = await run_in_threadpool(gemini_service.extract_prescription_data, image_bytes, content_type)
    ocr_ms = round((time.perf_counter() - t_ocr) * 1000, 1)

    if extracted.get("error"):
        raise HTTPException(status_code=502, detail=f"Gemini OCR failed: {extracted['error']}")

    try:
        ranked = await run_in_threadpool(
            default_rxrank_v5_service.predict_from_ocr_extracted,
            extracted=extracted,
            catalog_mode=catalog_mode,
            top_families=top_families,
            hide_conflicts=hide_conflicts,
            margin_threshold=margin_threshold,
            resolve_bridge=resolve_bridge,
            compare_current_matcher=compare_current_matcher,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return {
        "filename": file.filename,
        "ocr_ms": ocr_ms,
        **ranked,
    }
