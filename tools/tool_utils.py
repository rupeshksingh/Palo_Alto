"""
Shared helpers for agent tools: env, HTTP, truncation, JSON-safe returns.
API keys are read from os.environ — add them to .env later (load with python-dotenv if desired).
"""
from __future__ import annotations

import json
from typing import Any
import os

# ---------------------------------------------------------------------------
# Env
# ---------------------------------------------------------------------------

# Tavily
ENV_TAVILY_API_KEY = "TAVILY_API_KEY"


# ---------------------------------------------------------------------------
# Palo Alto–biased search domains (pass to include_domains)
# ---------------------------------------------------------------------------

PALO_ALTO_OFFICIAL_DOMAINS = [
    "docs.paloaltonetworks.com",
    "live.paloaltonetworks.com",
    "pan.dev",
    "www.paloaltonetworks.com",
    "knowledgebase.paloaltonetworks.com",
]


# ---------------------------------------------------------------------------
# Response shaping (LLM-friendly)
# ---------------------------------------------------------------------------

DEFAULT_MAX_CHARS = 12_000


def truncate(text: str | None, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 20] + "\n...[truncated]..."


def to_json_str(obj: Any, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Serialize for tool return; keeps agent context smaller than raw dict repr."""
    try:
        s = json.dumps(obj, ensure_ascii=False, indent=2, default=str)
    except (TypeError, ValueError):
        s = json.dumps({"_repr": str(obj)}, ensure_ascii=False)
    return truncate(s, max_chars)


def tool_error(message: str) -> str:
    """Standard error string so the model can retry or ask the user."""
    return json.dumps({"error": message}, ensure_ascii=False)


# ---------------------------------------------------------------------------
# HTTP (Tavily REST; avoids hard dependency on tavily-python at import time)
# ---------------------------------------------------------------------------

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_EXTRACT_URL = "https://api.tavily.com/extract"


def tavily_post(url: str, payload: dict[str, Any], timeout: float = 60.0) -> dict[str, Any]:
    """
    POST JSON to Tavily. Injects api_key from ENV_TAVILY_API_KEY if not in payload.
    Returns parsed JSON dict; raises on HTTP error.
    """
    api_key = payload.get("api_key") or os.environ.get(ENV_TAVILY_API_KEY)
    body = {**payload, "api_key": api_key}

    try:
        import httpx
    except ImportError:
        import urllib.request
        import urllib.error

        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, method="POST", headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Tavily HTTP {e.code}: {err_body}") from e

    with httpx.Client(timeout=timeout) as client:
        r = client.post(url, json=body)
        r.raise_for_status()
        return r.json()


def simplify_tavily_search_response(data: dict[str, Any], max_results: int = 10) -> list[dict[str, Any]]:
    """Reduce search response to title, url, content for the agent."""
    out = []
    for item in (data.get("results") or [])[:max_results]:
        out.append(
            {
                "title": item.get("title"),
                "url": item.get("url"),
                "content": truncate(item.get("content") or "", 2000),
            }
        )
    if data.get("answer"):
        out.insert(0, {"title": "_tavily_answer", "url": None, "content": data["answer"]})
    return out


def simplify_tavily_extract_response(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Reduce extract response to url + raw_content snippets."""
    out = []
    for item in data.get("results") or []:
        out.append(
            {
                "url": item.get("url"),
                "raw_content": truncate(item.get("raw_content") or "", 8000),
            }
        )
    for fail in data.get("failed_results") or []:
        out.append({"url": fail.get("url"), "error": fail.get("error")})
    return out
