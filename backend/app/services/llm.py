"""Thin client for NRouter's OpenAI-compatible API. Every caller has an offline fallback."""
import json
import re
from typing import Any

import httpx

from ..config import Settings


class LLMUnavailable(Exception):
    pass


def _post(settings: Settings, path: str, **kwargs: Any) -> dict[str, Any]:
    if not settings.llm_enabled:
        raise LLMUnavailable('NROUTER_API_KEY is not set')
    try:
        response = httpx.post(
            settings.nrouter_base_url.rstrip('/') + path,
            headers={'Authorization': f'Bearer {settings.nrouter_api_key}'},
            timeout=settings.llm_timeout_seconds,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise LLMUnavailable(str(exc)) from exc


def chat(settings: Settings, messages: list[dict[str, Any]], model: str | None = None) -> str:
    data = _post(
        settings,
        '/chat/completions',
        json={'model': model or settings.nrouter_model, 'temperature': 0, 'messages': messages},
    )
    try:
        return data['choices'][0]['message']['content'].strip()
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LLMUnavailable('Malformed completion response') from exc


def extract_json(text: str) -> dict[str, Any]:
    cleaned = text.replace('```json', '').replace('```', '').strip()
    match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if not match:
        raise LLMUnavailable('No JSON object in model output')
    try:
        value = json.loads(match.group(0))
    except ValueError as exc:
        raise LLMUnavailable('Invalid JSON in model output') from exc
    if not isinstance(value, dict):
        raise LLMUnavailable('Model output is not a JSON object')
    return value


def chat_json(settings: Settings, messages: list[dict[str, Any]], model: str | None = None) -> dict[str, Any]:
    return extract_json(chat(settings, messages, model))


def transcribe(settings: Settings, data: bytes, filename: str, content_type: str, language: str | None) -> str:
    form = {'model': settings.nrouter_transcription_model}
    if language:
        form['language'] = language
    result = _post(settings, '/audio/transcriptions', data=form, files={'file': (filename, data, content_type)})
    return str(result.get('text', ''))
