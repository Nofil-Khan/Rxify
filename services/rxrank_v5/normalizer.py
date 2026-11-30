"""RxRank V5 parsing & evidence comparison functions aligned with V5_dashboard.py."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Optional

from services.rxrank_v5.domain import EvidenceStatus

V5_FEATURES = ("name_similarity", "full_name_similarity", "strength_status", "form_status")

# Matches single-ingredient scalar mass tokens (excludes `/` combo strengths by design).
MASS_RE = re.compile(
    r"(?<![\w./])(\d+(?:\.\d+)?)\s*(micrograms?|mcg|µg|μg|mg|g)\b",
    re.I,
)

UNIT_MG = {
    "microgram": Decimal("0.001"),
    "micrograms": Decimal("0.001"),
    "mcg": Decimal("0.001"),
    "µg": Decimal("0.001"),
    "μg": Decimal("0.001"),
    "mg": Decimal("1"),
    "g": Decimal("1000"),
}

FORM_REGEX = [
    ("powder_for_injection", re.compile(r"\bpowder for (?:solution|suspension) for injection\b|\binj(?:ection)?\s+powder\b", re.I)),
    ("solution_for_injection", re.compile(r"\bsolution for injection\b", re.I)),
    ("eye_drops", re.compile(r"\beye\s+(?:drops?|gtts)\b", re.I)),
    ("tablet", re.compile(r"\b(?:tablets?|tabs?)\b", re.I)),
    ("capsule", re.compile(r"\b(?:capsules?|caps?)\b", re.I)),
    ("suspension", re.compile(r"\b(?:suspensions?|susp)\b", re.I)),
    ("syrup", re.compile(r"\b(?:syrups?|syp)\b", re.I)),
    ("cream", re.compile(r"\bcreams?\b", re.I)),
    ("ointment", re.compile(r"\bointments?\b", re.I)),
]

FORM_START = re.compile(
    r"\b(?:oral|film[ -]coated|prolonged[ -]release|gastro[ -]resistant|"
    r"dispersible|orodispersible|tablets?|tabs?|capsules?|caps?|"
    r"suspensions?|susp|syrups?|syp|eye\s+drops?|eye\s+gtts|"
    r"creams?|ointments?|solutions?|injections?)\b",
    re.I,
)

STRENGTH_SURFACE = re.compile(
    r"\s+[0-9OolI|SZBAGTg]+(?:\.[0-9OolI|SZBAGTg]+)?(?:\s*/\s*[0-9OolI|SZBAGTg]+(?:\.[0-9OolI|SZBAGTg]+)?)?\s*"
    r"(?:micrograms?|mcg|µg|μg|mg|g)\b",
    re.I,
)

_PG_FORM_TO_V5 = {
    "TABLET": "tablet",
    "CAPSULE": "capsule",
    "SYRUP": "syrup",
}


def clean_text(value: object) -> Optional[str]:
    """Normalize blank/null-like values to None, preserving meaningful strings."""
    if value is None:
        return None
    # Handle float NaN without importing pandas in hot path
    if isinstance(value, float) and value != value:
        return None
    text = str(value).strip()
    return text if text and text.casefold() not in {"none", "null", "nan", "<na>"} else None


def normalize_strength_key(value: object) -> Optional[str]:
    """Canonical Decimal string for catalog scalar strengths (matches V5_buildDataset.py)."""
    text = clean_text(value)
    if text is None:
        return None
    try:
        num = Decimal(text)
        return str(num.normalize()) if num.is_finite() else None
    except InvalidOperation:
        return None


def observed_strength(text: str) -> Optional[str]:
    """Extract normalized mg strength when a single non-combo mass token is present."""
    if not text:
        return None
    matches = list(MASS_RE.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    if re.match(r"\s*/", text[match.end():]):
        return None
    value = Decimal(match.group(1)) * UNIT_MG[match.group(2).casefold()]
    return str(value.normalize())


def observed_form(text: str) -> Optional[str]:
    """Extract V5 coarse dosage form category from free text."""
    if not text:
        return None
    for label, pattern in FORM_REGEX:
        if pattern.search(text):
            return label
    return None


def compare_evidence(query_val: Optional[str], cand_val: Optional[str]) -> EvidenceStatus:
    """Compute MATCH / CONFLICT / UNKNOWN exactly as in V5 training."""
    if clean_text(query_val) is None or clean_text(cand_val) is None:
        return "UNKNOWN"
    return "MATCH" if query_val == cand_val else "CONFLICT"


def extract_product_name(raw: str) -> str:
    """Heuristic product-name extractor matching V5_dashboard.py."""
    text = re.sub(r"\s+", " ", (raw or "").strip())
    text = re.sub(r"^(?:tab(?:let)?|cap(?:sule)?|syp|syrup|inj)\.?\s+", "", text, flags=re.I)
    boundaries = [
        m.start()
        for m in (MASS_RE.search(text), STRENGTH_SURFACE.search(text), FORM_START.search(text))
        if m
    ]
    if boundaries:
        text = text[:min(boundaries)]
    return text.strip(" ,;:-")


def derive_pg_product_name(
    brand_name: Optional[str],
    generic_name: str,
    strength: Optional[str],
) -> str:
    """Extract clean searchable product stem from PostgreSQL brand or generic name."""
    if brand_name:
        clean_brand = re.sub(r"\s+", " ", brand_name).strip()
        # Strip trailing bare dosage number (e.g. 'Doxolin 400' -> 'Doxolin') if echoed in strength
        m = re.match(r"^(.+?)\s+(\d+(?:\.\d+)?)$", clean_brand)
        if m and strength and m.group(2) in strength:
            stem = m.group(1).strip()
            if len(stem) >= 3:
                return stem
        return clean_brand
    # Unbranded RxNorm generic (keep full chemical stem cleanly)
    return re.sub(r"\s+", " ", generic_name).strip()


def derive_pg_form_key(pg_form: Optional[str], rxnorm_name: Optional[str]) -> Optional[str]:
    """Infer V5 form key from rich `rxnorm_name` phrasing before falling back to coarse PG enum."""
    if rxnorm_name:
        rich = observed_form(rxnorm_name)
        if rich:
            return rich
    if pg_form:
        return _PG_FORM_TO_V5.get(pg_form.strip().upper())
    return None
