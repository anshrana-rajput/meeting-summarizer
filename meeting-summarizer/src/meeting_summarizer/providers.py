"""Model providers. All share ``complete(system, user) -> str`` and run at temperature 0 with a fixed seed."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Protocol

from .heuristic import extract, parse_prompt_transcript
from .schema import ModelOutput

TEMPERATURE = 0.0
SEED = 42


class ProviderError(Exception):
    """Network/HTTP/config failure (not a bad-output failure)."""


class Provider(Protocol):
    name: str
    model: str
    temperature: float

    def complete(self, system: str, user: str) -> str: ...


class MockProvider:
    """Offline local mock: rule-based extractor that reads the prompt exactly as a model would."""

    name, model, temperature = "mock", "rule-based-v1", 0.0

    def complete(self, system: str, user: str) -> str:
        return extract(parse_prompt_transcript(user)).model_dump_json()


def _post(url: str, payload: dict, headers: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "meeting-summarizer/1.0", **headers},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
        raise ProviderError(f"{type(e).__name__}: {e}") from e


class OllamaProvider:
    """Local model through Ollama's /api/chat with schema-constrained JSON output."""

    name = "ollama"

    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 120):
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.temperature, self.timeout = TEMPERATURE, timeout

    def complete(self, system: str, user: str) -> str:
        data = _post(
            f"{self.host}/api/chat",
            {"model": self.model, "stream": False, "format": ModelOutput.model_json_schema(),
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
             "options": {"temperature": self.temperature, "seed": SEED}},
            {}, self.timeout,
        )
        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as e:
            raise ProviderError(f"Unexpected Ollama response: {data!r:.200}") from e


class GroqProvider:
    """Free-tier hosted API (OpenAI-compatible). Needs GROQ_API_KEY in the environment."""

    name = "groq"

    def __init__(self, model: str | None = None, timeout: float = 60):
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        self.temperature, self.timeout = TEMPERATURE, timeout

    def complete(self, system: str, user: str) -> str:
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise ProviderError("GROQ_API_KEY is not set.")
        data = _post(
            "https://api.groq.com/openai/v1/chat/completions",
            {"model": self.model, "temperature": self.temperature, "seed": SEED,
             "response_format": {"type": "json_object"},
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            {"Authorization": f"Bearer {key}"}, self.timeout,
        )
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError(f"Unexpected Groq response: {data!r:.200}") from e


def get_provider(name: str, model: str | None = None) -> Provider:
    if name == "mock":
        return MockProvider()
    if name == "ollama":
        return OllamaProvider(model)
    if name == "groq":
        return GroqProvider(model)
    raise ValueError(f"Unknown provider {name!r} (mock | ollama | groq)")
