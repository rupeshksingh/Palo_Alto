"""
Agent tools for Palo Alto bid assistant.

Tool selection order (see each function's docstring):
  1. search_palo_alto_docs — PA facts from official sites first
  2. internet_search — broader web if official-only is thin
  3. extract_web_pages — full page text for 1–3 URLs from search results
  4. compute_list_minus_discount / learning_credits_from_hardware_spend — math only

Env: TAVILY_API_KEY required for all web tools. On failure tools return JSON {"error": "..."}.
"""
from __future__ import annotations

from typing import Callable, List

from .commercial_tools import compute_list_minus_discount, learning_credits_from_hardware_spend
from .web_tools import extract_web_pages, internet_search, search_palo_alto_docs

# Order matters for some UIs; search_palo_alto_docs first nudges official-first behavior
AGENT_TOOLS: List[Callable[..., str]] = [
    search_palo_alto_docs,
    internet_search,
    extract_web_pages,
    compute_list_minus_discount,
    learning_credits_from_hardware_spend,
]


def get_agent_tools() -> List[Callable[..., str]]:
    """Return a fresh list for deepagents / LangChain."""
    return list(AGENT_TOOLS)


__all__ = [
    "AGENT_TOOLS",
    "get_agent_tools",
    "internet_search",
    "search_palo_alto_docs",
    "extract_web_pages",
    "compute_list_minus_discount",
    "learning_credits_from_hardware_spend",
]
