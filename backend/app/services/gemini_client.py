"""Unified Google Gemini REST client for NyayaSaathi.
Powers Digital Advocate chat, consultation drafting, document Vision OCR,
smart classification & field extraction, multilingual explanations,
6-role Courtroom Simulation, student grievance drafts, and govt order clause extraction."""

from __future__ import annotations

import base64
import json
import re
from typing import Any, Optional

import requests

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER

_DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite-preview",
    "gemini-flash-lite-latest",
]


def is_gemini_enabled() -> bool:
    return LLM_PROVIDER == "gemini" and bool(LLM_API_KEY)


def _model_candidates() -> list[str]:
    ordered = []
    if LLM_MODEL:
        ordered.append(LLM_MODEL)
    for m in _DEFAULT_MODELS:
        if m not in ordered:
            ordered.append(m)
    return ordered


def _extract_text_from_response(data: dict) -> Optional[str]:
    try:
        candidates = data.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        chunks = [p.get("text", "") for p in parts if p.get("text")]
        text = "\n".join(chunks).strip()
        return text or None
    except Exception:
        return None


def parse_json_safely(raw: Optional[str]) -> Optional[Any]:
    if not raw:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        # Try finding outermost JSON object or array
        m_obj = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
        if m_obj:
            try:
                return json.loads(m_obj.group(1))
            except Exception:
                return None
    return None


def gemini_generate_text(
    prompt: str,
    *,
    system_instruction: Optional[str] = None,
    history: Optional[list[dict]] = None,
    temperature: float = 0.2,
    json_mode: bool = False,
    timeout: int = 40,
) -> Optional[str]:
    if not is_gemini_enabled():
        return None

    contents: list[dict[str, Any]] = []
    for h in (history or [])[-8:]:
        role = "user" if h.get("role") == "user" else "model"
        txt = str(h.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt[:2000]}]})
    contents.append({"role": "user", "parts": [{"text": prompt}]})

    body: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": temperature},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    if system_instruction:
        body["system_instruction"] = {"parts": [{"text": system_instruction}]}

    for model in _model_candidates():
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={LLM_API_KEY}"
            resp = requests.post(url, json=body, timeout=timeout)
            if resp.status_code == 200:
                txt = _extract_text_from_response(resp.json())
                if txt:
                    return txt
            elif resp.status_code in (400, 404):
                # Model not found or unsupported param -> try next model
                continue
            elif resp.status_code == 429:
                continue
        except Exception:
            continue
    return None


def gemini_generate_with_file(
    prompt: str,
    file_bytes: bytes,
    mime_type: str,
    *,
    system_instruction: Optional[str] = None,
    temperature: float = 0.1,
    json_mode: bool = False,
    timeout: int = 60,
) -> Optional[str]:
    if not is_gemini_enabled():
        return None
    # Keep inline payload within safe API limits (~18 MB raw)
    if len(file_bytes) > 18 * 1024 * 1024:
        return None

    b64 = base64.b64encode(file_bytes).decode("ascii")
    body: dict[str, Any] = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type, "data": b64}},
            ],
        }],
        "generationConfig": {"temperature": temperature},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    if system_instruction:
        body["system_instruction"] = {"parts": [{"text": system_instruction}]}

    for model in _model_candidates():
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={LLM_API_KEY}"
            resp = requests.post(url, json=body, timeout=timeout)
            if resp.status_code == 200:
                txt = _extract_text_from_response(resp.json())
                if txt:
                    return txt
            elif resp.status_code in (400, 404, 429):
                continue
        except Exception:
            continue
    return None
