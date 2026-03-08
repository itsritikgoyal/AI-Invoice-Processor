from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from config import Settings


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return

        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            return

        self._client = OpenAI(api_key=api_key, timeout=settings.llm.timeout_seconds)
        self._prompt = self._load_prompt(settings.llm.prompt_file)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def _load_prompt(self, prompt_file: str) -> str:
        path = Path(prompt_file)
        with path.open("r", encoding="utf-8") as handle:
            return handle.read().strip()

    def extract_invoice_fields(self, invoice_text: str) -> dict[str, Any] | None:
        if not self.enabled:
            return None

        clipped_text = invoice_text[: self.settings.llm.max_chars]

        response = self._client.responses.create(
            model=self.settings.llm.model,
            input=[
                {"role": "system", "content": self._prompt},
                {"role": "user", "content": clipped_text},
            ],
            temperature=0,
        )

        output_text = getattr(response, "output_text", "") or ""
        if not output_text.strip():
            return None

        try:
            data = json.loads(output_text)
        except json.JSONDecodeError:
            # Fallback for models returning surrounding text around JSON.
            start = output_text.find("{")
            end = output_text.rfind("}")
            if start == -1 or end == -1 or end <= start:
                return None
            try:
                data = json.loads(output_text[start : end + 1])
            except json.JSONDecodeError:
                return None

        if not isinstance(data, dict):
            return None

        return data

