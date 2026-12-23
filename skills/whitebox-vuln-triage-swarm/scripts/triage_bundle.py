#!/usr/bin/env python3
"""Deterministic validator and summary builder for zero-sharing whitebox vulnerability triage bundles."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def summarize_triage(data: dict) -> dict:
    candidates = data.get("candidates", [])
    confirmed = []
    rejected = []
    needs_poc = []
    for c in candidates:
        verdict = str(c.get("reviewer_verdict", "pending")).lower()
        has_grounding = bool(c.get("file") and c.get("line") and c.get("sink"))
        if verdict == "confirmed" and has_grounding and c.get("poc_passed"):
            confirmed.append(c["id"])
        elif verdict == "confirmed" and has_grounding:
            needs_poc.append(c["id"])
        else:
            rejected.append(c["id"])
    return {
        "total_candidates": len(candidates),
        "confirmed_with_poc": confirmed,
        "static_confirmed_needs_poc": needs_poc,
        "rejected_or_ungrounded": rejected,
        "isolation_enforced": bool(data.get("zero_sharing_isolation", True)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize isolated whitebox vulnerability triage output.")
    parser.add_argument("--input", required=True, help="Path to triage bundle JSON")
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    print(json.dumps(summarize_triage(data), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
