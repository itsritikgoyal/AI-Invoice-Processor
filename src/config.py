from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PathsConfig:
    input_dir: str
    control_file: str
    output_dir: str


@dataclass(frozen=True)
class PipelineConfig:
    required_columns: tuple[str, ...]
    invoice_id_column: str
    vendor_name_column: str
    expected_amount_column: str
    pdf_name_column: str
    pdf_extension: str


@dataclass(frozen=True)
class ReaderConfig:
    min_text_chars_for_direct_parse: int
    enable_ocr_fallback: bool


@dataclass(frozen=True)
class LLMConfig:
    enable_llm_fallback: bool
    model: str
    timeout_seconds: int
    max_chars: int
    prompt_file: str


@dataclass(frozen=True)
class ValidationConfig:
    amount_tolerance: float
    vendor_match_threshold: float
    supporting_fields: tuple[str, ...]


@dataclass(frozen=True)
class ExtractorConfig:
    ignored_headers: tuple[str, ...]
    party_blocklist_headers: tuple[str, ...]
    vendor_inline_patterns: tuple[str, ...]
    vendor_cue_pattern: str
    vendor_reject_pattern: str
    invoice_number_patterns: tuple[str, ...]
    invoice_number_reject_values: tuple[str, ...]
    invoice_date_pattern: str
    tax_label_pattern: str
    tax_exclude_pattern: str
    total_label_patterns: tuple[str, ...]
    amount_capture_pattern: str
    currency_detection: dict[str, list[str]]
    llm_min_confidence: float


@dataclass(frozen=True)
class Settings:
    paths: PathsConfig
    pipeline: PipelineConfig
    reader: ReaderConfig
    llm: LLMConfig
    validation: ValidationConfig
    extractor: ExtractorConfig


DEFAULT_CONFIG_PATH = "config/app_config.json"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _to_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _resolve_path(path_value: str, *, base_dir: Path) -> str:
    path = Path(path_value)
    if path.is_absolute():
        return str(path)
    return str((base_dir / path).resolve())


def load_settings() -> Settings:
    config_env = os.getenv("INVOICE_APP_CONFIG_PATH", DEFAULT_CONFIG_PATH)
    config_path = Path(config_env)
    if not config_path.is_absolute():
        config_path = (PROJECT_ROOT / config_path).resolve()
    raw = _load_json(config_path)
    paths_raw = raw["paths"]
    pipeline_raw = raw["pipeline"]
    reader_raw = raw["reader"]
    llm_raw = raw["llm"]
    validation_raw = raw["validation"]
    extractor_raw = raw["extractor"]

    paths = PathsConfig(
        input_dir=_resolve_path(os.getenv("INVOICE_INPUT_DIR", paths_raw["input_dir"]), base_dir=PROJECT_ROOT),
        control_file=_resolve_path(os.getenv("INVOICE_CONTROL_FILE", paths_raw["control_file"]), base_dir=PROJECT_ROOT),
        output_dir=_resolve_path(os.getenv("INVOICE_OUTPUT_DIR", paths_raw["output_dir"]), base_dir=PROJECT_ROOT),
    )

    pipeline = PipelineConfig(
        required_columns=tuple(pipeline_raw["required_columns"]),
        invoice_id_column=str(pipeline_raw["invoice_id_column"]),
        vendor_name_column=str(pipeline_raw["vendor_name_column"]),
        expected_amount_column=str(pipeline_raw["expected_amount_column"]),
        pdf_name_column=str(pipeline_raw["pdf_name_column"]),
        pdf_extension=str(pipeline_raw["pdf_extension"]),
    )

    reader = ReaderConfig(
        min_text_chars_for_direct_parse=int(
            os.getenv("MIN_TEXT_CHARS", str(reader_raw["min_text_chars_for_direct_parse"]))
        ),
        enable_ocr_fallback=_to_bool(os.getenv("ENABLE_OCR_FALLBACK"), bool(reader_raw["enable_ocr_fallback"])),
    )

    llm = LLMConfig(
        enable_llm_fallback=_to_bool(os.getenv("ENABLE_LLM_FALLBACK"), bool(llm_raw["enable_llm_fallback"])),
        model=os.getenv("OPENAI_MODEL", llm_raw["model"]),
        timeout_seconds=int(os.getenv("OPENAI_TIMEOUT_SECONDS", str(llm_raw["timeout_seconds"]))),
        max_chars=int(os.getenv("OPENAI_MAX_TEXT_CHARS", str(llm_raw["max_chars"]))),
        prompt_file=_resolve_path(os.getenv("OPENAI_PROMPT_FILE", llm_raw["prompt_file"]), base_dir=PROJECT_ROOT),
    )

    validation = ValidationConfig(
        amount_tolerance=float(os.getenv("AMOUNT_TOLERANCE", str(validation_raw["amount_tolerance"]))),
        vendor_match_threshold=float(
            os.getenv("VENDOR_MATCH_THRESHOLD", str(validation_raw["vendor_match_threshold"]))
        ),
        supporting_fields=tuple(validation_raw["supporting_fields"]),
    )

    extractor = ExtractorConfig(
        ignored_headers=tuple(extractor_raw["ignored_headers"]),
        party_blocklist_headers=tuple(extractor_raw["party_blocklist_headers"]),
        vendor_inline_patterns=tuple(extractor_raw["vendor_inline_patterns"]),
        vendor_cue_pattern=str(extractor_raw["vendor_cue_pattern"]),
        vendor_reject_pattern=str(extractor_raw["vendor_reject_pattern"]),
        invoice_number_patterns=tuple(extractor_raw["invoice_number_patterns"]),
        invoice_number_reject_values=tuple(extractor_raw["invoice_number_reject_values"]),
        invoice_date_pattern=str(extractor_raw["invoice_date_pattern"]),
        tax_label_pattern=str(extractor_raw["tax_label_pattern"]),
        tax_exclude_pattern=str(extractor_raw["tax_exclude_pattern"]),
        total_label_patterns=tuple(extractor_raw["total_label_patterns"]),
        amount_capture_pattern=str(extractor_raw["amount_capture_pattern"]),
        currency_detection={k: list(v) for k, v in extractor_raw["currency_detection"].items()},
        llm_min_confidence=float(extractor_raw["llm_min_confidence"]),
    )

    return Settings(
        paths=paths,
        pipeline=pipeline,
        reader=reader,
        llm=llm,
        validation=validation,
        extractor=extractor,
    )
