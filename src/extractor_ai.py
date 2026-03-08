from __future__ import annotations

import re
from typing import Any

from config import Settings
from llm_client import LLMClient
from utils import clean_text, parse_amount, parse_date


def _first_meaningful_line(invoice_text: str, settings: Settings) -> str | None:
    ignored_headers = {header.upper() for header in settings.extractor.ignored_headers}
    for line in invoice_text.splitlines():
        cleaned = clean_text(line)
        if not cleaned:
            continue
        if cleaned.upper() in ignored_headers:
            continue
        if cleaned == "#ERROR!":
            continue
        return cleaned
    return None


def _extract_vendor_from_cues(text: str, settings: Settings) -> str | None:
    lines = [clean_text(line) for line in text.splitlines()]
    lines = [line for line in lines if line]
    blocked = {header.upper() for header in settings.extractor.party_blocklist_headers}

    for line in lines:
        if line.upper() in blocked:
            continue
        for pattern in settings.extractor.vendor_inline_patterns:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                candidate = clean_text(match.group(1))
                if candidate and not re.search(settings.extractor.vendor_reject_pattern, candidate, re.IGNORECASE):
                    return candidate

    for index, line in enumerate(lines):
        if re.search(settings.extractor.vendor_cue_pattern, line, re.IGNORECASE):
            if line.upper() in blocked:
                continue
            if index + 1 < len(lines):
                candidate = clean_text(lines[index + 1])
                if candidate and not re.search(settings.extractor.vendor_reject_pattern, candidate, re.IGNORECASE):
                    return candidate

    return None


def _extract_invoice_number(text: str, settings: Settings) -> str | None:
    primary_pattern = settings.extractor.invoice_number_patterns[0]
    for line in text.splitlines():
        match = re.search(primary_pattern, line, re.IGNORECASE)
        if not match:
            continue

        candidate = match.group(1).strip()
        if candidate.upper() in {v.upper() for v in settings.extractor.invoice_number_reject_values}:
            continue
        if re.search(r"\d", candidate):
            return candidate

    for fallback_pattern in settings.extractor.invoice_number_patterns[1:]:
        fallback = re.search(fallback_pattern, text, re.IGNORECASE)
        if fallback:
            return fallback.group(1).strip()

    return None


def _extract_invoice_date(text: str, settings: Settings) -> str | None:
    match = re.search(settings.extractor.invoice_date_pattern, text, re.IGNORECASE)
    if not match:
        return None
    return parse_date(match.group(1))


def _extract_tax_amount(text: str, settings: Settings) -> float | None:
    capture = settings.extractor.amount_capture_pattern
    for line in text.splitlines():
        if not re.search(settings.extractor.tax_label_pattern, line, re.IGNORECASE):
            continue
        if re.search(settings.extractor.tax_exclude_pattern, line, re.IGNORECASE):
            continue
        amount_match = re.search(rf"{capture}\s*$", line)
        if not amount_match:
            continue
        amount = parse_amount(amount_match.group(1))
        if amount is not None:
            return amount
    return None


def _extract_total_amount(text: str, settings: Settings) -> float | None:
    capture = settings.extractor.amount_capture_pattern
    lines = text.splitlines()
    for label_pattern in settings.extractor.total_label_patterns:
        for line in lines:
            if not re.search(label_pattern, line, re.IGNORECASE):
                continue
            amount_match = re.search(rf"{capture}\s*$", line)
            if not amount_match:
                continue
            amount = parse_amount(amount_match.group(1))
            if amount is not None:
                return amount
    return None


def _extract_currency(text: str, settings: Settings) -> str:
    upper_text = text.upper()
    for currency_code, markers in settings.extractor.currency_detection.items():
        for marker in markers:
            if marker.upper() in upper_text:
                return currency_code
    return "UNKNOWN"


def _base_confidence(data: dict[str, Any]) -> float:
    score = 0.2
    if data.get("total_amount") is not None:
        score += 0.35
    if data.get("vendor_name"):
        score += 0.2
    if data.get("invoice_number"):
        score += 0.15
    if data.get("invoice_date"):
        score += 0.1
    return min(score, 0.99)


def _normalize_llm_output(llm_data: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    normalized["invoice_number"] = clean_text(str(llm_data.get("invoice_number") or "")) or None
    normalized["invoice_date"] = parse_date(str(llm_data.get("invoice_date") or ""))
    normalized["vendor_name"] = clean_text(str(llm_data.get("vendor_name") or "")) or None
    normalized["total_amount"] = parse_amount(str(llm_data.get("total_amount") or ""))
    normalized["tax_amount"] = parse_amount(str(llm_data.get("tax_amount") or ""))
    normalized["currency"] = clean_text(str(llm_data.get("currency") or "")).upper() or None

    confidence = llm_data.get("confidence")
    try:
        normalized["confidence"] = float(confidence) if confidence is not None else None
    except (TypeError, ValueError):
        normalized["confidence"] = None

    return normalized


def _should_use_llm(extracted: dict[str, Any], settings: Settings) -> bool:
    missing_core = extracted.get("total_amount") is None or not extracted.get("vendor_name")
    low_confidence = float(extracted.get("confidence", 0)) < settings.extractor.llm_min_confidence
    return missing_core or low_confidence


def extract_invoice_data(
    invoice_text: str,
    settings: Settings,
    llm_client: LLMClient | None = None,
) -> dict[str, Any]:
    cleaned_text = clean_text(invoice_text)

    extracted: dict[str, Any] = {
        "invoice_number": _extract_invoice_number(cleaned_text, settings),
        "invoice_date": _extract_invoice_date(cleaned_text, settings),
        "vendor_name": _extract_vendor_from_cues(cleaned_text, settings)
        or _first_meaningful_line(cleaned_text, settings),
        "total_amount": _extract_total_amount(cleaned_text, settings),
        "tax_amount": _extract_tax_amount(cleaned_text, settings),
        "currency": _extract_currency(cleaned_text, settings),
        "confidence": None,
        "extraction_source": "regex",
    }
    extracted["confidence"] = _base_confidence(extracted)

    if llm_client and llm_client.enabled and _should_use_llm(extracted, settings):
        llm_raw = llm_client.extract_invoice_fields(cleaned_text)
        if llm_raw:
            llm_data = _normalize_llm_output(llm_raw)
            for key in ("invoice_number", "invoice_date", "vendor_name", "total_amount", "tax_amount", "currency"):
                if extracted.get(key) in (None, "", "UNKNOWN") and llm_data.get(key) not in (None, ""):
                    extracted[key] = llm_data[key]

            llm_conf = llm_data.get("confidence")
            if isinstance(llm_conf, float):
                extracted["confidence"] = max(float(extracted["confidence"]), min(llm_conf, 0.99))
            extracted["extraction_source"] = "regex+llm"

    return extracted
