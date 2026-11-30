"""Conservative Inventory Bridge resolving CDCI formulations to PostgreSQL `medicine_id`."""

from __future__ import annotations

import logging
import re
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import psycopg2.extras

from database.db import get_conn
from services.medicine_recognition.normalizer import ClinicalNormalizer
from services.medicine_recognition.synonyms import SynonymBridge
from services.rxrank_v5.domain import BridgeResolution, CatalogEntry

logger = logging.getLogger(__name__)

_PAREN_RE = re.compile(r"\([^)]*\)")
_STRENGTH_TOKEN_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:micrograms?|mcg|µg|μg|mg|gm|g|iu|meq|mmol|units?|%)(?:\s*/\s*\d*(?:\.\d+)?\s*(?:ml|g|mg|actuat|vial))?",
    re.I,
)
_FORM_CUTOFF_RE = re.compile(
    r"\b(?:oral|film[ -]coated|prolonged[ -]release|extended[ -]release|sustained[ -]release|"
    r"gastro[ -]resistant|conventional release|chewable|dispersible|orodispersible|"
    r"powder for|solution for|suspension for|cutaneous|topical|ophthalmic|nasal|rectal|"
    r"inhalation|injectable|tablets?|capsules?|syrups?|suspensions?|creams?|ointments?|"
    r"gels?|lotions?|eye drops?|ear drops?|nasal spray|injections?)\b",
    re.I,
)
_SALT_ESTERS = {
    "dihydrochloride", "hydrochloride", "hcl", "sodium", "disodium", "potassium",
    "calcium", "magnesium", "maleate", "besylate", "besilate", "tartrate", "bitartrate",
    "mesylate", "axetil", "proxetil", "fumarate", "succinate", "sulfate", "sulphate",
    "phosphate", "acetate", "nitrate", "citrate", "bromide", "chloride", "hydrate",
    "monohydrate", "trihydrate", "dihydrate", "anhydrous", "dipropionate", "furoate",
    "valerate", "propionate", "acetonide", "butyrate", "tromethamine", "olamine",
    "lactate", "gluconate", "pamoate", "tosylate", "stearate", "palmitate", "as",
}
_EXTRA_SALT_SYNONYMS = {
    "clavulanic acid": "clavulanate",
    "potassium clavulanate": "clavulanate",
    "clavulanate": "clavulanate",
    "paracetamol": "acetaminophen",
    "salbutamol": "albuterol",
    "frusemide": "furosemide",
    "amoxycillin": "amoxicillin",
    "lignocaine": "lidocaine",
    "adrenaline": "epinephrine",
    "noradrenaline": "norepinephrine",
    "thyroxine": "levothyroxine",
    "rifampicin": "rifampin",
    "mecobalamin": "methylcobalamin",
    "vitamin b12": "cyanocobalamin",
}


@dataclass(frozen=True)
class _PgMedicineRecord:
    medicine_id: int
    generic_name: str
    brand_name: Optional[str]
    strength: Optional[str]
    form: Optional[str]
    rxnorm_name: Optional[str]
    rxcui: Optional[str]
    salt_map: Tuple[Tuple[str, Optional[str]], ...]
    stocked_dispensaries: int
    total_available_units: int


def _canonicalize_salt(raw_salt: str) -> str:
    """Reduce an ingredient string to its canonical base salt name."""
    text = _PAREN_RE.sub(" ", raw_salt or "")
    m_cut = _FORM_CUTOFF_RE.search(text)
    if m_cut:
        text = text[:m_cut.start()]
    text = _STRENGTH_TOKEN_RE.sub(" ", text)
    text = re.sub(r"[^\w\s-]", " ", text)
    tokens = [t.lower() for t in text.split() if t.lower() not in _SALT_ESTERS]
    base = " ".join(tokens).strip()
    if not base:
        return ""
    if base in _EXTRA_SALT_SYNONYMS:
        return _EXTRA_SALT_SYNONYMS[base]
    mapped = SynonymBridge.resolve_synonym(base)
    return mapped.lower() if mapped else base


def _parse_cdci_salts(generic_name: str) -> Dict[str, Optional[str]]:
    """Parse CDCI generic description into `{canonical_salt: strength_text}`."""
    text = _PAREN_RE.sub(" ", generic_name or "")
    m_cut = _FORM_CUTOFF_RE.search(text)
    if m_cut:
        text = text[:m_cut.start()]
    chunks = [c.strip() for c in re.split(r"\s+(?:and|\+)\s+|\s*/\s*", text) if c.strip()]
    parsed: Dict[str, Optional[str]] = {}
    for chunk in chunks:
        s_matches = _STRENGTH_TOKEN_RE.findall(chunk)
        strength_str = s_matches[0].strip() if s_matches else None
        salt = _canonicalize_salt(chunk)
        if salt:
            parsed[salt] = strength_str
    return parsed


def _parse_pg_salts(generic_name: str, strength: Optional[str]) -> Dict[str, Optional[str]]:
    """Parse Postgres `medicine.generic_name` + `strength` into `{canonical_salt: strength_text}`."""
    salt_chunks = [c.strip() for c in re.split(r"\s*/\s*|\s+and\s+|\s*\+\s*", generic_name or "", flags=re.I) if c.strip()]
    strength_clean = _PAREN_RE.sub(" ", strength or "").strip()
    strength_parts = [p.strip() for p in re.split(r"\s*/\s*|\s+AND\s+", strength_clean) if p.strip()]

    salts = [_canonicalize_salt(c) for c in salt_chunks]
    salts = [s for s in salts if s]
    if not salts:
        return {}

    parsed: Dict[str, Optional[str]] = {}
    if len(salts) == len(strength_parts):
        for s, st in zip(salts, strength_parts):
            parsed[s] = st
    elif len(salts) == 1 and strength_clean:
        parsed[salts[0]] = strength_clean
    else:
        for s in salts:
            parsed[s] = None
    return parsed


def _forms_compatible(cdci_form: Optional[str], pg_form: Optional[str], pg_rxnorm: Optional[str]) -> bool:
    """Strictly verify whether CDCI granular form is compatible with PostgreSQL form metadata."""
    if not cdci_form or not pg_form:
        return False
    cf = cdci_form.lower()
    pf = pg_form.upper()
    rx_lower = (pg_rxnorm or "").lower()

    if cf == "tablet":
        return pf == "TABLET"
    if cf == "capsule":
        return pf == "CAPSULE"
    if cf in {"syrup", "suspension"}:
        if pf == "SYRUP":
            return True
        return pf == "OTHER" and any(k in rx_lower for k in ("oral solution", "oral suspension", "syrup", "elixir"))
    if cf in {"powder_for_injection", "solution_for_injection"}:
        if pf == "INJECTION":
            return True
        return pf == "OTHER" and any(k in rx_lower for k in ("injectable", "injection"))
    if cf == "eye_drops":
        return pf == "OTHER" and ("ophthalmic" in rx_lower or "eye" in rx_lower)
    if cf in {"cream", "ointment"}:
        return pf == "OTHER" and any(k in rx_lower for k in ("topical", "cream", "ointment", "lotion", "gel"))
    return False


class ConservativeInventoryBridge:
    """Resolves a suggested CatalogEntry to PostgreSQL `medicine_id` only when strongly supported."""

    def __init__(self, conn_factory: Callable = get_conn):
        self._conn_factory = conn_factory
        self._lock = threading.Lock()
        self._loaded = False
        self._by_id: Dict[int, _PgMedicineRecord] = {}
        self._by_salt_key: Dict[Tuple[str, ...], List[_PgMedicineRecord]] = defaultdict(list)

    def ensure_loaded(self) -> None:
        with self._lock:
            if not self._loaded:
                self._load_locked()

    def refresh(self) -> None:
        with self._lock:
            self._loaded = False
            self._load_locked()

    def _load_locked(self) -> None:
        with self._conn_factory() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT m.medicine_id, m.generic_name, m.brand_name, m.strength,
                           m.form::TEXT AS form, m.rxnorm_name, m.rxcui,
                           COALESCE(COUNT(DISTINCT s.dispensary_id) FILTER (WHERE s.available_quantity > 0), 0) AS stocked_dispensaries,
                           COALESCE(SUM(GREATEST(s.available_quantity, 0)), 0) AS total_available_units
                    FROM medicine m
                    LEFT JOIN inventory_dispensary_stock s ON s.medicine_id = m.medicine_id
                    GROUP BY m.medicine_id
                    ORDER BY m.medicine_id ASC
                    """
                )
                rows = cur.fetchall()

        by_id: Dict[int, _PgMedicineRecord] = {}
        by_salt_key: Dict[Tuple[str, ...], List[_PgMedicineRecord]] = defaultdict(list)

        for r in rows:
            salts = _parse_pg_salts(r.get("generic_name") or "", r.get("strength"))
            salt_key = tuple(sorted(salts.keys()))
            rec = _PgMedicineRecord(
                medicine_id=int(r["medicine_id"]),
                generic_name=r.get("generic_name") or "",
                brand_name=r.get("brand_name"),
                strength=r.get("strength"),
                form=r.get("form"),
                rxnorm_name=r.get("rxnorm_name"),
                rxcui=r.get("rxcui"),
                salt_map=tuple(sorted(salts.items())),
                stocked_dispensaries=int(r["stocked_dispensaries"] or 0),
                total_available_units=int(r["total_available_units"] or 0),
            )
            by_id[rec.medicine_id] = rec
            if salt_key:
                by_salt_key[salt_key].append(rec)

        self._by_id = by_id
        self._by_salt_key = by_salt_key
        self._loaded = True

    def resolve(self, entry: CatalogEntry) -> BridgeResolution:
        """Resolve a CatalogEntry to a PG medicine_id only if exact salt, strength & form match."""
        self.ensure_loaded()

        # 1. Native PostgreSQL entry already carries an exact medicine_id
        if entry.postgres_medicine_id is not None:
            rec = self._by_id.get(entry.postgres_medicine_id)
            return BridgeResolution(
                status="direct",
                medicine_id=entry.postgres_medicine_id,
                matched_brand_name=rec.brand_name if rec else None,
                matched_generic_name=rec.generic_name if rec else entry.generic_name,
                matched_strength=rec.strength if rec else entry.strength_display,
                matched_form=rec.form if rec else entry.form_display,
                rxcui=rec.rxcui if rec else entry.rxcui,
                stocked_dispensaries=rec.stocked_dispensaries if rec else 0,
                total_available_units=rec.total_available_units if rec else 0,
                reason="Direct PostgreSQL medicine catalog record.",
            )

        # 2. Parse CDCI candidate salt(s) + component strength(s)
        cdci_salts = _parse_cdci_salts(entry.generic_name)
        if not cdci_salts:
            return BridgeResolution(
                status="unbridged_no_salt",
                reason="Unable to parse canonical active ingredient(s) from CDCI description.",
            )

        salt_key = tuple(sorted(cdci_salts.keys()))
        pool = self._by_salt_key.get(salt_key, [])
        if not pool:
            return BridgeResolution(
                status="unbridged_missing_catalog",
                reason=f"No PostgreSQL catalog record shares exact salt set: {' + '.join(salt_key)}.",
            )

        # Require non-null strength and form evidence before bridging CDCI -> inventory
        if any(v is None for v in cdci_salts.values()) or not entry.form_key:
            return BridgeResolution(
                status="unbridged_strength_or_form_mismatch",
                reason="CDCI entry lacks complete scalar/component strength or form required for safe bridging.",
            )

        verified: List[_PgMedicineRecord] = []
        for rec in pool:
            if not _forms_compatible(entry.form_key, rec.form, rec.rxnorm_name):
                continue
            pg_salts = dict(rec.salt_map)
            if set(pg_salts.keys()) != set(cdci_salts.keys()):
                continue
            all_strengths_ok = all(
                pg_salts[s] is not None
                and cdci_salts[s] is not None
                and ClinicalNormalizer.strengths_match(cdci_salts[s], pg_salts[s])
                for s in cdci_salts
            )
            if all_strengths_ok:
                verified.append(rec)

        if not verified:
            return BridgeResolution(
                status="unbridged_strength_or_form_mismatch",
                reason=(
                    f"Salt {' + '.join(salt_key)} exists in PostgreSQL, but no row matches "
                    f"exact component strengths and compatible form ({entry.form_key})."
                ),
            )

        # Pick strongest inventory/catalog candidate deterministically
        prod_lower = entry.product_name.casefold()
        verified.sort(
            key=lambda r: (
                -(1 if (r.brand_name or "").casefold().startswith(prod_lower) else 0),
                -(1 if r.total_available_units > 0 else 0),
                -r.stocked_dispensaries,
                -(1 if r.rxcui else 0),
                r.medicine_id,
            )
        )
        best = verified[0]
        return BridgeResolution(
            status="bridged",
            medicine_id=best.medicine_id,
            matched_brand_name=best.brand_name,
            matched_generic_name=best.generic_name,
            matched_strength=best.strength,
            matched_form=best.form,
            rxcui=best.rxcui,
            stocked_dispensaries=best.stocked_dispensaries,
            total_available_units=best.total_available_units,
            reason=(
                f"Verified exact salt match ({' + '.join(salt_key)}), exact strength, and "
                f"compatible form ({entry.form_key} -> {best.form})."
            ),
        )
