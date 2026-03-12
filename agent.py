"""
Build and run the Palo Alto bid assistant using LangChain Deep Agents.

Optional: persist write_file/edit_file to disk via FilesystemBackend (output folder POC).
After a run, write_manifest(run_dir, ...) saves QUERY.txt + manifest.json (query + paths + content).

Usage:
  from agent import build_agent, invoke_agent, write_manifest
  agent = build_agent(output_dir="output/run_q1")
  answer = invoke_agent(agent, "...")
  write_manifest(run_dir, query_id="q1", query_title="...", query_text="...", answer=answer)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from prompts import MAIN_AGENT_SYSTEM_PROMPT
from tools import get_agent_tools

_MANIFEST_TEXT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".py", ".toml"}


def build_agent(
    *,
    system_prompt: str | None = None,
    extra_tools: list | None = None,
    output_dir: str | Path | None = None,
    model_id: str | None = None,
):
    """
    Create the compiled Deep Agent graph.

    If output_dir is set, FilesystemBackend(virtual_mode=True) is used so
    write_file("/research/foo.md") persists under output_dir/research/foo.md.
    """
    tools = get_agent_tools()
    if extra_tools:
        tools = list(tools) + list(extra_tools)

    prompt = system_prompt if system_prompt is not None else MAIN_AGENT_SYSTEM_PROMPT
    model = model_id or "claude-opus-4-6"

    backend = None
    if output_dir is not None:
        root = Path(output_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)
        backend = FilesystemBackend(root_dir=str(root), virtual_mode=True)

    return create_deep_agent(
        tools=tools,
        system_prompt=prompt,
        model=model,
        backend=backend,
    )


def invoke_agent(agent: Any, user_message: str) -> str:
    """Run one turn; returns the last assistant message content."""
    result = agent.invoke(
        {"messages": [{"role": "user", "content": user_message}]}
    )
    messages = result.get("messages") or []
    if not messages:
        return str(result)
    last = messages[-1]
    content = getattr(last, "content", None)
    if content is not None:
        return content if isinstance(content, str) else str(content)
    return str(last)


def collect_run_artifacts(run_dir: Path) -> list[dict]:
    """List files under run_dir with relative path and content for text files."""
    run_dir = Path(run_dir).resolve()
    if not run_dir.is_dir():
        return []
    out = []
    for p in sorted(run_dir.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(run_dir).as_posix()
        entry: dict = {"path": rel}
        try:
            if p.suffix.lower() in _MANIFEST_TEXT_SUFFIXES or p.suffix == "":
                text = p.read_text(encoding="utf-8", errors="replace")
                if len(text) > 500_000:
                    entry["content"] = text[:500_000] + "\n...[truncated]..."
                else:
                    entry["content"] = text
            else:
                entry["content"] = None
                entry["note"] = "binary or non-text skipped"
        except OSError as e:
            entry["error"] = str(e)
        out.append(entry)
    return out


def write_manifest(
    run_dir: str | Path,
    *,
    query_id: str,
    query_title: str,
    query_text: str,
    answer: str | None = None,
) -> Path:
    """Write QUERY.txt + manifest.json (query + all file paths/contents) into run_dir."""
    run_dir = Path(run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)

    (run_dir / "QUERY.txt").write_text(
        f"id: {query_id}\ntitle: {query_title}\n\n{query_text}\n",
        encoding="utf-8",
    )

    manifest = {
        "query_id": query_id,
        "query_title": query_title,
        "query": query_text,
        "answer": answer,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "files": collect_run_artifacts(run_dir),
    }
    path = run_dir / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main() -> None:
    agent = build_agent()
    question = " ".join(sys.argv[1:]).strip() or (
        "Briefly: what is Panorama Log Collector mode and when is it used?"
    )
    print(invoke_agent(agent, question))


if __name__ == "__main__":
    main()
