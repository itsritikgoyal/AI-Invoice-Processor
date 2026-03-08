from __future__ import annotations

import logging
import os

import pandas as pd

from config import load_settings
from extractor_ai import extract_invoice_data
from invoice_reader import extract_text_from_pdf
from llm_client import LLMClient
from reporter import generate_summary, save_extracted_payloads, save_results
from validator import validate_invoice

LOGGER = logging.getLogger("invoice_processor")


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )


def _validate_control_file(control_df: pd.DataFrame, required_columns: tuple[str, ...]) -> None:
    missing = set(required_columns).difference(set(control_df.columns))
    if missing:
        missing_csv = ", ".join(sorted(missing))
        raise ValueError(f"Control file missing required columns: {missing_csv}")


def _resolve_pdf_filename(row: pd.Series, invoice_id: str, pdf_name_column: str, pdf_extension: str) -> str:
    if pdf_name_column in row.index and pd.notna(row[pdf_name_column]):
        pdf_name = str(row[pdf_name_column]).strip()
        if pdf_name:
            if not pdf_name.lower().endswith(pdf_extension.lower()):
                return f"{pdf_name}{pdf_extension}"
            return pdf_name
    return f"{invoice_id}{pdf_extension}"


def main() -> None:
    _setup_logging()
    settings = load_settings()
    os.makedirs(settings.paths.output_dir, exist_ok=True)

    control_df = pd.read_csv(settings.paths.control_file)
    _validate_control_file(control_df, settings.pipeline.required_columns)

    llm_client = LLMClient(settings) if settings.llm.enable_llm_fallback else None
    if llm_client and llm_client.enabled:
        LOGGER.info("LLM fallback enabled with model=%s", settings.llm.model)
    elif settings.llm.enable_llm_fallback:
        LOGGER.info("LLM fallback requested but unavailable (missing API key/dependency)")

    results: list[dict] = []
    seen_duplicates: set[str] = set()

    for _, row in control_df.iterrows():
        invoice_id = str(row[settings.pipeline.invoice_id_column]).strip()
        expected_amount = float(row[settings.pipeline.expected_amount_column])
        expected_vendor = str(row[settings.pipeline.vendor_name_column]).strip()
        pdf_name = _resolve_pdf_filename(
            row,
            invoice_id,
            settings.pipeline.pdf_name_column,
            settings.pipeline.pdf_extension,
        )

        pdf_path = os.path.join(settings.paths.input_dir, pdf_name)
        LOGGER.info("Processing invoice_id=%s pdf_name=%s", invoice_id, pdf_name)

        if not os.path.exists(pdf_path):
            results.append(
                {
                    "invoice_id": invoice_id,
                    "status": "FAILED",
                    "reason": "PDF not found",
                    "pdf_name": pdf_name,
                    "expected_amount": expected_amount,
                    "expected_vendor": expected_vendor,
                }
            )
            continue

        try:
            text_result = extract_text_from_pdf(
                pdf_path,
                min_chars_for_direct_parse=settings.reader.min_text_chars_for_direct_parse,
                enable_ocr_fallback=settings.reader.enable_ocr_fallback,
            )

            if not text_result.text:
                results.append(
                    {
                        "invoice_id": invoice_id,
                        "status": "FAILED",
                        "reason": "No text extracted from PDF",
                        "pdf_name": pdf_name,
                        "expected_amount": expected_amount,
                        "expected_vendor": expected_vendor,
                        "read_method": text_result.method,
                        "warnings": " | ".join(text_result.warnings),
                    }
                )
                continue

            extracted_data = extract_invoice_data(text_result.text, settings=settings, llm_client=llm_client)

            validation_result = validate_invoice(
                extracted_data,
                expected_amount,
                expected_vendor,
                seen_duplicates=seen_duplicates,
                amount_tolerance=settings.validation.amount_tolerance,
                vendor_match_threshold=settings.validation.vendor_match_threshold,
                supporting_fields=settings.validation.supporting_fields,
            )

            results.append(
                {
                    "invoice_id": invoice_id,
                    "pdf_name": pdf_name,
                    "status": validation_result["status"],
                    "reason": validation_result["reason"],
                    "expected_amount": expected_amount,
                    "extracted_total": extracted_data.get("total_amount"),
                    "amount_diff": validation_result.get("amount_diff"),
                    "expected_vendor": expected_vendor,
                    "extracted_vendor": extracted_data.get("vendor_name"),
                    "vendor_similarity": validation_result.get("vendor_similarity"),
                    "invoice_number": extracted_data.get("invoice_number"),
                    "invoice_date": extracted_data.get("invoice_date"),
                    "tax_amount": extracted_data.get("tax_amount"),
                    "currency": extracted_data.get("currency"),
                    "confidence": extracted_data.get("confidence"),
                    "extraction_source": extracted_data.get("extraction_source"),
                    "read_method": text_result.method,
                    "warnings": " | ".join(text_result.warnings) if text_result.warnings else "",
                    "checks": validation_result.get("checks"),
                    "extracted_data": extracted_data,
                }
            )

        except Exception as exc:
            LOGGER.exception("Processing failed for invoice_id=%s", invoice_id)
            results.append(
                {
                    "invoice_id": invoice_id,
                    "status": "FAILED",
                    "reason": f"Unhandled error: {exc}",
                    "pdf_name": pdf_name,
                    "expected_amount": expected_amount,
                    "expected_vendor": expected_vendor,
                }
            )

    save_results(results, settings.paths.output_dir)
    save_extracted_payloads(results, settings.paths.output_dir)
    generate_summary(results, settings.paths.output_dir)

    LOGGER.info("Processing complete for %s invoices", len(results))


if __name__ == "__main__":
    main()

