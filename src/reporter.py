from __future__ import annotations

import json
import os
from collections import Counter
from typing import Any

import pandas as pd


def save_results(results: list[dict[str, Any]], output_dir: str) -> str:
    path = os.path.join(output_dir, "results.csv")
    df = pd.DataFrame(results)
    df.to_csv(path, index=False)
    return path


def save_extracted_payloads(results: list[dict[str, Any]], output_dir: str) -> None:
    extracted_dir = os.path.join(output_dir, "extracted")
    os.makedirs(extracted_dir, exist_ok=True)

    for row in results:
        invoice_id = row.get("invoice_id", "unknown")
        payload = row.get("extracted_data")
        if not payload:
            continue
        file_path = os.path.join(extracted_dir, f"{invoice_id}.json")
        with open(file_path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)


def generate_summary(results: list[dict[str, Any]], output_dir: str) -> str:
    total = len(results)
    status_counter = Counter(r.get("status", "UNKNOWN") for r in results)
    non_success_reasons = [
        r.get("reason", "Unknown")
        for r in results
        if r.get("status") in {"FAILED", "REVIEW"}
    ]
    reason_counter = Counter(non_success_reasons)

    summary = {
        "total_invoices": total,
        "success": status_counter.get("SUCCESS", 0),
        "failed": status_counter.get("FAILED", 0),
        "review": status_counter.get("REVIEW", 0),
        "success_rate": round((status_counter.get("SUCCESS", 0) / total) * 100, 2) if total else 0.0,
        "top_failure_reason": reason_counter.most_common(1)[0][0] if reason_counter else "None",
    }

    path = os.path.join(output_dir, "summary.csv")
    pd.DataFrame([summary]).to_csv(path, index=False)
    return path

