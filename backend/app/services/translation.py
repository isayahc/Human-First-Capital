from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any


class TranslationTool:
    """Translate non-English source fields while preserving original text."""

    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY") or os.getenv("TRANSLATION_API_KEY")
        self.base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.model = (
            os.getenv("TRANSLATION_MODEL")
            or os.getenv("OPENAI_MODEL")
            or "gpt-4o-mini"
        )

    def normalize_article(
        self,
        article: dict[str, Any],
        source: dict[str, Any] | None,
    ) -> dict[str, Any]:
        source = source or {}
        normalized = dict(article)
        normalized.setdefault("source_id", source.get("id", ""))
        normalized.setdefault("source_country_code", source.get("country_code", "GLOBAL"))
        normalized.setdefault("source_country", source.get("country_name", "Global"))
        normalized.setdefault("source_language", source.get("language", "en"))
        normalized.setdefault("translation_required", bool(source.get("translation_required", False)))

        title = str(normalized.get("title") or "").strip()
        summary = str(normalized.get("summary") or "").strip()
        why = str(normalized.get("why_it_matters") or "").strip()
        evidence = normalized.get("evidence") if isinstance(normalized.get("evidence"), list) else []
        text = " ".join([title, summary, why, " ".join(str(item) for item in evidence)])
        needs_translation = (
            bool(normalized.get("translation_required"))
            or str(normalized.get("source_language") or "en").lower().startswith("zh")
            or self.contains_cjk(text)
        )

        if not needs_translation:
            normalized.setdefault("translation_status", "not_required")
            return normalized

        normalized.setdefault("original_title", title)
        normalized.setdefault("original_summary", summary)
        normalized.setdefault("translated_from", normalized.get("source_language", "zh"))

        already_translated = bool(normalized.get("original_title")) and not self.contains_cjk(title + summary)
        if already_translated:
            normalized["translation_status"] = str(normalized.get("translation_status") or "translated")
            normalized.setdefault("translator", "upstream_agent")
            return normalized

        translated = self._translate_fields(
            {
                "title": title,
                "summary": summary,
                "why_it_matters": why,
                "evidence": [str(item) for item in evidence],
            },
            source_language=str(normalized.get("source_language") or "zh"),
        )
        if translated:
            normalized["title"] = str(translated.get("title") or title).strip() or title
            normalized["summary"] = str(translated.get("summary") or summary).strip() or summary
            normalized["why_it_matters"] = str(translated.get("why_it_matters") or why).strip() or why
            translated_evidence = translated.get("evidence")
            if isinstance(translated_evidence, list):
                normalized["evidence"] = [str(item) for item in translated_evidence if str(item).strip()]
            normalized["translation_status"] = "translated"
            normalized["translator"] = "openai_compatible"
            return normalized

        normalized["translation_status"] = "translation_pending"
        normalized["translator"] = "unavailable"
        normalized["summary"] = (
            f"{normalized.get('source_country', 'International')} source; "
            "English translation is pending. Original summary: "
            f"{summary[:260]}"
        ).strip()
        return normalized

    @staticmethod
    def contains_cjk(value: str) -> bool:
        return bool(re.search(r"[\u3400-\u9fff]", value))

    def _translate_fields(
        self,
        fields: dict[str, Any],
        *,
        source_language: str,
    ) -> dict[str, Any] | None:
        if not self.api_key:
            return None
        prompt = (
            "Translate the following VC intelligence source fields into concise English. "
            "Preserve names, organizations, programs, and technical terms. "
            "Return strict JSON with keys title, summary, why_it_matters, evidence."
        )
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "source_language": source_language,
                            "fields": fields,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read(1_000_000)
        except (urllib.error.URLError, TimeoutError, ValueError):
            return None

        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            return None
