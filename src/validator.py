from __future__ import annotations

from typing import Any

from utils import similarity_score


def build_duplicate_key(extracted_data: dict[str, Any]) -> str | None:
    invoice_number = extracted_data.get("invoice_number")
    if invoice_number:
        return f"invoice_number::{str(invoice_number).strip().lower()}"

    vendor = (extracted_data.get("vendor_name") or "").strip().lower()
    total = extracted_data.get("total_amount")
    date = (extracted_data.get("invoice_date") or "").strip().lower()
    if vendor and total is not None and date:
        return f"vendor_amount_date::{vendor}::{total}::{date}"

    return None


def validate_invoice(
    extracted_data: dict[str, Any],
    expected_amount: float,
    expected_vendor: str,
    seen_duplicates: set[str],
    amount_tolerance: float = 10.0,
    vendor_match_threshold: float = 0.72,
    supporting_fields: tuple[str, ...] = ("invoice_number", "invoice_date"),
) -> dict[str, Any]:
    reasons: list[str] = []
    checks: dict[str, Any] = {}

    total_amount = extracted_data.get("total_amount")
    if total_amount is None:
        return {
            "status": "REVIEW",
            "reason": "Amount not extracted",
            "amount_diff": None,
            "vendor_similarity": 0.0,
            "checks": {"amount_check": "missing"},
        }

    amount_diff = abs(float(total_amount) - float(expected_amount))
    checks["amount_check"] = "pass" if amount_diff <= amount_tolerance else "fail"

    vendor_similarity = similarity_score(extracted_data.get("vendor_name"), expected_vendor)
    checks["vendor_check"] = "pass" if vendor_similarity >= vendor_match_threshold else "fail"

    duplicate_key = build_duplicate_key(extracted_data)
    checks["duplicate_check"] = "pass"
    if duplicate_key:
        if duplicate_key in seen_duplicates:
            checks["duplicate_check"] = "fail"
            reasons.append("Duplicate invoice detected")
        else:
            seen_duplicates.add(duplicate_key)

    if checks["amount_check"] == "fail":
        reasons.append("Amount mismatch")

    if checks["duplicate_check"] == "fail" or checks["amount_check"] == "fail":
        return {
            "status": "FAILED",
            "reason": "; ".join(reasons),
            "amount_diff": round(amount_diff, 2),
            "vendor_similarity": round(vendor_similarity, 3),
            "checks": checks,
        }

    missing_supporting_fields = []
    for field in supporting_fields:
        if not extracted_data.get(field):
            missing_supporting_fields.append(field)

    if checks["vendor_check"] == "fail" or missing_supporting_fields:
        if checks["vendor_check"] == "fail":
            reasons.append("Vendor mismatch")
        if missing_supporting_fields:
            reasons.append(f"Missing fields: {', '.join(missing_supporting_fields)}")
        return {
            "status": "REVIEW",
            "reason": "; ".join(reasons),
            "amount_diff": round(amount_diff, 2),
            "vendor_similarity": round(vendor_similarity, 3),
            "checks": checks,
        }

    return {
        "status": "SUCCESS",
        "reason": "Validated",
        "amount_diff": round(amount_diff, 2),
        "vendor_similarity": round(vendor_similarity, 3),
        "checks": checks,
    }

