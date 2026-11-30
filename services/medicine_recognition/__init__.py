"""Medicine Recognition & Clinical Ontology Package.

Groups the multi-tier medicine recognition, canonical drug normalization,
synonym bridging, and self-healing AI fallback features into a unified domain module.
"""

from __future__ import annotations
from typing import Any, Dict, Optional

from services.medicine_recognition.domain import (
    MatchStatus,
    MatchCandidate,
    MatchResult,
    CanonicalMedicine,
    ParsedMedication,
)
from services.medicine_recognition.normalizer import ClinicalNormalizer
from services.medicine_recognition.synonyms import SynonymBridge
from services.medicine_recognition.repository import MedicineCatalogRepository
from services.medicine_recognition.matcher_service import (
    MedicineMatcherService,
    default_matcher_service,
)
from services.medicine_recognition.ai_fallback_service import (
    AIMedicineFallbackService,
    default_ai_fallback_service,
)


def predict_medicine_fallback(
    raw_name: str,
    extracted_dosage: Optional[str] = None,
    extracted_form: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Predict canonical drug from raw extracted prescription token via AI."""
    return default_ai_fallback_service.predict_medicine_fallback(
        raw_name=raw_name,
        extracted_dosage=extracted_dosage,
        extracted_form=extracted_form,
    )


def resolve_unresolved_prescription_medicines(
    prescription_id: int,
    dispensary_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Auto-resolve all unresolved medicines for a prescription before dispensary routing."""
    return default_ai_fallback_service.resolve_unresolved_prescription_medicines(
        prescription_id=prescription_id,
        dispensary_id=dispensary_id,
    )


__all__ = [
    # Domain models
    "MatchStatus",
    "MatchCandidate",
    "MatchResult",
    "CanonicalMedicine",
    "ParsedMedication",
    # Normalization & Synonyms
    "ClinicalNormalizer",
    "SynonymBridge",
    "MedicineCatalogRepository",
    # Matcher Service
    "MedicineMatcherService",
    "default_matcher_service",
    # AI Fallback & Generalization
    "AIMedicineFallbackService",
    "default_ai_fallback_service",
    # Facade shortcuts
    "predict_medicine_fallback",
    "resolve_unresolved_prescription_medicines",
]

