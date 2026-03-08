from __future__ import annotations

import re
from datetime import datetime
from difflib import SequenceMatcher


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    text = value.replace("â‚¹", "?")
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return text.strip()


def normalize_vendor_name(vendor: str | None) -> str:
    text = clean_text(vendor).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    replacements = {
        "private limited": "pvt ltd",
        "pvt. ltd": "pvt ltd",
        "pvt ltd": "pvt ltd",
        "limited": "ltd",
        "enterprise": "enterprises",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def similarity_score(left: str | None, right: str | None) -> float:
    a = normalize_vendor_name(left)
    b = normalize_vendor_name(right)
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def parse_amount(raw_amount: str | None) -> float | None:
    if not raw_amount:
        return None
    cleaned = clean_text(raw_amount)
    cleaned = re.sub(r"[^0-9.,-]", "", cleaned)
    if not cleaned:
        return None

    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if all(len(part) == 3 for part in parts[1:]):
            cleaned = "".join(parts)
        else:
            cleaned = cleaned.replace(",", ".")

    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def parse_date(raw_date: str | None) -> str | None:
    if not raw_date:
        return None
    value = clean_text(raw_date)
    value = re.sub(r"\s+", " ", value)
    formats = (
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d %b %Y",
        "%d %B %Y",
    )
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None

