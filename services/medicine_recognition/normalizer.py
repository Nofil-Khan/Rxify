"""Clinical text normalization, form extraction/matching, and strength comparison."""

from __future__ import annotations

import re
from typing import List, Optional, Set, Tuple


_FORM_TOKEN_MAP = {
    "tab": "TABLET",
    "tabs": "TABLET",
    "tablet": "TABLET",
    "tablets": "TABLET",
    "cap": "CAPSULE",
    "caps": "CAPSULE",
    "capsule": "CAPSULE",
    "capsules": "CAPSULE",
    "syr": "SYRUP",
    "syrup": "SYRUP",
    "susp": "SYRUP",
    "suspension": "SYRUP",
    "liq": "SYRUP",
    "liquid": "SYRUP",
    "sol": "SYRUP",
    "solution": "SYRUP",
    "elixir": "SYRUP",
    "inj": "INJECTION",
    "injection": "INJECTION",
    "iv": "INJECTION",
    "im": "INJECTION",
    "vial": "INJECTION",
    "amp": "INJECTION",
    "oint": "OTHER",
    "ointment": "OTHER",
    "cre": "OTHER",
    "cream": "OTHER",
    "gel": "OTHER",
    "drp": "OTHER",
    "drop": "OTHER",
    "drops": "OTHER",
    "inh": "OTHER",
    "inhaler": "OTHER",
    "rotacap": "OTHER",
    "rotacaps": "OTHER",
    "respules": "OTHER",
    "patch": "OTHER",
    "sachet": "OTHER",
    "pwd": "OTHER",
    "powder": "OTHER",
    "supp": "OTHER",
    "suppository": "OTHER",
    "spray": "OTHER",
}

_MASS_UNIT_MULTIPLIER = {
    "g": 1000.0,
    "gm": 1000.0,
    "mg": 1.0,
    "mcg": 0.001,
    "ug": 0.001,
}


class ClinicalNormalizer:
    """Encapsulates clinical text parsing, strength extraction, and medical string cleaning."""

    FORM_PREFIXES: Set[str] = frozenset(_FORM_TOKEN_MAP.keys())

    NON_MEDICINE_PATTERNS = [
        re.compile(r"\b(naan|paratha|roti|paneer|chicken|mutton|biryani|pizza|burger|fries)\b", re.IGNORECASE),
        re.compile(r"\b(milk|tea|coffee|juice|water|food)\b", re.IGNORECASE),
    ]

    # Matches single or combo strengths like "500mg", "500/125mg", "20 MG / 30 MG", "100 units/ml"
    STRENGTH_RE = re.compile(
        r"(\d+(?:[.,]\d+)?(?:\s*[/+]\s*\d+(?:[.,]\d+)?)*)\s*"
        r"(mcg|ug|mg|gm|g|ml|iu|meq|mmol|units?(?:/ml)?|mg/ml|mg/actuat|%)",
        re.IGNORECASE,
    )

    _COMPONENT_RE = re.compile(
        r"(\d+(?:[.,]\d+)?)\s*(mcg|ug|mg|gm|g|ml|iu|meq|mmol|units?(?:/ml)?|mg/ml|mg/actuat|%)?",
        re.IGNORECASE,
    )

    @classmethod
    def is_obviously_not_medicine(cls, text: str) -> bool:
        """Check if string matches obvious non-medicine patterns (e.g. food items)."""
        if not text or len(text.strip()) < 2:
            return True
        return any(pattern.search(text) for pattern in cls.NON_MEDICINE_PATTERNS)

    @classmethod
    def normalize_form(cls, form: Optional[str]) -> Optional[str]:
        """Map any dosage form text (e.g. 'Tab', 'syrup', 'Capsule') to canonical DB enum value."""
        if not form:
            return None
        clean = form.strip().lower().rstrip(".")
        if clean in ("tablet", "capsule", "syrup", "injection", "other"):
            return clean.upper()
        for token in re.split(r"[\s/\-,]+", clean):
            if token in _FORM_TOKEN_MAP:
                return _FORM_TOKEN_MAP[token]
        return None

    @classmethod
    def extract_form(cls, text: Optional[str]) -> Optional[str]:
        """Extract canonical DB dosage form ('TABLET', 'CAPSULE', 'SYRUP', 'INJECTION', 'OTHER') from raw name."""
        if not text:
            return None
        for token in re.findall(r"[a-zA-Z]+", text.lower()):
            if token in _FORM_TOKEN_MAP:
                return _FORM_TOKEN_MAP[token]
        return None

    @classmethod
    def strip_form_prefix(cls, name: str) -> str:
        """Strip leading form indicators like 'Tab', 'Cap', 'Inj'."""
        parts = name.strip().split()
        if len(parts) > 1 and parts[0].lower().rstrip(".") in cls.FORM_PREFIXES:
            return " ".join(parts[1:])
        return name

    @classmethod
    def extract_strength(cls, text: Optional[str]) -> Optional[str]:
        """Extract normalized strength tokens like '500mg' or '500/125mg', ignoring '1 tablet' dosing text."""
        if not text:
            return None
        cleaned = re.sub(r"\([^)]*\)", " ", text)
        matches = list(cls.STRENGTH_RE.finditer(cleaned))
        if not matches:
            return None
        return " / ".join("".join(m.group(0).split()).lower() for m in matches)

    @classmethod
    def parse_strength_tokens(cls, text: Optional[str]) -> List[Tuple[float, str]]:
        """Parse single or combo strength into canonical `(amount, canonical_unit)` pairs."""
        if not text:
            return []
        cleaned = re.sub(r"\([^)]*\)", " ", text)
        matches = list(cls.STRENGTH_RE.finditer(cleaned))
        if not matches:
            return []

        raw_pairs: List[Tuple[float, Optional[str]]] = []
        for m in matches:
            nums_and_units = m.group(1)
            trailing_unit = m.group(2).lower()
            parts = [p.strip() for p in re.split(r"[/+]", nums_and_units) if p.strip()]
            for p in parts:
                val = float(p.replace(",", "."))
                raw_pairs.append((val, trailing_unit))

        # Backfill unit if any earlier part lacked an explicit unit
        last_unit = next((u for _, u in reversed(raw_pairs) if u), "")
        normalized: List[Tuple[float, str]] = []
        for val, unit in raw_pairs:
            u = (unit or last_unit).lower()
            if u in _MASS_UNIT_MULTIPLIER:
                normalized.append((round(val * _MASS_UNIT_MULTIPLIER[u], 6), "mg"))
            else:
                normalized.append((round(val, 6), u))
        return normalized

    @classmethod
    def clean_name(cls, raw: str) -> str:
        """Clean raw prescription medicine text into a standard lookup string."""
        if not raw:
            return ""
        cleaned = cls.strip_form_prefix(raw)
        cleaned = re.sub(r"\s*[+&]\s*", " / ", cleaned)
        cleaned = cls.STRENGTH_RE.sub("", cleaned)
        cleaned = re.sub(r"[^\w\s\-\/]", " ", cleaned)
        return " ".join(cleaned.split()).strip()

    @classmethod
    def strengths_match(cls, input_strength: Optional[str], db_strength: Optional[str]) -> bool:
        """Return True if both strengths parse to equivalent doses (including combo totals like 625mg == 500+125mg)."""
        t1 = cls.parse_strength_tokens(input_strength)
        t2 = cls.parse_strength_tokens(db_strength)
        if not t1 or not t2:
            return True  # Unspecified strength on either side does not disqualify
        if len(t1) == len(t2):
            return all(u1 == u2 and abs(v1 - v2) <= 1e-4 for (v1, u1), (v2, u2) in zip(t1, t2))
        # Match combo salt sum against labeled total (e.g. 625mg == 500 MG / 125 MG)
        if len(t1) == 1 and len(t2) > 1 and all(u == t1[0][1] for _, u in t2):
            return abs(t1[0][0] - sum(v for v, _ in t2)) <= 1e-4
        if len(t2) == 1 and len(t1) > 1 and all(u == t2[0][1] for _, u in t1):
            return abs(t2[0][0] - sum(v for v, _ in t1)) <= 1e-4
        return False

    @classmethod
    def forms_match(cls, input_form: Optional[str], db_form: Optional[str]) -> bool:
        """Return True if both dosage forms resolve to the same DB form enum, or if either is unspecified."""
        f1 = cls.normalize_form(input_form)
        f2 = cls.normalize_form(db_form)
        if not f1 or not f2:
            return True
        return f1 == f2

