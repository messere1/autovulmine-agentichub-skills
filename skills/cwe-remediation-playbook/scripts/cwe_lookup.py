#!/usr/bin/env python3
"""Deterministic CWE remediation playbook lookup CLI (Python 3.10+ stdlib)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

MATRIX_PATH = Path(__file__).resolve().parent.parent / "references" / "cwe_matrix.json"


def load_matrix() -> dict[str, dict]:
    return json.loads(MATRIX_PATH.read_text(encoding="utf-8"))


def lookup_cwe(query: str) -> dict:
    matrix = load_matrix()
    norm = query.strip().upper()
    if norm.isdigit():
        norm = f"CWE-{norm}"
    if norm in matrix:
        return {"matched": True, "cwe": norm, **matrix[norm]}
    q_low = query.strip().lower()
    hits = [
        {"cwe": k, **v}
        for k, v in matrix.items()
        if q_low in k.lower() or q_low in v["name"].lower() or q_low in v["minimal_fix"].lower()
    ]
    return {"matched": bool(hits), "query": query, "count": len(hits), "results": hits}


def main() -> int:
    parser = argparse.ArgumentParser(description="Look up deterministic CWE remediation playbooks.")
    parser.add_argument("--cwe", help="CWE ID or keyword (e.g. CWE-22, 89, ssrf)")
    parser.add_argument("--list", action="store_true", help="List all supported CWE IDs")
    args = parser.parse_args()
    matrix = load_matrix()
    if args.list or not args.cwe:
        print(json.dumps({"supported_cwes": [{"cwe": k, "name": v["name"]} for k, v in matrix.items()]}, ensure_ascii=False, indent=2))
        return 0
    res = lookup_cwe(args.cwe)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("matched") else 1


if __name__ == "__main__":
    raise SystemExit(main())
