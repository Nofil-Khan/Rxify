"""High-level facade orchestrating Adapters, UnifiedRetriever, and ConservativeInventoryBridge."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from services.medicine_recognition import (
    ClinicalNormalizer,
    MatchResult,
    MatchStatus,
    MedicineCatalogRepository,
    SynonymBridge,
    default_matcher_service,
)
from services.rxrank_v5.adapters import CdciCatalogAdapter, PostgresCatalogAdapter
from services.rxrank_v5.domain import CatalogMode, CatalogSource, RankedCandidate
from services.rxrank_v5.inventory_bridge import ConservativeInventoryBridge
from services.rxrank_v5.normalizer import observed_form, observed_strength
from services.rxrank_v5.retriever import UnifiedRxRankRetriever

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_RXRANK_ROOT = _REPO_ROOT / "RxRank"
_MODEL_PATH = _RXRANK_ROOT / "Artifacts" / "rxrank_v5" / "models" / "rxrank_v5_baseline.joblib"
_METADATA_PATH = _RXRANK_ROOT / "Artifacts" / "rxrank_v5" / "models" / "rxrank_v5_baseline_metadata.json"
_CATALOG_PATH = _RXRANK_ROOT / "Artifacts" / "datasets" / "catalog.parquet"
_VAL_SUMMARY_PATH = _RXRANK_ROOT / "Artifacts" / "rxrank_v5" / "reports" / "validation_summary.json"
_VAL_SCENARIO_PATH = _RXRANK_ROOT / "Artifacts" / "rxrank_v5" / "reports" / "validation_by_scenario.csv"

_MODE_TO_SOURCES: Dict[CatalogMode, Tuple[CatalogSource, ...]] = {
    "combined": ("cdci", "postgres_rxnorm"),
    "cdci": ("cdci",),
    "postgres_rxnorm": ("postgres_rxnorm",),
}


class RxRankV5Service:
    """Orchestrates isolated RxRank V5 testing without touching production pipelines."""

    def __init__(
        self,
        retriever: Optional[UnifiedRxRankRetriever] = None,
        bridge: Optional[ConservativeInventoryBridge] = None,
    ):
        self._retriever = retriever or UnifiedRxRankRetriever(
            model_path=_MODEL_PATH,
            adapters={
                "cdci": CdciCatalogAdapter(_CATALOG_PATH),
                "postgres_rxnorm": PostgresCatalogAdapter(),
            },
        )
        self._bridge = bridge or ConservativeInventoryBridge()

    def get_status(self) -> Dict[str, Any]:
        """Return model metadata, validation benchmarks, and runtime load status."""
        metadata = json.loads(_METADATA_PATH.read_text(encoding="utf-8")) if _METADATA_PATH.is_file() else {}
        val_summary = json.loads(_VAL_SUMMARY_PATH.read_text(encoding="utf-8")) if _VAL_SUMMARY_PATH.is_file() else {}

        scenarios: List[Dict[str, Any]] = []
        if _VAL_SCENARIO_PATH.is_file():
            with _VAL_SCENARIO_PATH.open("r", encoding="utf-8") as fh:
                scenarios = list(csv.DictReader(fh))

        return {
            "model_available": _MODEL_PATH.is_file(),
            "cdci_catalog_available": _CATALOG_PATH.is_file(),
            "is_loaded": self._retriever.is_loaded,
            "loaded_sources": self._retriever.get_source_counts(),
            "metadata": metadata,
            "validation_summary": val_summary,
            "validation_by_scenario": scenarios,
        }

    def predict(
        self,
        raw_query: str,
        catalog_mode: CatalogMode = "combined",
        override_name: Optional[str] = None,
        top_families: int = 10,
        hide_conflicts: bool = True,
        margin_threshold: float = 0.05,
        limit: int = 40,
        resolve_bridge: bool = True,
        compare_current_matcher: bool = True,
    ) -> Dict[str, Any]:
        """Search selected catalog(s), score via unchanged V5, and optionally bridge top hits."""
        sources: Sequence[CatalogSource] = _MODE_TO_SOURCES.get(catalog_mode, ("cdci", "postgres_rxnorm"))
        result = self._retriever.search_and_rank(
            raw_query=raw_query,
            sources=sources,
            override_name=override_name,
            top_families=top_families,
            hide_conflicts=hide_conflicts,
            margin_threshold=margin_threshold,
            limit=limit,
        )

        # Component 3 runs independently post-ranking and only on displayed rows & leaders
        candidates = self._attach_bridges(result.candidates, resolve_bridge)
        leading = self._attach_bridges(result.leading_products, resolve_bridge)
        debug_all = self._attach_bridges(result.all_candidates_debug, resolve_bridge=False)

        baseline_match: Optional[Dict[str, Any]] = None
        if compare_current_matcher and raw_query.strip():
            baseline_match = self._resolve_current_tiers_read_only(raw_query.strip())

        return {
            "raw_query": result.raw_query,
            "catalog_mode": catalog_mode,
            "search_name": result.search_name,
            "auto_extracted_name": result.auto_extracted_name,
            "observed_strength_mg": result.observed_strength_mg,
            "observed_form": result.observed_form,
            "sources_searched": result.sources_searched,
            "total_families_indexed": result.total_families_indexed,
            "total_candidates_retrieved": result.total_candidates_retrieved,
            "compatible_candidates_count": result.compatible_candidates_count,
            "status_hint": result.status_hint,
            "status_message": result.status_message,
            "rival_gap": result.rival_gap,
            "inference_ms": result.inference_ms,
            "leading_products": [c.to_dict() for c in leading],
            "candidates": [c.to_dict() for c in candidates],
            "all_candidates_debug": [c.to_dict() for c in debug_all],
            "current_matcher_comparison": baseline_match,
        }

    def predict_batch(
        self,
        queries: List[Dict[str, Any]],
        catalog_mode: CatalogMode = "combined",
        top_families: int = 10,
        hide_conflicts: bool = True,
        compare_current_matcher: bool = True,
    ) -> List[Dict[str, Any]]:
        """Score a batch of OCR medication strings for side-by-side testing."""
        results: List[Dict[str, Any]] = []
        for item in queries:
            raw_query = (item.get("raw_query") or item.get("raw_name") or "").strip()
            override_name = item.get("override_name")
            if not raw_query:
                continue
            res = self.predict(
                raw_query=raw_query,
                catalog_mode=catalog_mode,
                override_name=override_name,
                top_families=top_families,
                hide_conflicts=hide_conflicts,
                limit=5,
                resolve_bridge=True,
                compare_current_matcher=compare_current_matcher,
            )
            results.append({
                "input": item,
                "top1": res["candidates"][0] if res["candidates"] else None,
                "search_name": res["search_name"],
                "observed_strength_mg": res["observed_strength_mg"],
                "observed_form": res["observed_form"],
                "status_hint": res["status_hint"],
                "rival_gap": res["rival_gap"],
                "inference_ms": res["inference_ms"],
                "current_matcher_comparison": res["current_matcher_comparison"],
            })
        return results

    def predict_from_ocr_extracted(
        self,
        extracted: Dict[str, Any],
        catalog_mode: CatalogMode = "combined",
        top_families: int = 10,
        hide_conflicts: bool = True,
        margin_threshold: float = 0.05,
        resolve_bridge: bool = True,
        compare_current_matcher: bool = True,
    ) -> Dict[str, Any]:
        """Run RxRank V5 prediction on every medication extracted from Gemini Vision OCR."""
        t0 = time.perf_counter()
        raw_meds = extracted.get("medications") or []
        scored_meds: List[Dict[str, Any]] = []

        for med in raw_meds:
            raw_name = (med.get("raw_name") or med.get("name") or "").strip()
            if not raw_name:
                continue
            composed_query = self._compose_ocr_query(med)
            res = self.predict(
                raw_query=composed_query,
                catalog_mode=catalog_mode,
                override_name=None,
                top_families=top_families,
                hide_conflicts=hide_conflicts,
                margin_threshold=margin_threshold,
                limit=5,
                resolve_bridge=resolve_bridge,
                compare_current_matcher=compare_current_matcher,
            )
            scored_meds.append({
                "raw_name": raw_name,
                "normalised_name": med.get("normalised_name"),
                "dosage": med.get("dosage"),
                "form": med.get("form"),
                "frequency": med.get("frequency"),
                "frequency_raw": med.get("frequency_raw"),
                "duration": med.get("duration"),
                "instructions": med.get("instructions"),
                "extraction_confidence": med.get("extraction_confidence"),
                "composed_query": composed_query,
                "search_name": res["search_name"],
                "observed_strength_mg": res["observed_strength_mg"],
                "observed_form": res["observed_form"],
                "status_hint": res["status_hint"],
                "status_message": res["status_message"],
                "rival_gap": res["rival_gap"],
                "inference_ms": res["inference_ms"],
                "leading_products": res["leading_products"],
                "top_candidates": res["candidates"],
                "current_matcher_comparison": res["current_matcher_comparison"],
            })

        return {
            "doctor_name": extracted.get("doctor_name"),
            "clinic_name": extracted.get("clinic_name"),
            "diagnosis": extracted.get("diagnosis"),
            "issue_date": extracted.get("issue_date"),
            "notes": extracted.get("notes"),
            "catalog_mode": catalog_mode,
            "medication_count": len(scored_meds),
            "ranking_total_ms": round((time.perf_counter() - t0) * 1000, 2),
            "medications": scored_meds,
        }

    @staticmethod
    def _compose_ocr_query(med: Dict[str, Any]) -> str:
        """Build a clean V5 input string preserving raw_name plus Gemini's extracted dose/form."""
        raw_name = re.sub(r"\s+", " ", (med.get("raw_name") or med.get("name") or "").strip())
        if not raw_name:
            return ""
        parts: List[str] = [raw_name]

        dosage = (med.get("dosage") or "").strip()
        if dosage and observed_strength(raw_name) is None:
            dose_nums = re.findall(r"\d+(?:\.\d+)?", dosage)
            unit_m = re.search(r"(micrograms?|mcg|µg|μg|mg|g)\b", dosage, re.I)
            trailing_num = re.search(r"\b(\d+(?:\.\d+)?)$", raw_name)
            if trailing_num and dose_nums and trailing_num.group(1) == dose_nums[0] and unit_m:
                # e.g. raw_name='Indocls 100', dosage='100 mg' -> 'Indocls 100 mg'
                parts.append(unit_m.group(1).lower())
            elif not (dose_nums and all(n in raw_name for n in dose_nums)):
                parts.append(dosage)
            elif unit_m and unit_m.group(1).lower() not in raw_name.lower():
                parts.append(unit_m.group(1).lower())

        ext_form = (med.get("form") or "").strip()
        if ext_form and observed_form(" ".join(parts)) is None:
            parts.append(ext_form)

        return re.sub(r"\s+", " ", " ".join(parts)).strip()

    def _attach_bridges(
        self,
        candidates: Sequence[RankedCandidate],
        resolve_bridge: bool,
    ) -> List[RankedCandidate]:
        if not resolve_bridge:
            return list(candidates)
        return [c.with_bridge(self._bridge.resolve(c.entry)) for c in candidates]

    @staticmethod
    def _resolve_current_tiers_read_only(raw_name: str) -> Dict[str, Any]:
        """Run deterministic Tiers 0-4 read-only comparison without LLM calls or alias DB writes."""
        if ClinicalNormalizer.is_obviously_not_medicine(raw_name):
            return MatchResult(status=MatchStatus.NOT_A_MEDICINE, reason="Non-medicine input").to_dict()

        clean = ClinicalNormalizer.clean_name(raw_name)
        if not clean:
            return MatchResult(status=MatchStatus.UNRESOLVED, reason="Empty cleaned tokens").to_dict()

        target_strength = ClinicalNormalizer.extract_strength(raw_name)
        target_form = ClinicalNormalizer.extract_form(raw_name)
        repo = MedicineCatalogRepository()
        fallback: Optional[MatchResult] = None

        tiers = [
            (repo.lookup_aliases(raw_name.strip()) or repo.lookup_aliases(clean), 1.0, "alias_table"),
            (repo.lookup_exact(raw_name.strip()) or repo.lookup_exact(clean), 0.96, "exact_catalog"),
        ]
        synonym = SynonymBridge.resolve_synonym(clean)
        if synonym:
            tiers.append((repo.lookup_exact(synonym), 0.94, "synonym_bridge"))

        trgm = repo.lookup_trgm(clean, min_similarity=0.35, limit=8)
        if trgm:
            top_sim = float(trgm[0].get("sim", 0.0))
            if top_sim >= 0.45:
                pool = [r for r in trgm if float(r.get("sim", 0.0)) >= max(0.45, top_sim - 0.12)]
                tiers.append((pool, top_sim, "trgm_fuzzy"))

        for pool, conf, method in tiers:
            if not pool:
                continue
            res = default_matcher_service._resolve_pool(pool, clean, target_strength, target_form, conf, method)
            if res.is_matched:
                return res.to_dict()
            fallback = fallback or res

        if fallback:
            return fallback.to_dict()
        return MatchResult(status=MatchStatus.UNRESOLVED, reason="No deterministic match in Tiers 1-4").to_dict()


default_rxrank_v5_service = RxRankV5Service()
