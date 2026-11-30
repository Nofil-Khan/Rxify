"""Unified retrieval & reranker over selected catalog sources using unchanged RxRank V5."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import joblib
import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from services.rxrank_v5.adapters import CatalogAdapter
from services.rxrank_v5.domain import (
    CatalogEntry,
    CatalogSource,
    RankedCandidate,
    RetrievalResult,
)
from services.rxrank_v5.normalizer import (
    V5_FEATURES,
    compare_evidence,
    extract_product_name,
    observed_form,
    observed_strength,
)

logger = logging.getLogger(__name__)


class UnifiedRxRankRetriever:
    """Retrieves candidates across selected CatalogAdapters and scores with unchanged V5."""

    def __init__(
        self,
        model_path: Path,
        adapters: Mapping[CatalogSource, CatalogAdapter],
    ):
        self._model_path = model_path
        self._adapters = dict(adapters)
        self._lock = threading.Lock()
        self._model: Any = None
        self._source_indexes: Dict[CatalogSource, Tuple[List[str], Dict[str, List[CatalogEntry]]]] = {}
        self._combined_index: Optional[Tuple[List[str], Dict[str, List[CatalogEntry]]]] = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None and bool(self._source_indexes)

    def get_source_counts(self) -> Dict[str, Dict[str, int]]:
        """Return entry and family counts for currently loaded sources."""
        counts: Dict[str, Dict[str, int]] = {}
        for src, (choices, fams) in self._source_indexes.items():
            counts[src] = {
                "families": len(choices),
                "entries": sum(len(v) for v in fams.values()),
            }
        return counts

    def ensure_loaded(self, sources: Sequence[CatalogSource]) -> None:
        """Lazily load model and requested catalog adapters in a thread-safe manner."""
        with self._lock:
            if self._model is None:
                if not self._model_path.is_file():
                    raise FileNotFoundError(f"RxRank V5 model not found: {self._model_path}")
                self._model = joblib.load(self._model_path)

            changed = False
            for src in sources:
                if src not in self._source_indexes:
                    adapter = self._adapters.get(src)
                    if adapter is None:
                        raise ValueError(f"Unsupported catalog source: {src}")
                    entries = adapter.load_entries()
                    fams: Dict[str, List[CatalogEntry]] = defaultdict(list)
                    for e in entries:
                        fams[e.product_key].append(e)
                    self._source_indexes[src] = (list(fams), dict(fams))
                    changed = True

            if changed:
                self._combined_index = None

    def refresh_source(self, source: CatalogSource) -> None:
        """Invalidate and reload a single catalog source index (e.g. Postgres after catalog edit)."""
        with self._lock:
            self._source_indexes.pop(source, None)
            self._combined_index = None

    def _get_index(self, sources: Sequence[CatalogSource]) -> Tuple[List[str], Dict[str, List[CatalogEntry]]]:
        unique = tuple(sorted(set(sources)))
        if len(unique) == 1:
            return self._source_indexes[unique[0]]

        if self._combined_index is None:
            merged: Dict[str, List[CatalogEntry]] = defaultdict(list)
            for src in unique:
                _, fams = self._source_indexes[src]
                for pk, items in fams.items():
                    merged[pk].extend(items)
            self._combined_index = (list(merged), dict(merged))
        return self._combined_index

    def search_and_rank(
        self,
        raw_query: str,
        sources: Sequence[CatalogSource] = ("cdci", "postgres_rxnorm"),
        override_name: Optional[str] = None,
        top_families: int = 10,
        hide_conflicts: bool = True,
        margin_threshold: float = 0.05,
        limit: int = 50,
    ) -> RetrievalResult:
        """Run unified retrieval and V5 LogisticRegression scoring."""
        t0 = time.perf_counter()
        valid_sources: List[CatalogSource] = [s for s in sources if s in self._adapters]
        if not valid_sources:
            raise ValueError("At least one valid catalog source must be selected.")

        self.ensure_loaded(valid_sources)
        choices, family_rows = self._get_index(valid_sources)

        clean_raw = (raw_query or "").strip()
        auto_name = extract_product_name(clean_raw) if clean_raw else ""
        search_name = (override_name or "").strip() or auto_name
        obs_strength = observed_strength(clean_raw) if clean_raw else None
        obs_form = observed_form(clean_raw) if clean_raw else None

        if not clean_raw or not search_name:
            return RetrievalResult(
                raw_query=clean_raw,
                search_name=search_name,
                auto_extracted_name=auto_name,
                observed_strength_mg=obs_strength,
                observed_form=obs_form,
                sources_searched=valid_sources,
                total_families_indexed=len(choices),
                total_candidates_retrieved=0,
                compatible_candidates_count=0,
                status_hint="empty_query",
                status_message="Enter a medicine query or a product-name override.",
                rival_gap=None,
                inference_ms=0.0,
            )

        matches = process.extract(search_name.casefold(), choices, scorer=fuzz.ratio, limit=top_families)
        raw_fold = clean_raw.casefold()

        entries: List[CatalogEntry] = []
        feat_rows: List[Dict[str, Any]] = []
        for product_key, fuzzy_score, _ in matches:
            name_sim = fuzzy_score / 100.0
            for cand in family_rows[product_key]:
                s_stat = compare_evidence(obs_strength, cand.strength_key)
                f_stat = compare_evidence(obs_form, cand.form_key)
                entries.append(cand)
                feat_rows.append({
                    "name_similarity": name_sim,
                    "full_name_similarity": fuzz.ratio(raw_fold, cand.brand_name.casefold()) / 100.0,
                    "strength_status": s_stat,
                    "form_status": f_stat,
                })

        if not entries:
            return RetrievalResult(
                raw_query=clean_raw,
                search_name=search_name,
                auto_extracted_name=auto_name,
                observed_strength_mg=obs_strength,
                observed_form=obs_form,
                sources_searched=valid_sources,
                total_families_indexed=len(choices),
                total_candidates_retrieved=0,
                compatible_candidates_count=0,
                status_hint="no_candidates",
                status_message="No candidate families retrieved.",
                rival_gap=None,
                inference_ms=round((time.perf_counter() - t0) * 1000, 2),
            )

        feat_df = pd.DataFrame(feat_rows, columns=list(V5_FEATURES))
        probs: np.ndarray = self._model.predict_proba(feat_df)[:, 1]

        paired: List[RankedCandidate] = []
        for entry, row_feat, prob in zip(entries, feat_rows, probs):
            is_conf = row_feat["strength_status"] == "CONFLICT" or row_feat["form_status"] == "CONFLICT"
            paired.append(
                RankedCandidate(
                    rank=0,
                    entry=entry,
                    ml_score=float(prob),
                    name_similarity=float(row_feat["name_similarity"]),
                    full_name_similarity=float(row_feat["full_name_similarity"]),
                    strength_status=row_feat["strength_status"],
                    form_status=row_feat["form_status"],
                    is_conflict=is_conf,
                )
            )

        # Deterministic rank order identical to V5_train / V5_dashboard (+ source tie-break)
        paired.sort(
            key=lambda c: (-c.ml_score, -c.name_similarity, -c.full_name_similarity, c.entry.source, c.entry.source_id)
        )
        ranked_all = [
            RankedCandidate(
                rank=idx,
                entry=c.entry,
                ml_score=c.ml_score,
                name_similarity=c.name_similarity,
                full_name_similarity=c.full_name_similarity,
                strength_status=c.strength_status,
                form_status=c.form_status,
                is_conflict=c.is_conflict,
            )
            for idx, c in enumerate(paired, start=1)
        ]

        compatible = [c for c in ranked_all if not c.is_conflict]
        display_pool = compatible if (hide_conflicts and compatible) else ranked_all

        # Compute product-family competition diagnostics matching V5_dashboard.py
        rivals = compatible if compatible else ranked_all
        leading_products = self._top_unique_products(rivals, max_items=5)
        rival_gap = (
            round(leading_products[0].ml_score - leading_products[1].ml_score, 6)
            if len(leading_products) > 1
            else None
        )
        status_hint, status_message = self._build_status_notice(
            obs_strength=obs_strength,
            obs_form=obs_form,
            hide_conflicts=hide_conflicts,
            compatible_count=len(compatible),
            leading_products=leading_products,
            rival_gap=rival_gap,
            margin_threshold=margin_threshold,
        )

        return RetrievalResult(
            raw_query=clean_raw,
            search_name=search_name,
            auto_extracted_name=auto_name,
            observed_strength_mg=obs_strength,
            observed_form=obs_form,
            sources_searched=valid_sources,
            total_families_indexed=len(choices),
            total_candidates_retrieved=len(ranked_all),
            compatible_candidates_count=len(compatible),
            status_hint=status_hint,
            status_message=status_message,
            rival_gap=rival_gap,
            inference_ms=round((time.perf_counter() - t0) * 1000, 2),
            leading_products=leading_products,
            candidates=display_pool[:limit],
            all_candidates_debug=ranked_all[: min(100, len(ranked_all))],
        )

    @staticmethod
    def _top_unique_products(candidates: Sequence[RankedCandidate], max_items: int = 5) -> List[RankedCandidate]:
        seen: set[str] = set()
        out: List[RankedCandidate] = []
        for c in candidates:
            if c.entry.product_key in seen:
                continue
            seen.add(c.entry.product_key)
            out.append(c)
            if len(out) >= max_items:
                break
        return out

    @staticmethod
    def _build_status_notice(
        obs_strength: Optional[str],
        obs_form: Optional[str],
        hide_conflicts: bool,
        compatible_count: int,
        leading_products: List[RankedCandidate],
        rival_gap: Optional[float],
        margin_threshold: float,
    ) -> Tuple[str, str]:
        if hide_conflicts and compatible_count == 0:
            return (
                "all_conflicted",
                "Every retrieved candidate conflicted with an extracted attribute; showing all candidates for debugging.",
            )
        if obs_strength is None or obs_form is None:
            return (
                "incomplete_attributes",
                "Incomplete or uncertain strength/form attributes: preserve plausible formulations instead of forcing a single medicine.",
            )
        if rival_gap is not None and rival_gap <= margin_threshold:
            return (
                "close_competition",
                f"Close product competition: top two product scores differ by {rival_gap:.3f} <= {margin_threshold:.2f}. Review alternatives.",
            )
        if rival_gap is not None and leading_products:
            lead_name = leading_products[0].entry.product_name
            return (
                "leading_product",
                f"Leading product: {lead_name} (rival gap {rival_gap:.3f}). A large gap is ranking evidence, not clinical proof.",
            )
        return (
            "single_family",
            "Only one retrieved product family survived filtering. This does not establish correctness on its own.",
        )
