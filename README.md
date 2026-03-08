# Intelligent Invoice Processing Pipeline (OCR + LLM)

Production-style invoice validation project built for practice and portfolio showcase.
It processes invoice PDFs in batch, extracts key fields using deterministic parsing with OCR/LLM fallback, validates against control data, and generates audit-ready outputs.

## Why This Project

This project demonstrates:
- real-world document processing pipeline design
- config-driven architecture (minimal hardcoding)
- OCR integration for scanned PDFs
- LLM fallback for hard parsing cases
- validation, reporting, and test coverage

## Core Capabilities

- Batch processing from control CSV.
- File resolution using `pdf_name` (with `invoice_id + extension` fallback).
- Text extraction via `pdfplumber`.
- OCR fallback via `pypdfium2 + pytesseract` for scanned/image invoices.
- Extraction of:
  - `invoice_number`
  - `invoice_date`
  - `vendor_name`
  - `total_amount`
  - `tax_amount`
  - `currency`
  - `confidence`
- Optional OpenAI fallback when regex extraction is low-confidence/missing.
- Validation checks:
  - amount tolerance
  - vendor similarity
  - duplicate detection
- Output artifacts:
  - `output/results.csv`
  - `output/summary.csv`
  - `output/extracted/<invoice_id>.json`

## Tech Stack

- Python
- pandas
- pdfplumber
- pypdfium2
- pytesseract
- OpenAI API (optional)
- pytest

## Project Structure

- `src/main.py` - pipeline orchestration
- `src/config.py` - settings loader (JSON + env overrides)
- `src/invoice_reader.py` - PDF + OCR text extraction
- `src/extractor_ai.py` - deterministic extraction + LLM merge
- `src/llm_client.py` - OpenAI client
- `src/validator.py` - validation logic
- `src/reporter.py` - result/summary generation
- `config/app_config.json` - centralized runtime configuration
- `config/prompts/invoice_extraction_prompt.txt` - LLM prompt file
- `tests/` - unit tests

## Configuration-Driven Design

All operational behavior is configurable from:
- `config/app_config.json`
- `config/prompts/invoice_extraction_prompt.txt`

You can tune paths, column mappings, regex cues, thresholds, fallback behavior, and LLM prompt without changing business logic code.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### OCR prerequisite

Install Tesseract and verify:

```bash
tesseract --version
```

## Environment Variables (Optional)

- `INVOICE_APP_CONFIG_PATH`
- `INVOICE_INPUT_DIR`
- `INVOICE_CONTROL_FILE`
- `INVOICE_OUTPUT_DIR`
- `MIN_TEXT_CHARS`
- `ENABLE_OCR_FALLBACK`
- `ENABLE_LLM_FALLBACK`
- `AMOUNT_TOLERANCE`
- `VENDOR_MATCH_THRESHOLD`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `OPENAI_TIMEOUT_SECONDS`
- `OPENAI_MAX_TEXT_CHARS`
- `OPENAI_PROMPT_FILE`

## Input Contract

`input/control.csv` should include:
- `invoice_id`
- `vendor_name`
- `expected_amount`
- `pdf_name` (recommended)

Resolution logic:
- if `pdf_name` exists, file is read from `input/invoices/<pdf_name>`
- else fallback is `input/invoices/<invoice_id><pdf_extension>`

## Run

```bash
python src/main.py
```

## Tests

```bash
python -m pytest -q
```

## Resume-Ready Highlights

- Built an end-to-end invoice automation system with OCR + LLM fallback.
- Designed config-driven extraction/validation to reduce hardcoded logic.
- Implemented deterministic + AI hybrid parsing strategy with confidence gating.
- Added duplicate checks, tolerance-based validation, and structured reporting.
- Wrote automated tests to validate parsing and validation behavior.

## Security Notes

- API keys are read from environment variables only.
- No credentials are hardcoded in source files.
- `.gitignore` excludes generated outputs, caches, and common sensitive files.

## GitHub Showcase Checklist

1. Commit source, config, prompt, tests, and README.
2. Do not commit secrets.
3. Push to `main` branch.
4. (Optional) add GitHub Actions CI to run `pytest`.
