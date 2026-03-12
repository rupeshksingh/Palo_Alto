# Palo Alto bid / tender agent

Palo Alto–focused research agent that uses **web search + file offload** (no client KB). It answers bid-style questions by grounding on official docs and the open web, and can write structured research into the run folder.

---

## Requirements

| Requirement | Notes |
|-------------|--------|
| **Python** | **3.11+** (Deep Agents needs `>=3.11`) |
| **pip** | Standard `pip` / venv recommended |

### Install dependencies

From the repo root:

```bash
python -m venv .venv
```

**Windows (cmd):**
```cmd
.venv\Scripts\activate
```

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
source .venv/bin/activate
```

Then install packages (pinned versions used by this repo):

```bash
pip install deepagents==0.4.10 tavily-python==0.7.23 python-dotenv==1.0.1
```

> **Note:** If you use `requirements.txt`, ensure it uses pip format (`package==version`). The repo may list versions in another style—use the command above if `pip install -r requirements.txt` fails.

---

## Environment setup

1. Copy or create a **`.env`** file in the repo root (same folder as `test.py`).

2. Set at least one **LLM API key** and **Tavily** (search):

| Variable | Required | Purpose |
|----------|----------|--------|
| `ANTHROPIC_API_KEY` | One of these | LLM (default agent model is Anthropic) |
| `TAVILY_API_KEY` | **Yes** for web tools | `internet_search`, `search_palo_alto_docs`, `extract_web_pages` |

Example `.env`:

```env
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...
```

`test.py` calls `load_dotenv()`, so variables are picked up automatically.

**Optional:** LangSmith tracing:

```env
LANGSMITH_TRACING=true
```

---

## Agent architecture (brief)

| Layer | Role |
|-------|------|
| **Deep Agents** (`deepagents.create_deep_agent`) | Orchestrates tool use and multi-step reasoning; compiled graph invoked with a user message. |
| **`agent.build_agent()`** | Wires **system prompt** (`prompts.MAIN_AGENT_SYSTEM_PROMPT`), **tools** (`tools.get_agent_tools()`), **model** (default `claude-opus-4-6`), and optional **FilesystemBackend** so the agent can `write_file` into the run directory. |
| **Tools** (`tools/`) | **Web:** `search_palo_alto_docs` (official domains first), `internet_search`, `extract_web_pages` — all via Tavily. **Commercial:** `compute_list_minus_discount`, `learning_credits_from_hardware_spend`. |
| **Output** | With `output_dir` set, virtual paths like `/research/note.md` are persisted under `output/<run_id>/...`. After each run, **`write_manifest()`** writes `manifest.json` (query + answer + captured file contents). |

Flow: **user query → agent → tools (search/math) → optional files on disk → final answer + manifest.**

---

## How to run tests (benchmarks)

The benchmark runner is **`test.py`**. It runs predefined queries (q1–q6), prints the answer, and writes one folder per query under **`output/<timestamp>_<qid>/`** (`QUERY.txt`, `manifest.json`, and any agent-written files).

**Windows (cmd):**
```cmd
set ANTHROPIC_API_KEY=...
set TAVILY_API_KEY=...
python test.py
```

**Windows (PowerShell):**
```powershell
$env:ANTHROPIC_API_KEY="..."
$env:TAVILY_API_KEY="..."
python test.py
```

**macOS / Linux:**
```bash
export ANTHROPIC_API_KEY=...
export TAVILY_API_KEY=...
python test.py
```

If you use `.env`, you only need to ensure it’s present; `test.py` loads it on startup.

### Commands

| Command | Effect |
|---------|--------|
| `python test.py` | Run **all 6** benchmark queries |
| `python test.py 1` | Run **query 1** only (same for `2` … `6`) |
| `python test.py q3` | Run by id (`q1` … `q6`) |

Each run creates a new timestamped directory under `output/`, e.g. `output/20260312_194240_q1/`.

---

## Quick reference

| File | Purpose |
|------|--------|
| `test.py` | Benchmark runner + manifest |
| `agent.py` | `build_agent`, `invoke_agent`, `write_manifest` |
| `prompts.py` | System prompt (behaviour, retrieval, abstention) |
| `tools/` | Tavily search + commercial helpers |
