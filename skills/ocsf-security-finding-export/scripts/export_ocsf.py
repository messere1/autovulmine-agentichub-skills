#!/usr/bin/env python3
"""Convert vulnerability/rehearsal reports into OCSF Detection Finding (class_uid=2004) + SHA-256 hash chain."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SEVERITY_MAP = {
    "critical": (5, "Critical"),
    "high": (4, "High"),
    "medium": (3, "Medium"),
    "low": (2, "Low"),
    "info": (1, "Informational"),
}


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def to_ocsf_finding(item: dict[str, Any], product_name: str = "AutoVulMine") -> dict[str, Any]:
    sev_key = str(item.get("severity", "medium")).lower()
    sev_id, sev_label = SEVERITY_MAP.get(sev_key, (3, "Medium"))
    status = str(item.get("status", "confirmed")).lower()
    status_id = 4 if status in ("resolved", "fixed", "verified_fixed") else 1
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    return {
        "class_uid": 2004,
        "class_name": "Detection Finding",
        "category_uid": 2,
        "category_name": "Findings",
        "activity_id": 1,
        "activity_name": "Create",
        "type_uid": 200401,
        "severity_id": sev_id,
        "severity": sev_label,
        "status_id": status_id,
        "status": status,
        "time": item.get("timestamp_ms", now_ms),
        "message": item.get("title", "Security Finding"),
        "metadata": {
            "version": "1.3.0",
            "product": {"name": product_name, "vendor_name": "AutoVulMine Team"},
        },
        "finding_info": {
            "uid": str(item.get("id", "finding-0")),
            "title": item.get("title", ""),
            "desc": item.get("summary", ""),
            "types": [item["cwe"]] if item.get("cwe") else [],
        },
        "resources": [
            {
                "name": item.get("file", ""),
                "type": "SourceCode",
                "uid": f"{item.get('repo', 'repo')}:{item.get('file', '')}:{item.get('line', 0)}",
            }
        ],
        "evidences": [
            {
                "verdict": item.get("verdict", "confirmed"),
                "poc_verified": bool(item.get("poc_verified", False)),
                "patch_sha256": item.get("patch_sha256", ""),
            }
        ],
    }


def build_hash_chain(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chain: list[dict[str, Any]] = []
    prev_hash = "0" * 64
    for idx, rec in enumerate(records, start=1):
        payload_hash = hashlib.sha256(canonical_json(rec).encode("utf-8")).hexdigest()
        entry_hash = hashlib.sha256(f"{idx}:{prev_hash}:{payload_hash}".encode("utf-8")).hexdigest()
        chain.append(
            {
                "seq": idx,
                "prev_hash": prev_hash,
                "payload_sha256": payload_hash,
                "entry_sha256": entry_hash,
                "finding_uid": rec["finding_info"]["uid"],
            }
        )
        prev_hash = entry_hash
    return chain


def verify_hash_chain(records: list[dict[str, Any]], chain: list[dict[str, Any]]) -> bool:
    if len(records) != len(chain):
        return False
    prev_hash = "0" * 64
    for idx, (rec, item) in enumerate(zip(records, chain), start=1):
        payload_hash = hashlib.sha256(canonical_json(rec).encode("utf-8")).hexdigest()
        expected = hashlib.sha256(f"{idx}:{prev_hash}:{payload_hash}".encode("utf-8")).hexdigest()
        if item.get("prev_hash") != prev_hash or item.get("payload_sha256") != payload_hash or item.get("entry_sha256") != expected:
            return False
        prev_hash = expected
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Export security findings to OCSF 2004 JSON and tamper-evident hash chain.")
    parser.add_argument("--input", required=True, help="Path to input findings JSON file")
    parser.add_argument("--output", help="Optional output JSON path")
    args = parser.parse_args()
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("findings", [])
    ocsf_records = [to_ocsf_finding(it) for it in items]
    chain = build_hash_chain(ocsf_records)
    bundle = {
        "schema": "ocsf-2004-bundle/v1",
        "count": len(ocsf_records),
        "chain_valid": verify_hash_chain(ocsf_records, chain),
        "findings": ocsf_records,
        "audit_chain": chain,
    }
    text = json.dumps(bundle, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0 if bundle["chain_valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
