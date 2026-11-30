"""Domain models for the isolated RxRank V5 retrieval and inventory bridge pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

CatalogSource = Literal["cdci", "postgres_rxnorm"]
CatalogMode = Literal["combined", "cdci", "postgres_rxnorm"]
EvidenceStatus = Literal["MATCH", "CONFLICT", "UNKNOWN"]
BridgeStatus = Literal[
    "direct",
    "bridged",
    "unbridged_no_salt",
    "unbridged_missing_catalog",
    "unbridged_strength_or_form_mismatch",
    "not_attempted",
]


@dataclass(frozen=True)
class CatalogEntry:
    """Canonical in-memory representation emitted by all catalog adapters."""

    source: CatalogSource
    source_id: str
    postgres_medicine_id: Optional[int]
    rxcui: Optional[str]
    brand_name: str
    product_name: str
    product_key: str
    generic_name: str
    strength_key: Optional[str]
    strength_display: Optional[str]
    form_key: Optional[str]
    form_display: Optional[str]
    is_branded: bool


@dataclass(frozen=True)
class BridgeResolution:
    """Outcome of resolving a ranked candidate to a PostgreSQL `medicine_id`."""

    status: BridgeStatus
    medicine_id: Optional[int] = None
    matched_brand_name: Optional[str] = None
    matched_generic_name: Optional[str] = None
    matched_strength: Optional[str] = None
    matched_form: Optional[str] = None
    rxcui: Optional[str] = None
    stocked_dispensaries: int = 0
    total_available_units: int = 0
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "medicine_id": self.medicine_id,
            "matched_brand_name": self.matched_brand_name,
            "matched_generic_name": self.matched_generic_name,
            "matched_strength": self.matched_strength,
            "matched_form": self.matched_form,
            "rxcui": self.rxcui,
            "stocked_dispensaries": self.stocked_dispensaries,
            "total_available_units": self.total_available_units,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class RankedCandidate:
    """Single scored medicine candidate returned by the V5 reranker."""

    rank: int
    entry: CatalogEntry
    ml_score: float
    name_similarity: float
    full_name_similarity: float
    strength_status: EvidenceStatus
    form_status: EvidenceStatus
    is_conflict: bool
    bridge: Optional[BridgeResolution] = None

    def with_bridge(self, bridge: BridgeResolution) -> "RankedCandidate":
        return RankedCandidate(
            rank=self.rank,
            entry=self.entry,
            ml_score=self.ml_score,
            name_similarity=self.name_similarity,
            full_name_similarity=self.full_name_similarity,
            strength_status=self.strength_status,
            form_status=self.form_status,
            is_conflict=self.is_conflict,
            bridge=bridge,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rank": self.rank,
            "source": self.entry.source,
            "source_id": self.entry.source_id,
            "postgres_medicine_id": self.entry.postgres_medicine_id,
            "brand_name": self.entry.brand_name,
            "product_name": self.entry.product_name,
            "product_key": self.entry.product_key,
            "generic_name": self.entry.generic_name,
            "strength_mg": self.entry.strength_key,
            "strength_display": self.entry.strength_display,
            "form": self.entry.form_key,
            "form_display": self.entry.form_display,
            "is_branded": self.entry.is_branded,
            "ml_score": round(self.ml_score, 6),
            "name_similarity": round(self.name_similarity, 6),
            "full_name_similarity": round(self.full_name_similarity, 6),
            "strength_status": self.strength_status,
            "form_status": self.form_status,
            "is_conflict": self.is_conflict,
            "bridge": self.bridge.to_dict() if self.bridge else None,
        }


@dataclass
class RetrievalResult:
    """Complete output from UnifiedRxRankRetriever before/after optional inventory bridging."""

    raw_query: str
    search_name: str
    auto_extracted_name: str
    observed_strength_mg: Optional[str]
    observed_form: Optional[str]
    sources_searched: List[CatalogSource]
    total_families_indexed: int
    total_candidates_retrieved: int
    compatible_candidates_count: int
    status_hint: str
    status_message: str
    rival_gap: Optional[float]
    inference_ms: float
    leading_products: List[RankedCandidate] = field(default_factory=list)
    candidates: List[RankedCandidate] = field(default_factory=list)
    all_candidates_debug: List[RankedCandidate] = field(default_factory=list)
