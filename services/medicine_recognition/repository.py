"""Data access repository for central drug catalog and alias indices."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
import psycopg2.extras

from database.db import get_conn
from services.medicine_recognition.normalizer import ClinicalNormalizer

logger = logging.getLogger(__name__)


class MedicineCatalogRepository:
    """Encapsulates SQL catalog searches, alias queries, trigram matching, and canonical registration."""

    def lookup_aliases(self, alias_name: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Query medicine_alias table for all candidate medicines matching an alias/brand string."""
        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT m.medicine_id, m.generic_name, m.brand_name, m.rxcui,
                           m.form::TEXT AS form, m.strength, m.category, ma.alias_name
                    FROM medicine_alias ma
                    JOIN medicine m ON m.medicine_id = ma.medicine_id
                    WHERE LOWER(ma.alias_name) = LOWER(%s)
                    ORDER BY m.medicine_id ASC
                    LIMIT %s
                    """,
                    (alias_name.strip(), limit),
                )
                return [dict(r) for r in cur.fetchall()]

    def lookup_alias(self, alias_name: str) -> Optional[Dict[str, Any]]:
        """Backwards-compatible single-row alias lookup."""
        rows = self.lookup_aliases(alias_name, limit=1)
        return rows[0] if rows else None

    def lookup_exact(self, name: str) -> List[Dict[str, Any]]:
        """Query medicine table for exact match against generic_name, brand_name, or rxnorm_name."""
        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                clean = name.strip()
                cur.execute(
                    """
                    SELECT medicine_id, generic_name, brand_name, rxcui,
                           form::TEXT AS form, strength, category
                    FROM medicine
                    WHERE LOWER(generic_name) = LOWER(%s)
                       OR LOWER(COALESCE(brand_name, '')) = LOWER(%s)
                       OR LOWER(COALESCE(rxnorm_name, '')) = LOWER(%s)
                    ORDER BY medicine_id ASC
                    """,
                    (clean, clean, clean),
                )
                return [dict(r) for r in cur.fetchall()]

    def lookup_trgm(self, name: str, min_similarity: float = 0.30, limit: int = 10) -> List[Dict[str, Any]]:
        """Perform PostgreSQL pg_trgm fuzzy similarity search on generic and brand names."""
        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT medicine_id, generic_name, brand_name, rxcui,
                           form::TEXT AS form, strength, category,
                           GREATEST(
                                similarity(generic_name, %s),
                                similarity(COALESCE(brand_name, ''), %s)
                           ) AS sim
                    FROM medicine
                    WHERE similarity(generic_name, %s) >= %s
                       OR similarity(COALESCE(brand_name, ''), %s) >= %s
                    ORDER BY sim DESC, medicine_id ASC
                    LIMIT %s
                    """,
                    (name, name, name, min_similarity, name, min_similarity, limit),
                )
                return [dict(r) for r in cur.fetchall()]

    def get_by_id(self, medicine_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a canonical medicine record by its integer primary key."""
        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT medicine_id, generic_name, brand_name, rxcui,
                           form::TEXT AS form, strength, category
                    FROM medicine
                    WHERE medicine_id = %s
                    """,
                    (medicine_id,),
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def cache_alias(
        self,
        medicine_id: int,
        alias_name: str,
        alias_type: str = "brand",
        notes: Optional[str] = None,
    ) -> None:
        """Persist a verified raw name -> medicine_id mapping in `medicine_alias`."""
        clean_alias = (alias_name or "").strip()
        if not clean_alias or len(clean_alias) < 2:
            return
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO medicine_alias (medicine_id, alias_name, alias_type, notes)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (alias_name) DO NOTHING
                        """,
                        (medicine_id, clean_alias, alias_type, notes),
                    )
                    conn.commit()
        except Exception as err:
            logger.debug("Alias cache insert skipped for %r: %s", clean_alias, err)

    def ensure_medicine_exists(
        self,
        generic_name: str,
        brand_name: Optional[str] = None,
        strength: Optional[str] = None,
        form: Optional[str] = None,
        category: Optional[str] = None,
        alias_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return an existing matching medicine row or atomically register a new canonical entry."""
        clean_generic = " ".join((generic_name or "").strip().split())
        if not clean_generic:
            raise ValueError("generic_name is required to register a catalog medicine.")

        clean_brand = " ".join((brand_name or "").strip().split()) or None
        norm_form = ClinicalNormalizer.normalize_form(form) or "TABLET"
        norm_strength = ClinicalNormalizer.extract_strength(strength) or (strength.strip() if strength else None)

        with get_conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                # 1. Check whether an equivalent (generic_name, strength, form) SKU already exists
                cur.execute(
                    """
                    SELECT medicine_id, generic_name, brand_name, rxcui,
                           form::TEXT AS form, strength, category
                    FROM medicine
                    WHERE LOWER(generic_name) = LOWER(%s)
                       OR (%s IS NOT NULL AND LOWER(COALESCE(brand_name, '')) = LOWER(%s))
                    ORDER BY medicine_id ASC
                    """,
                    (clean_generic, clean_brand, clean_brand),
                )
                for cand in cur.fetchall():
                    s_ok = (
                        (not norm_strength and not cand["strength"])
                        or (bool(norm_strength and cand["strength"]) and ClinicalNormalizer.strengths_match(norm_strength, cand["strength"]))
                    )
                    f_ok = not cand["form"] or cand["form"] == norm_form
                    if s_ok and f_ok:
                        if alias_name:
                            self.cache_alias(cand["medicine_id"], alias_name, notes="Matched existing canonical entry")
                        return dict(cand)

                # 2. Safely advance sequence beyond MAX(medicine_id) and insert new canonical entry
                cur.execute(
                    """
                    SELECT setval(
                        'public.medicine_medicine_id_seq',
                        GREATEST(
                            COALESCE((SELECT MAX(medicine_id) FROM medicine), 0),
                            (SELECT last_value FROM public.medicine_medicine_id_seq)
                        )
                    )
                    """
                )
                cur.execute("SELECT nextval('public.medicine_medicine_id_seq') AS next_id")
                next_id = cur.fetchone()["next_id"]

                cur.execute(
                    """
                    INSERT INTO medicine (medicine_id, generic_name, brand_name, strength, form, category)
                    VALUES (%s, %s, %s, %s, %s::medicine_form, %s)
                    RETURNING medicine_id, generic_name, brand_name, rxcui, form::TEXT AS form, strength, category
                    """,
                    (next_id, clean_generic, clean_brand, norm_strength, norm_form, category or "Clinical Catalog"),
                )
                created = dict(cur.fetchone())
                conn.commit()

        if alias_name:
            self.cache_alias(created["medicine_id"], alias_name, notes="Auto-registered during prescription processing")
        return created

