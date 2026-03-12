"""
API-backed tools for the Palo Alto bid agent. Uses Tavily REST (search + extract).
Env: TAVILY_API_KEY (required when calling). Returns JSON strings; on failure returns {"error": "..."}.
"""
from __future__ import annotations

from typing import Any, Literal

from .tool_utils import (
    ENV_TAVILY_API_KEY,
    PALO_ALTO_OFFICIAL_DOMAINS,
    TAVILY_EXTRACT_URL,
    TAVILY_SEARCH_URL,
    simplify_tavily_extract_response,
    simplify_tavily_search_response,
    tavily_post,
    to_json_str,
    tool_error,
)


def internet_search(
    query: str,
    max_results: int = 5,
    search_depth: Literal["basic", "advanced", "fast", "ultra-fast"] = "basic",
    topic: Literal["general", "news", "finance"] = "general",
    official_only: bool = False,
    include_answer: bool = False,
) -> str:
    """General web search—use when you need the whole web, not only Palo Alto sites.

    WHEN TO USE
    - Competitors, market pricing chatter, regional RMA/support discussions, or when
      search_palo_alto_docs returns too few hits.
    - Broad questions where official docs may not index well (e.g. "NERC CIP Palo Alto").

    WHEN NOT TO USE FIRST
    - Product specs, PAN-OS matrices, Panorama modes, EoL, PSIRT—prefer search_palo_alto_docs
      first, then fall back here if needed.

    PARAMETERS
    - query: Short, keyword-rich search string. Prefer one intent per call; split compound
      questions into multiple searches if results are noisy.
    - max_results: 5–10 usually enough; 15–20 only if you are building a source list.
    - search_depth: "advanced" = better snippets, 2× credits; "basic"/"fast" = cheaper/faster.
    - topic: "news" only for time-sensitive announcements; default "general".
    - official_only: If true, same as restricting to PA domains—usually redundant if you
      already called search_palo_alto_docs; use when you want one call with broader query
      but still official-only.
    - include_answer: If true, Tavily may add a short synthesized answer—still verify against
      result snippets and URLs; do not treat as authoritative alone.

    RETURNS
    JSON string: { "query", "results": [ { "title", "url", "content" } ] }.
    If TAVILY_API_KEY is missing or the API fails, returns JSON {"error": "..."}—fix env or
    retry with a simpler query; do not invent sources.
    """
    if not query or not query.strip():
        return tool_error("query must be non-empty")

    payload: dict[str, Any] = {
        "query": query.strip(),
        "max_results": max(1, min(20, max_results)),
        "search_depth": search_depth,
        "topic": topic,
    }
    if official_only:
        payload["include_domains"] = PALO_ALTO_OFFICIAL_DOMAINS
    if include_answer:
        payload["include_answer"] = True

    try:
        data = tavily_post(TAVILY_SEARCH_URL, payload)
    except RuntimeError as e:
        if ENV_TAVILY_API_KEY in str(e):
            return tool_error(str(e))
        return tool_error(f"internet_search failed: {e}")
    except Exception as e:
        return tool_error(f"internet_search failed: {e}")

    simplified = simplify_tavily_search_response(data, max_results=payload["max_results"])
    return to_json_str({"query": query, "results": simplified})


def extract_web_pages(
    urls: str | list[str],
    query: str | None = None,
    extract_depth: Literal["basic", "advanced"] = "basic",
    format: Literal["markdown", "text"] = "markdown",
) -> str:
    """Fetch full page text/markdown from explicit URLs—use AFTER search, not instead of it.

    WHEN TO USE
    - You already have 1–3 high-value URLs from search (datasheet, admin guide, PSIRT page)
      and snippets are insufficient to answer safely.
    - One URL per call is fine; batch up to ~5 URLs if they are from the same doc set.

    WHEN NOT TO USE
    - You do not have URLs yet—search first.
    - More than 20 URLs—split into multiple calls (hard API limit).
    - Guessing URLs—only pass URLs that appeared in search results or that the user gave.

    PARAMETERS
    - urls: Single URL string or list of URLs (https://...). Strip tracking params if huge.
    - query: Optional. If set, chunks are reranked toward this intent (e.g. "PAN-OS 10.1
      compatibility PA-5250"). Improves signal on long pages.
    - extract_depth: "advanced" for JS-heavy pages or tables; "basic" faster/cheaper.
    - format: "markdown" default; "text" if you need plain text only.

    RETURNS
    JSON string: { "urls", "extracted": [ { "url", "raw_content" } | { "url", "error" } ] }.
    Failed URLs appear with "error" instead of content—report failures; do not fabricate
    missing sections.
    """
    if isinstance(urls, str):
        url_list = [urls.strip()] if urls.strip() else []
    else:
        url_list = [u.strip() for u in urls if u and str(u).strip()]
    if not url_list:
        return tool_error("urls must be a non-empty string or list of URLs")
    if len(url_list) > 20:
        return tool_error("Max 20 URLs per request; split into multiple calls.")

    payload: dict[str, Any] = {
        "urls": url_list,
        "extract_depth": extract_depth,
        "format": format,
    }
    if query and query.strip():
        payload["query"] = query.strip()
        payload["chunks_per_source"] = 3

    try:
        data = tavily_post(TAVILY_EXTRACT_URL, payload, timeout=90.0)
    except Exception as e:
        return tool_error(f"extract_web_pages failed: {e}")

    simplified = simplify_tavily_extract_response(data)
    return to_json_str({"urls": url_list, "extracted": simplified})


def search_palo_alto_docs(
    query: str,
    max_results: int = 8,
    search_depth: Literal["basic", "advanced"] = "advanced",
) -> str:
    """Search ONLY official Palo Alto web properties—preferred first step for PA facts.

    WHEN TO USE FIRST
    - PAN-OS compatibility, Panorama modes (Management / Log Collector / Legacy), EoL,
      PSIRT advisories, licensing/subscription wording, VM-Series capacity, datasheet specs.
    - Anything that must be traceable to vendor docs rather than forums.

    WHEN RESULTS ARE THIN
    - Broaden the query (synonyms, product family only), or call internet_search without
      domain restriction for the same question.

    PARAMETERS
    - query: Concrete terms beat prose; e.g. "PA-5445 datasheet throughput" not "tell me
      about the firewall".
    - max_results: 8 is a good default; increase to 12–15 if building a reading list.
    - search_depth: "advanced" recommended for spec hunting (richer snippets).

    RETURNS
    JSON string: { "query", "official_only": true, "results": [ ... ] }.
    Every result should be from docs.paloaltonetworks.com, pan.dev, live community, etc.
    If {"error": "..."} is returned, check TAVILY_API_KEY or retry with a shorter query.
    """
    if not query or not query.strip():
        return tool_error("query must be non-empty")
    payload: dict[str, Any] = {
        "query": query.strip(),
        "max_results": max(1, min(20, max_results)),
        "search_depth": search_depth,
        "topic": "general",
        "include_domains": PALO_ALTO_OFFICIAL_DOMAINS,
    }
    try:
        data = tavily_post(TAVILY_SEARCH_URL, payload)
    except Exception as e:
        return tool_error(f"search_palo_alto_docs failed: {e}")
    simplified = simplify_tavily_search_response(data, max_results=payload["max_results"])
    return to_json_str({"query": query, "official_only": True, "results": simplified})
