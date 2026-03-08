import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from extractor_ai import extract_invoice_data
from config import load_settings


SETTINGS = load_settings()


def test_extract_invoice_data_from_sample_text():
    text = """
ABC Traders
INVOICE
Invoice Number: INV_001
Invoice Date: 10-Jan-2025
Subtotal ?12,500
GST (0%) ?0
TOTAL AMOUNT DUE ?12,500
""".strip()

    data = extract_invoice_data(text, settings=SETTINGS, llm_client=None)

    assert data["invoice_number"] == "INV_001"
    assert data["invoice_date"] == "2025-01-10"
    assert data["vendor_name"] == "ABC Traders"
    assert data["total_amount"] == 12500.0
    assert data["tax_amount"] == 0.0
    assert data["currency"] == "INR"
    assert data["confidence"] >= 0.75


def test_extract_handles_garbled_rupee_symbol():
    text = "Invoice Number: INV_999\nTOTAL PAYABLE â‚¹8,420"
    data = extract_invoice_data(text, settings=SETTINGS, llm_client=None)
    assert data["total_amount"] == 8420.0


def test_tax_extraction_ignores_total_before_tax():
    text = """
XYZ Solutions Pvt Ltd
Invoice No: INV_002
Invoice Date: 12-Jan-2025
Total Before Tax ₹8,420
GST (0%) ₹0
TOTAL PAYABLE ₹8,420
""".strip()
    data = extract_invoice_data(text, settings=SETTINGS, llm_client=None)
    assert data["tax_amount"] == 0.0

