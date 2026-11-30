"""Independent catalog adapters normalizing CDCI and PostgreSQL rows into CatalogEntry."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Callable, List, Optional, Protocol

import pandas as pd
import psycopg2.extras

from database.db import get_conn
from services.rxrank_v5.domain import CatalogEntry, CatalogSource
from services.rxrank_v5.normalizer import (
    clean_text,
    derive_pg_form_key,
    derive_pg_product_name,
    normalize_strength_key,
    observed_strength,
)

logger = logging.getLogger(__name__)


class CatalogAdapter(Protocol):
    """Contract for any catalog data source feeding UnifiedRxRankRetriever."""

    source_name: CatalogSource

    def load_entries(self) -> List[CatalogEntry]:
        """Load and convert source records into canonical CatalogEntry objects."""
        ...


class CdciCatalogAdapter:
    """Adapter for RxRank's CDCI catalog.parquet dataset (~93.7k Indian branded drugs)."""

    source_name: CatalogSource = "cdci"

    def __init__(self, catalog_path: Path):
        self._catalog_path = catalog_path

    def load_entries(self) -> List[CatalogEntry]:
        if not self._catalog_path.is_file():
            raise FileNotFoundError(f"CDCI catalog not found at {self._catalog_path}")

        cols = [
            "brand_id",
            "brand_name",
            "product_name",
            "generic_id",
            "generic_name",
            "dose_form_name",
            "normalized_form",
            "normalized_strength",
        ]
        df = pd.read_parquet(self._catalog_path, columns=cols)
        df = df.dropna(subset=["brand_id", "brand_name", "product_name", "generic_id"]).copy()

        entries: List[CatalogEntry] = []
        seen_ids: set[str] = set()
        for row in df.itertuples(index=False):
            brand_id = clean_text(row.brand_id)
            brand_name = clean_text(row.brand_name)
            product_name = clean_text(row.product_name)
            generic_id = clean_text(row.generic_id)
            if not (brand_id and brand_name and product_name and generic_id):
                continue
            if len(product_name) < 3 or brand_id in seen_ids:
                continue
            seen_ids.add(brand_id)

            raw_strength = clean_text(row.normalized_strength)
            s_key = normalize_strength_key(raw_strength)
            form_key = clean_text(row.normalized_form)
            entries.append(
                CatalogEntry(
                    source="cdci",
                    source_id=brand_id,
                    postgres_medicine_id=None,
                    rxcui=None,
                    brand_name=brand_name,
                    product_name=product_name,
                    product_key=product_name.casefold(),
                    generic_name=clean_text(row.generic_name) or product_name,
                    strength_key=s_key,
                    strength_display=f"{raw_strength} mg" if raw_strength else None,
                    form_key=form_key,
                    form_display=clean_text(row.dose_form_name) or form_key,
                    is_branded=True,
                )
            )
        logger.info("CdciCatalogAdapter loaded %d entries from %s", len(entries), self._catalog_path)
        return entries


class PostgresCatalogAdapter:
    """Adapter for the app's PostgreSQL `medicine` table (RxNorm + seeded Indian brands)."""

    source_name: CatalogSource = "postgres_rxnorm"

    def __init__(self, conn_factory: Callable = get_conn):
        self._conn_factory = conn_factory

    def load_entries(self) -> List[CatalogEntry]:
        with self._conn_factory() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT medicine_id, generic_name, brand_name, rxcui,
                           form::TEXT AS form, strength, rxnorm_name
                    FROM medicine
                    ORDER BY medicine_id ASC
                    """
                )
                rows = cur.fetchall()

        entries: List[CatalogEntry] = []
        for r in rows:
            med_id = int(r["medicine_id"])
            generic_name = clean_text(r.get("generic_name"))
            if not generic_name:
                continue
            brand_name = clean_text(r.get("brand_name"))
            strength = clean_text(r.get("strength"))
            pg_form = clean_text(r.get("form"))
            rxnorm_name = clean_text(r.get("rxnorm_name"))
            rxcui = clean_text(r.get("rxcui"))

            product_name = derive_pg_product_name(brand_name, generic_name, strength)
            if len(product_name) < 3:
                continue

            form_key = derive_pg_form_key(pg_form, rxnorm_name)
            display_name = self._build_display_name(brand_name, rxnorm_name, generic_name, strength, form_key, pg_form)

            entries.append(
                CatalogEntry(
                    source="postgres_rxnorm",
                    source_id=str(med_id),
                    postgres_medicine_id=med_id,
                    rxcui=rxcui,
                    brand_name=display_name,
                    product_name=product_name,
                    product_key=product_name.casefold(),
                    generic_name=rxnorm_name or generic_name,
                    strength_key=observed_strength(strength or ""),
                    strength_display=strength,
                    form_key=form_key,
                    form_display=pg_form,
                    is_branded=brand_name is not None,
                )
            )
        logger.info("PostgresCatalogAdapter loaded %d entries from PostgreSQL", len(entries))
        return entries

    @staticmethod
    def _build_display_name(
        brand_name: Optional[str],
        rxnorm_name: Optional[str],
        generic_name: str,
        strength: Optional[str],
        form_key: Optional[str],
        pg_form: Optional[str],
    ) -> str:
        """Build comparable full surface string for V5 `full_name_similarity` scoring."""
        if brand_name:
            form_word = form_key or (pg_form.lower() if pg_form and pg_form != "OTHER" else "")
            if strength:
                # Avoid duplicating e.g. 'Doxolin 400' + '400 MG'
                num_tokens = re.findall(r"\d+(?:\.\d+)?", strength)
                already_has_dose = num_tokens and all(tok in brand_name for tok in num_tokens)
                dose_part = "mg" if already_has_dose else strength
                parts = [brand_name, dose_part, f"oral {form_word}" if form_word in {"tablet", "capsule"} else form_word]
                return " ".join(p for p in parts if p).strip()
            return f"{brand_name} {form_word}".strip()

        if rxnorm_name:
            return rxnorm_name
        parts = [generic_name, strength or "", (form_key or "").replace("_", " ")]
        return " ".join(p for p in parts if p).strip()
