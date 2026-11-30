"""Clinical Medicine Resolution Service implementing the 5-tier matching pipeline."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from services.medicine_recognition.domain import MatchCandidate, MatchResult, MatchStatus
from services.medicine_recognition.normalizer import ClinicalNormalizer
from services.medicine_recognition.repository import MedicineCatalogRepository
from services.medicine_recognition.synonyms import SynonymBridge

logger = logging.getLogger(__name__)


class MedicineMatcherService:
    """Orchestrates multi-tier clinical drug resolution against canonical RxNorm/catalog entries."""

    def __init__(self, repository: Optional[MedicineCatalogRepository] = None):
        self._repo = repository or MedicineCatalogRepository()

    def resolve(
        self,
        raw_name: str,
        extracted_dosage: Optional[str] = None,
        extracted_form: Optional[str] = None,
        ensure_in_catalog: bool = False,
    ) -> MatchResult:
        """Execute the 5-tier resolution pipeline enforcing strength and dosage-form verification.

        When `ensure_in_catalog=True` (used during patient prescription ingestion), any real
        medication not already present at its exact strength/form is canonically registered in
        `medicine` and aliased in `medicine_alias` so a valid `medicine_id` is guaranteed.
        """
        result = self._resolve_tiers(raw_name, extracted_dosage=extracted_dosage, extracted_form=extracted_form)
        if result.is_matched or result.status == MatchStatus.NOT_A_MEDICINE or not ensure_in_catalog:
            return result

        clean = ClinicalNormalizer.clean_name(raw_name)
        if not clean:
            return result

        target_strength = (
            ClinicalNormalizer.extract_strength(raw_name)
            or ClinicalNormalizer.extract_strength(extracted_dosage)
        )
        target_form = (
            ClinicalNormalizer.normalize_form(extracted_form)
            or ClinicalNormalizer.extract_form(raw_name)
            or ClinicalNormalizer.extract_form(extracted_dosage)
        )

        # Prefer canonical salt from SynonymBridge or mismatched candidates over raw brand text
        canonical_generic = SynonymBridge.resolve_synonym(clean)
        if not canonical_generic and result.candidates:
            canonical_generic = result.candidates[0].get("matched_name")
        canonical_generic = canonical_generic or clean
        brand_name = clean if canonical_generic.lower() != clean.lower() else None

        created = self._repo.ensure_medicine_exists(
            generic_name=canonical_generic,
            brand_name=brand_name,
            strength=target_strength,
            form=target_form or "TABLET",
            category="Auto-Registered",
            alias_name=raw_name.strip(),
        )
        return self._build_matched_result(created, confidence=0.80, method="catalog_auto_registered")

    def _resolve_tiers(
        self,
        raw_name: str,
        extracted_dosage: Optional[str] = None,
        extracted_form: Optional[str] = None,
    ) -> MatchResult:
        """Execute Tiers 0-5 against the existing medicine catalog without auto-creating entries."""
        if not raw_name or not raw_name.strip():
            return MatchResult(status=MatchStatus.UNRESOLVED, reason="Empty input")

        # ── Tier 0: Non-Medicine Guard ──────────────────────────────────────
        if ClinicalNormalizer.is_obviously_not_medicine(raw_name):
            return MatchResult(
                status=MatchStatus.NOT_A_MEDICINE,
                reason=f"Input {raw_name!r} matches non-medicine vocabulary.",
            )

        clean = ClinicalNormalizer.clean_name(raw_name)
        if not clean:
            return MatchResult(status=MatchStatus.UNRESOLVED, reason="Could not extract valid medicine tokens")

        target_strength = (
            ClinicalNormalizer.extract_strength(raw_name)
            or ClinicalNormalizer.extract_strength(extracted_dosage)
        )
        target_form = (
            ClinicalNormalizer.normalize_form(extracted_form)
            or ClinicalNormalizer.extract_form(raw_name)
            or ClinicalNormalizer.extract_form(extracted_dosage)
        )

        ambiguous_fallback: Optional[MatchResult] = None

        # ── Tier 1: Exact Alias Lookup (filtered by strength & form) ────────
        alias_rows = self._repo.lookup_aliases(raw_name.strip()) or self._repo.lookup_aliases(clean)
        if alias_rows:
            res = self._resolve_pool(alias_rows, clean, target_strength, target_form, 1.0, "alias_table")
            if res.is_matched:
                return res
            ambiguous_fallback = ambiguous_fallback or res

        # ── Tier 2: Exact Catalog Match (prefer brand+strength over generic) ─
        exact_rows = self._repo.lookup_exact(raw_name.strip()) or self._repo.lookup_exact(clean)
        if exact_rows:
            res = self._resolve_pool(exact_rows, clean, target_strength, target_form, 0.96, "exact_catalog")
            if res.is_matched:
                return res
            ambiguous_fallback = ambiguous_fallback or res

        # ── Tier 3: International Synonym Bridge ────────────────────────────
        synonym = SynonymBridge.resolve_synonym(clean)
        if synonym:
            syn_rows = self._repo.lookup_exact(synonym)
            if syn_rows:
                res = self._resolve_pool(syn_rows, clean, target_strength, target_form, 0.94, "synonym_bridge")
                if res.is_matched:
                    return res
                ambiguous_fallback = ambiguous_fallback or res

        # ── Tier 4: Trigram Fuzzy Matching (pg_trgm) ────────────────────────
        trgm_rows = self._repo.lookup_trgm(clean, min_similarity=0.35, limit=8)
        if trgm_rows:
            top_sim = float(trgm_rows[0].get("sim", 0.0))
            if top_sim >= 0.45:
                high_pool = [r for r in trgm_rows if float(r.get("sim", 0.0)) >= max(0.45, top_sim - 0.12)]
                res = self._resolve_pool(high_pool, clean, target_strength, target_form, top_sim, "trgm_fuzzy")
                if res.is_matched:
                    return res
                ambiguous_fallback = ambiguous_fallback or res

        # ── Tier 5: Fast AI Clinical Fallback ───────────────────────────────
        try:
            from services.medicine_recognition.ai_fallback_service import default_ai_fallback_service

            ai_res = default_ai_fallback_service.predict_medicine_fallback(
                raw_name, extracted_dosage=extracted_dosage, extracted_form=target_form
            )
            if ai_res and ai_res.get("status") == "MATCHED":
                ai_strength = ai_res.get("strength")
                ai_form = ai_res.get("form")
                # Enforce strength/form guard even on AI-selected rows
                if target_strength and ai_strength and not ClinicalNormalizer.strengths_match(target_strength, ai_strength):
                    return MatchResult(
                        status=MatchStatus.AMBIGUOUS,
                        candidates=[
                            MatchCandidate(
                                medicine_id=ai_res["medicine_id"],
                                matched_name=ai_res.get("matched_name") or ai_res.get("generic_name") or raw_name,
                                rxcui=ai_res.get("rxcui"),
                                confidence=float(ai_res.get("confidence", 0.85)),
                                method="ai_strength_mismatch",
                                form=ai_form,
                                strength=ai_strength,
                            ).to_dict()
                        ],
                        reason=f"Requested strength {target_strength!r} mismatches AI candidate {ai_strength!r}.",
                    )
                if target_form and ai_form and not ClinicalNormalizer.forms_match(target_form, ai_form):
                    return MatchResult(
                        status=MatchStatus.AMBIGUOUS,
                        candidates=[
                            MatchCandidate(
                                medicine_id=ai_res["medicine_id"],
                                matched_name=ai_res.get("matched_name") or ai_res.get("generic_name") or raw_name,
                                rxcui=ai_res.get("rxcui"),
                                confidence=float(ai_res.get("confidence", 0.85)),
                                method="ai_form_mismatch",
                                form=ai_form,
                                strength=ai_strength,
                            ).to_dict()
                        ],
                        reason=f"Requested form {target_form!r} mismatches AI candidate {ai_form!r}.",
                    )

                return MatchResult(
                    status=MatchStatus.MATCHED,
                    medicine_id=ai_res.get("medicine_id"),
                    matched_name=ai_res.get("matched_name") or ai_res.get("generic_name"),
                    rxcui=ai_res.get("rxcui"),
                    confidence=float(ai_res.get("confidence", ai_res.get("match_confidence", 0.85))),
                    method="ai_clinical_fallback",
                    form=ai_form,
                    strength=ai_strength,
                )
        except Exception as err:
            logger.debug("AI fallback skipped or encountered exception: %s", err)

        if ambiguous_fallback:
            return ambiguous_fallback

        return MatchResult(
            status=MatchStatus.UNRESOLVED,
            reason=f"No matching medicine candidate found for {clean!r}",
        )

    def resolve_batch(self, medications: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Resolve a full list of OCR extracted medication dictionaries."""
        results = []
        for med in medications:
            raw_name = med.get("raw_name") or med.get("name") or ""
            dosage = med.get("dosage")
            form = med.get("form")
            match = self.resolve(raw_name, extracted_dosage=dosage, extracted_form=form)
            results.append({**med, "match": match.to_dict()})
        return results

    def _to_candidates(self, rows: List[dict], method: str) -> List[Dict[str, Any]]:
        return [
            MatchCandidate(
                medicine_id=r["medicine_id"],
                matched_name=r.get("generic_name") or r.get("brand_name") or "",
                rxcui=r.get("rxcui"),
                confidence=float(r.get("sim", 0.75)),
                method=method,
                form=r.get("form"),
                strength=r.get("strength"),
            ).to_dict()
            for r in rows[:5]
        ]

    def _resolve_pool(
        self,
        rows: List[dict],
        clean_name: str,
        target_strength: Optional[str],
        target_form: Optional[str],
        confidence: float,
        method: str,
    ) -> MatchResult:
        """Select a candidate from `rows` enforcing strength and dosage form; return AMBIGUOUS on mismatch."""
        pool = rows

        # 1. Strict strength filter when input specifies a valid dose/unit
        if target_strength and ClinicalNormalizer.parse_strength_tokens(target_strength):
            explicit = [
                r for r in pool
                if r.get("strength") and ClinicalNormalizer.strengths_match(target_strength, r.get("strength"))
            ]
            if explicit:
                pool = explicit
            else:
                unspecified = [r for r in pool if not r.get("strength")]
                if unspecified:
                    pool = unspecified
                else:
                    return MatchResult(
                        status=MatchStatus.AMBIGUOUS,
                        candidates=self._to_candidates(pool, f"{method}_strength_mismatch"),
                        reason=f"Requested strength {target_strength!r} does not match catalog variants.",
                    )

        # 2. Strict dosage-form filter when input specifies TABLET / CAPSULE / SYRUP / INJECTION / OTHER
        if target_form:
            form_explicit = [
                r for r in pool
                if r.get("form") and ClinicalNormalizer.forms_match(target_form, r.get("form"))
            ]
            if form_explicit:
                pool = form_explicit
            else:
                form_unspec = [r for r in pool if not r.get("form")]
                if form_unspec:
                    pool = form_unspec
                else:
                    return MatchResult(
                        status=MatchStatus.AMBIGUOUS,
                        candidates=self._to_candidates(pool, f"{method}_form_mismatch"),
                        reason=f"Requested form {target_form!r} does not match catalog variants.",
                    )

        # 3. Prefer exact brand-name match when multiple variants remain
        clean_lower = clean_name.lower()
        for r in pool:
            if (r.get("brand_name") or "").strip().lower() == clean_lower:
                return self._build_matched_result(r, confidence=confidence, method=method)

        return self._build_matched_result(pool[0], confidence=confidence, method=method)

    def _build_matched_result(self, row: dict, confidence: float, method: str) -> MatchResult:
        return MatchResult(
            status=MatchStatus.MATCHED,
            medicine_id=row["medicine_id"],
            matched_name=row.get("generic_name") or row.get("brand_name", ""),
            rxcui=row.get("rxcui"),
            confidence=confidence,
            method=method,
            form=row.get("form"),
            strength=row.get("strength"),
        )


default_matcher_service = MedicineMatcherService()

