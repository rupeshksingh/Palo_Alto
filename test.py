"""
Benchmark queries + agent run + print results.
Agent write_file/edit_file persist under output/<run_id>/ (POC) + manifest.json.

Usage:
  python test.py           # all queries
  python test.py 1         # query 1 only
  python test.py q3
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_ROOT = Path(__file__).resolve().parent
OUTPUT_BASE = _ROOT / "output"

# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------

QUERIES = [
    {
        "id": "q1",
        "title": "Cross-Product Compatibility & Lifecycle Planning",
        "query": """We're proposing to refresh Ørsted's 4 existing PA-5250 units with PA-5445 during the contract term. What are the PAN-OS version compatibility constraints between PA-5250 (running PAN-OS 10.1) and PA-5445 when managed by the same Panorama M-600 appliance? What's the maximum PAN-OS version drift allowed in a Panorama-managed HA pair during migration, and what licensing implications exist for Advanced Threat Prevention when migrating from PA-5250 perpetual licenses to PA-5445 subscription model?""",
    },
    {
        "id": "q2",
        "title": "Regulatory Compliance Mapping for OT Environments",
        "query": """Ørsted operates PA-5400f firewalls in their OT/SCADA environments for offshore wind farms, which must comply with NERC CIP-005 (Electronic Security Perimeters) and NIS-CAF (Network and Information Security). Which specific Palo Alto security profiles and features satisfy NERC CIP-005 R2 (interactive remote access) and NIS-CAF control C.5.2 (network segmentation)? What's the recommended PAN-OS security policy architecture for achieving ISA/IEC 62443 Zone/Conduit model compliance, and which VM-series licensing tier provides the minimum required features?""",
    },
    {
        "id": "q3",
        "title": "Global Support & RMA Logistics Optimization",
        "query": """Given Ørsted's 260-device install base across Denmark (120 units), UK (45 units), US East Coast (38 units), Taiwan (32 units), and Australia (25 units), what's the optimal partner support vs. OEM direct support split to achieve Next Business Day RMA delivery in all regions while minimizing support contract costs? For PA-5400f units in Taiwan and Australia (critical offshore substation firewalls), what are the RMA lead time differences between partner support (via local distributor) and TAC Premium support, and what's the inventory pre-positioning requirement to guarantee 4-hour replacement?""",
    },
    {
        "id": "q4",
        "title": "NGFW Credits vs. Traditional SKU Economic Analysis",
        "query": """For Ørsted's cloud expansion roadmap (projected 100 additional VM-series firewalls over 3 years across AWS and Azure), should we propose NGFW Credits or traditional VM-series SKU licensing? Calculate the breakeven point considering: (a) VM-300 bundles with 3-year Threat Prevention at 40% discount, (b) NGFW Credits with 15% annual price increase risk, (c) VM utilization 60% steady-state and 40% burst (6-month duration), and (d) Cloud NGFW for Azure ~25% lower credit consumption than VM-series equivalents. What's the 5-year TCO difference and which model hedges better against annual price list increases? (Use tools for arithmetic; state assumptions where list prices are unknown.)""",
    },
    {
        "id": "q5",
        "title": "Panorama Architecture for Multi-Tenant Global Management",
        "query": """Ørsted wants to logically segregate firewall management into 5 virtual orgs (Denmark Wind, UK Wind, US Solar, APAC Offshore, Global IT) using a single Panorama deployment. Each org needs isolated policy management, separate admin access, and dedicated logging (Denmark 90-day retention, US 7-year for SOX). With 4 existing Panorama servers: how many in Panorama vs Management-only vs Log Collector mode? Log storage sizing for 260 firewalls at ~5GB/day per PA-5400f and ~500MB/day per PA-440? Can Panorama virtual appliances in Azure satisfy US data residency, and what's the licensing implication of mixing physical and virtual Panorama in one hierarchy?""",
    },
    {
        "id": "q6",
        "title": "PSIRT Vulnerability Impact Assessment & Patching Strategy",
        "query": """A Critical PAN-OS advisory affects 10.1.x and 11.0.x (management plane RCE). Inventory: 45% on 10.1.9, 30% on 10.2.4, 25% on 11.0.2. Recommended target versions include 10.1.14, 10.2.7, 11.0.5. OT constraints: 6-week maintenance windows. Produce a risk-prioritized patching roadmap, estimated downtime per device (upgrade + backup + test), whether Panorama can stage upgrades, and rollback considerations for PA-5400f at critical offshore sites. Search current PSIRT for real CVE/advisory IDs—do not invent advisory numbers.""",
    },
]


def main() -> None:
    import os

    if not (os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")):
        print("Set OPENAI_API_KEY or ANTHROPIC_API_KEY", file=sys.stderr)
        sys.exit(1)

    from agent import build_agent, invoke_agent, write_manifest

    argv = [a.lower() for a in sys.argv[1:]]

    def include(item: dict) -> bool:
        if not argv:
            return True
        for a in argv:
            if a == item["id"].lower():
                return True
            if a.isdigit() and int(a) == QUERIES.index(item) + 1:
                return True
        return False

    selected = [q for q in QUERIES if include(q)]
    if not selected:
        print("No query matched args. Use 1-6 or q1-q6.", file=sys.stderr)
        sys.exit(1)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    OUTPUT_BASE.mkdir(parents=True, exist_ok=True)

    for item in selected:
        run_dir = OUTPUT_BASE / f"{ts}_{item['id']}"
        run_dir.mkdir(parents=True, exist_ok=True)

        # Persist QUERY.txt before run so run_dir is never empty
        (run_dir / "QUERY.txt").write_text(
            f"id: {item['id']}\ntitle: {item['title']}\n\n{item['query']}\n",
            encoding="utf-8",
        )

        print("\n" + "=" * 80)
        print(f"[{item['id']}] {item['title']}")
        print(f"output -> {run_dir}")
        print("=" * 80)

        agent = build_agent(output_dir=run_dir)
        try:
            answer = invoke_agent(agent, item["query"])
            print(answer)
        except Exception as e:
            print(f"ERROR: {e}", file=sys.stderr)
            answer = f"ERROR: {e}"

        # Snapshot everything in run_dir (agent writes under virtual paths -> subdirs)
        manifest_path = write_manifest(
            run_dir,
            query_id=item["id"],
            query_title=item["title"],
            query_text=item["query"],
            answer=answer if isinstance(answer, str) else str(answer),
        )
        print(f"\nmanifest -> {manifest_path}")


if __name__ == "__main__":
    main()
