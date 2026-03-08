import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from validator import build_duplicate_key, validate_invoice


def test_validate_invoice_success():
    extracted = {
        "invoice_number": "INV_001",
        "invoice_date": "2025-01-10",
        "vendor_name": "ABC Traders",
        "total_amount": 12500.0,
    }
    result = validate_invoice(
        extracted,
        expected_amount=12500.0,
        expected_vendor="ABC Traders",
        seen_duplicates=set(),
    )
    assert result["status"] == "SUCCESS"


def test_validate_invoice_amount_mismatch_fails():
    extracted = {
        "invoice_number": "INV_001",
        "invoice_date": "2025-01-10",
        "vendor_name": "ABC Traders",
        "total_amount": 14000.0,
    }
    result = validate_invoice(
        extracted,
        expected_amount=12500.0,
        expected_vendor="ABC Traders",
        seen_duplicates=set(),
    )
    assert result["status"] == "FAILED"
    assert "Amount mismatch" in result["reason"]


def test_duplicate_detection_fails_second_invoice():
    extracted = {
        "invoice_number": "INV_001",
        "invoice_date": "2025-01-10",
        "vendor_name": "ABC Traders",
        "total_amount": 12500.0,
    }
    seen = set()

    first = validate_invoice(extracted, 12500.0, "ABC Traders", seen)
    second = validate_invoice(extracted, 12500.0, "ABC Traders", seen)

    assert first["status"] == "SUCCESS"
    assert second["status"] == "FAILED"
    assert "Duplicate invoice detected" in second["reason"]


def test_build_duplicate_key_fallback_path():
    extracted = {
        "invoice_number": None,
        "invoice_date": "2025-01-10",
        "vendor_name": "ABC Traders",
        "total_amount": 12500.0,
    }
    key = build_duplicate_key(extracted)
    assert key == "vendor_amount_date::abc traders::12500.0::2025-01-10"

