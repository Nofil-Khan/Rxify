"""Read-Only Fulfillment Queue, Ticket Detail & Patient History Queries."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence
import psycopg2.extras

from database.db import get_conn

_DETAIL_DATE_FIELDS = (
    "estimated_ready_at",
    "ready_at",
    "dispensed_at",
    "created_at",
    "issue_date",
    "patient_dob",
    "reconsultation_at",
    "verified_at",
)

_QUEUE_DATE_FIELDS = ("estimated_ready_at", "created_at")

_REQUEST_DETAIL_SELECT = """
    SELECT
        req.request_id,
        req.prescription_id,
        req.dispensary_id,
        d.name              AS dispensary_name,
        d.location          AS dispensary_location,
        req.patient_id,
        pt.patient_code,
        u.full_name         AS patient_name,
        u.email             AS patient_email,
        u.phone             AS patient_phone,
        pt.date_of_birth    AS patient_dob,
        u.gender            AS patient_gender,
        rx.issue_date,
        rx.diagnosis,
        rx.notes            AS prescription_notes,
        doc_u.full_name     AS doctor_name,
        doc.specialization  AS doctor_specialty,
        req.status,
        req.estimated_ready_at,
        req.ready_at,
        req.dispensed_at,
        req.pickup_code,
        req.notes,
        req.pharmacist_notes,
        req.reconsultation_reason,
        req.reconsultation_target,
        req.reconsultation_at,
        req.verified_by_user_id,
        req.verified_at,
        req.verification_signature,
        req.verification_checklist,
        verif_u.full_name   AS verified_by_name,
        req.created_at,
        COALESCE(
            (
                SELECT json_agg(
                    json_build_object(
                        'item_id', item.item_id,
                        'prescription_medicine_id', item.prescription_medicine_id,
                        'medicine_id', item.medicine_id,
                        'prescribed_medicine_name', pm.name,
                        'dosage', pm.dosage,
                        'frequency', pm.frequency,
                        'duration', pm.duration,
                        'instructions', pm.instructions,
                        'generic_name', m.generic_name,
                        'brand_name', m.brand_name,
                        'strength', m.strength,
                        'form', m.form,
                        'required_quantity', item.required_quantity,
                        'dispensed_quantity', item.dispensed_quantity,
                        'availability_status', item.availability_status,
                        'reserved', item.reserved,
                        'reconsultation_needed', COALESCE(item.reconsultation_needed, FALSE),
                        'reconsultation_notes', item.reconsultation_notes,
                        'suggested_substitute_id', item.suggested_substitute_id,
                        'substitute_name', sub_m.generic_name,
                        'substitute_brand', sub_m.brand_name,
                        'substitute_strength', sub_m.strength,
                        'substitute_form', sub_m.form::TEXT
                    ) ORDER BY item.item_id ASC
                )
                FROM dispensary_request_item item
                JOIN prescription_medicine pm ON pm.prescription_medicine_id = item.prescription_medicine_id
                LEFT JOIN medicine m ON m.medicine_id = item.medicine_id
                LEFT JOIN medicine sub_m ON sub_m.medicine_id = item.suggested_substitute_id
                WHERE item.request_id = req.request_id
            ),
            '[]'::json
        ) AS items
    FROM dispensary_request req
    JOIN dispensary d ON d.dispensary_id = req.dispensary_id
    JOIN patient pt   ON pt.patient_id   = req.patient_id
    JOIN users u      ON u.user_id       = pt.user_id
    JOIN prescription rx ON rx.prescription_id = req.prescription_id
    LEFT JOIN doctor doc    ON doc.doctor_id   = rx.doctor_id
    LEFT JOIN users doc_u   ON doc_u.user_id   = doc.user_id
    LEFT JOIN users verif_u ON verif_u.user_id = req.verified_by_user_id
"""


def stringify_dates(record: Dict[str, Any], keys: Iterable[str]) -> Dict[str, Any]:
    """Convert non-null date/timestamp fields to strings for JSON serialization."""
    for key in keys:
        if record.get(key):
            record[key] = str(record[key])
    return record


def _fetch_request_details(
    where_clause: str,
    params: Sequence[Any],
    order_by: str = "",
) -> List[Dict[str, Any]]:
    """Execute the canonical nested ticket query shared across dispensary and patient views."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(f"{_REQUEST_DETAIL_SELECT} WHERE {where_clause} {order_by}", tuple(params))
            return [stringify_dates(dict(row), _DETAIL_DATE_FIELDS) for row in cur.fetchall()]


def get_dispensary_queue(dispensary_id: int, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve FIFO chronological order queue for a dispensary, optionally filtered by status."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            where_extra = ""
            params: list[Any] = [dispensary_id]
            if status_filter and status_filter.upper() != "ALL":
                where_extra = "AND req.status = %s"
                params.append(status_filter.upper())

            cur.execute(
                f"""
                SELECT
                    req.request_id, req.prescription_id, req.patient_id,
                    u.full_name         AS patient_name,
                    pt.patient_code,
                    req.status, req.estimated_ready_at, req.pickup_code,
                    req.notes, req.pharmacist_notes,
                    req.reconsultation_reason, req.reconsultation_target, req.reconsultation_at,
                    req.verified_by_user_id, req.verified_at, req.verification_signature, req.verification_checklist,
                    verif_u.full_name   AS verified_by_name,
                    req.created_at,
                    COUNT(item.item_id) AS total_items
                FROM dispensary_request req
                JOIN patient pt  ON pt.patient_id = req.patient_id
                JOIN users   u   ON u.user_id     = pt.user_id
                LEFT JOIN users verif_u ON verif_u.user_id = req.verified_by_user_id
                LEFT JOIN dispensary_request_item item ON item.request_id = req.request_id
                WHERE req.dispensary_id = %s {where_extra}
                GROUP BY req.request_id, u.full_name, pt.patient_code, verif_u.full_name
                ORDER BY req.created_at ASC
                """,
                params,
            )
            return [stringify_dates(dict(row), _QUEUE_DATE_FIELDS) for row in cur.fetchall()]


def get_request_detail(dispensary_id: Optional[int], request_id: int) -> Optional[Dict[str, Any]]:
    """Load the full clinical, demographic, and line-item graph for one fulfillment ticket."""
    where_clause = "req.request_id = %s AND req.dispensary_id = %s" if dispensary_id else "req.request_id = %s"
    params = (request_id, dispensary_id) if dispensary_id else (request_id,)
    results = _fetch_request_details(where_clause, params)
    return results[0] if results else None


def get_patient_dispensary_requests(patient_id: int) -> List[Dict[str, Any]]:
    """Fetch reverse-chronological fulfillment orders and pickup codes for a patient."""
    return _fetch_request_details("req.patient_id = %s", (patient_id,), order_by="ORDER BY req.created_at DESC")

