"""Transactional Inventory Stock Reservation, Release, Deduction & Equivalence Helpers.

Provides row-locked (`FOR UPDATE`) operations on `inventory_dispensary_stock` paired
with immutable audit entries in `inventory_transaction`, plus canonical `(salt, strength, form)`
matching across duplicate catalog IDs and bioequivalent brands.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import psycopg2.extras

from services.medicine_recognition.normalizer import ClinicalNormalizer
from services.medicine_recognition.synonyms import SynonymBridge


def _canonical_salt(name: Optional[str]) -> str:
    """Normalize a generic drug name through the international synonym bridge."""
    if not name:
        return ""
    clean = " ".join(name.strip().lower().split())
    return (SynonymBridge.resolve_synonym(clean) or clean).lower()


def find_stocked_equivalent(
    cur: psycopg2.extras.RealDictCursor,
    dispensary_id: int,
    medicine_id: Optional[int],
    required_qty: int = 1,
    include_other_brands: bool = True,
) -> Optional[Dict[str, Any]]:
    """Resolve shelf stock at `dispensary_id` for `medicine_id` or an exact salt+strength+form match.

    Search order:
      1. Exact `medicine_id` in `inventory_dispensary_stock`.
      2. Duplicate catalog row with identical canonical generic salt, strength, form, and brand.
      3. (If `include_other_brands=True`) Bioequivalent alternative brand with identical
         canonical generic salt, strength, and form.
    """
    if not medicine_id:
        return None

    cur.execute(
        """
        SELECT (inv.available_quantity - inv.reserved_quantity) AS free_stock,
               m.medicine_id, m.generic_name, m.brand_name, m.strength, m.form::TEXT AS form
        FROM inventory_dispensary_stock inv
        
        JOIN medicine m ON m.medicine_id = inv.medicine_id
        WHERE inv.dispensary_id = %s AND inv.medicine_id = %s
        """,
        (dispensary_id, medicine_id),
    )
    exact = cur.fetchone()
    if exact and (exact["free_stock"] or 0) >= max(1, required_qty):
        return {**dict(exact), "is_substitute": False, "is_duplicate_sku": False}

    # Fetch target medicine clinical spec
    cur.execute(
        "SELECT medicine_id, generic_name, brand_name, strength, form::TEXT AS form FROM medicine WHERE medicine_id = %s",
        (medicine_id,),
    )
    target = cur.fetchone()
    if not target or not target["generic_name"]:
        return None

    target_salt = _canonical_salt(target["generic_name"])
    target_strength = target["strength"]
    target_form = target["form"]
    target_brand = (target.get("brand_name") or "").strip().lower()

    # Load all stocked items at this dispensary matching canonical salt (or raw generic name)
    cur.execute(
        """
        SELECT (inv.available_quantity - inv.reserved_quantity) AS free_stock,
               m.medicine_id, m.generic_name, m.brand_name, m.strength, m.form::TEXT AS form
        FROM inventory_dispensary_stock inv
        JOIN medicine m ON m.medicine_id = inv.medicine_id
        WHERE inv.dispensary_id = %s
          AND (inv.available_quantity - inv.reserved_quantity) > 0
          AND (LOWER(m.generic_name) = %s OR LOWER(m.generic_name) = %s)
        ORDER BY (inv.available_quantity - inv.reserved_quantity) DESC, m.medicine_id ASC
        """,
        (dispensary_id, target["generic_name"].strip().lower(), target_salt),
    )
    candidates: List[Dict[str, Any]] = []
    for row in cur.fetchall():
        cand_salt = _canonical_salt(row["generic_name"])
        if cand_salt != target_salt:
            continue
        if not ClinicalNormalizer.strengths_match(target_strength, row["strength"]):
            continue
        if not ClinicalNormalizer.forms_match(target_form, row["form"]):
            continue
        candidates.append(dict(row))

    if not candidates:
        return None

    # Prefer exact duplicate SKU (same brand + salt + strength + form) over cross-brand substitute
    for c in candidates:
        if (c["free_stock"] or 0) >= max(1, required_qty):
            c_brand = (c.get("brand_name") or "").strip().lower()
            if target_brand and c_brand == target_brand:
                return {**c, "is_substitute": False, "is_duplicate_sku": True}

    if include_other_brands:
        for c in candidates:
            if (c["free_stock"] or 0) >= max(1, required_qty):
                return {**c, "is_substitute": True, "is_duplicate_sku": False}

    return None


def validate_substitute_equivalence(
    cur: psycopg2.extras.RealDictCursor,
    original_medicine_id: Optional[int],
    substitute_medicine_id: int,
) -> None:
    """Assert that `substitute_medicine_id` has the same active salt, strength, and form as `original_medicine_id`."""
    if not original_medicine_id or original_medicine_id == substitute_medicine_id:
        return

    cur.execute(
        "SELECT medicine_id, generic_name, strength, form::TEXT AS form FROM medicine WHERE medicine_id IN (%s, %s)",
        (original_medicine_id, substitute_medicine_id),
    )
    by_id = {r["medicine_id"]: dict(r) for r in cur.fetchall()}
    orig = by_id.get(original_medicine_id)
    sub = by_id.get(substitute_medicine_id)
    if not orig or not sub:
        raise ValueError("Original or substitute medicine does not exist in catalog.")

    if orig.get("generic_name") and sub.get("generic_name"):
        if _canonical_salt(orig["generic_name"]) != _canonical_salt(sub["generic_name"]):
            raise ValueError(
                f"Clinical mismatch: cannot substitute '{orig['generic_name']}' with '{sub['generic_name']}'."
            )

    if orig.get("strength") and sub.get("strength"):
        if not ClinicalNormalizer.strengths_match(orig["strength"], sub["strength"]):
            raise ValueError(
                f"Strength mismatch: prescribed '{orig['strength']}' cannot be substituted with '{sub['strength']}'."
            )

    if orig.get("form") and sub.get("form"):
        if not ClinicalNormalizer.forms_match(orig["form"], sub["form"]):
            raise ValueError(
                f"Form mismatch: prescribed '{orig['form']}' cannot be substituted with '{sub['form']}'."
            )


def reserve_stock(
    cur: psycopg2.extras.RealDictCursor,
    dispensary_id: int,
    medicine_id: Optional[int],
    qty: int,
    request_id: int,
    txn_note: str,
) -> bool:
    """Lock the shelf row and reserve `qty` units if sufficient free stock exists."""
    if not medicine_id or qty <= 0:
        return False

    cur.execute(
        """
        SELECT inventory_id, (available_quantity - reserved_quantity) AS free_stock
        FROM inventory_dispensary_stock
        WHERE dispensary_id = %s AND medicine_id = %s
        FOR UPDATE
        """,
        (dispensary_id, medicine_id),
    )
    inv = cur.fetchone()
    if not inv or (inv["free_stock"] or 0) < qty:
        return False

    cur.execute(
        """
        UPDATE inventory_dispensary_stock
        SET reserved_quantity = reserved_quantity + %s, updated_at = NOW()
        WHERE inventory_id = %s
        """,
        (qty, inv["inventory_id"]),
    )
    cur.execute(
        """
        INSERT INTO inventory_transaction (
            inventory_id, dispensary_id, medicine_id, txn_type, quantity, reference_id, notes
        ) VALUES (%s, %s, %s, 'MEDICINE_RESERVED', %s, %s, %s)
        """,
        (inv["inventory_id"], dispensary_id, medicine_id, qty, request_id, txn_note),
    )
    return True


def release_stock(
    cur: psycopg2.extras.RealDictCursor,
    dispensary_id: int,
    medicine_id: Optional[int],
    qty: int,
    request_id: int,
    txn_note: str,
) -> None:
    """Decrement `reserved_quantity` for one medicine and log RESERVATION_CANCELLED."""
    if not medicine_id or qty <= 0:
        return

    cur.execute(
        """
        UPDATE inventory_dispensary_stock
        SET reserved_quantity = GREATEST(0, reserved_quantity - %s), updated_at = NOW()
        WHERE dispensary_id = %s AND medicine_id = %s
        RETURNING inventory_id
        """,
        (qty, dispensary_id, medicine_id),
    )
    inv_row = cur.fetchone()
    if inv_row:
        cur.execute(
            """
            INSERT INTO inventory_transaction (
                inventory_id, dispensary_id, medicine_id, txn_type, quantity, reference_id, notes
            ) VALUES (%s, %s, %s, 'RESERVATION_CANCELLED', %s, %s, %s)
            """,
            (inv_row["inventory_id"], dispensary_id, medicine_id, qty, request_id, txn_note),
        )


def release_all_reservations(
    cur: psycopg2.extras.RealDictCursor,
    dispensary_id: int,
    request_id: int,
    txn_note: str,
) -> None:
    """Release every held reservation belonging to a fulfillment request."""
    cur.execute(
        """
        SELECT medicine_id, suggested_substitute_id,
               COALESCE(dispensed_quantity, required_quantity) AS held_qty
        FROM dispensary_request_item
        WHERE request_id = %s AND reserved = TRUE
        """,
        (request_id,),
    )
    for item in cur.fetchall():
        held_med_id = item["suggested_substitute_id"] or item["medicine_id"]
        release_stock(cur, dispensary_id, held_med_id, item["held_qty"], request_id, txn_note)


def deduct_dispensed_stock(
    cur: psycopg2.extras.RealDictCursor,
    dispensary_id: int,
    medicine_id: Optional[int],
    qty: int,
    was_reserved: bool,
    request_id: int,
) -> None:
    """Permanently deduct physical stock upon handover and clear any reservation hold."""
    if not medicine_id or qty <= 0:
        return

    cur.execute(
        """
        SELECT inventory_id, available_quantity, reserved_quantity
        FROM inventory_dispensary_stock
        WHERE dispensary_id = %s AND medicine_id = %s
        FOR UPDATE
        """,
        (dispensary_id, medicine_id),
    )
    inv = cur.fetchone()
    if not inv:
        return

    new_avail = max(0, inv["available_quantity"] - qty)
    new_res = max(0, inv["reserved_quantity"] - (qty if was_reserved else 0))

    cur.execute(
        """
        UPDATE inventory_dispensary_stock
        SET available_quantity = %s, reserved_quantity = %s, updated_at = NOW()
        WHERE inventory_id = %s
        """,
        (new_avail, new_res, inv["inventory_id"]),
    )
    cur.execute(
        """
        INSERT INTO inventory_transaction (
            inventory_id, dispensary_id, medicine_id, txn_type, quantity, reference_id, notes
        ) VALUES (%s, %s, %s, 'MEDICINE_DISPENSED', %s, %s, 'Dispensed to patient')
        """,
        (inv["inventory_id"], dispensary_id, medicine_id, qty, request_id),
    )
