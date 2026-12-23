#!/usr/bin/env python3
"""Deterministic pre-commit / pre-PR secret and internal-host hygiene scanner (stdlib only)."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("github_pat", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("openai_or_api_sk", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("dsn_with_password", re.compile(r"\b(?:mysql|postgres|postgresql|redis|mongodb)://[^:/\s]+:[^@/\s]{4,}@")),
    ("bearer_token_literal", re.compile(r"Authorization:\s*Bearer\s+[A-Za-z0-9._-]{16,}")),
]

PLACEHOLDER_HINTS = ("example", "dummy", "placeholder", "your_", "redacted", "xxxx", "changeme")


def mask_value(val: str) -> str:
    if len(val) <= 8:
        return "***"
    return f"{val[:4]}...{val[-4:]}"


def scan_text(text: str, source: str = "<stdin>") -> list[dict]:
    findings: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        if any(h in low for h in PLACEHOLDER_HINTS):
            continue
        for rule_name, pattern in RULES:
            for match in pattern.finditer(line):
                findings.append(
                    {
                        "source": source,
                        "line": lineno,
                        "rule": rule_name,
                        "redacted_match": mask_value(match.group(0)),
                    }
                )
    return findings


def scan_path(target: Path) -> list[dict]:
    if target.is_file():
        return scan_text(target.read_text(encoding="utf-8", errors="ignore"), str(target))
    results: list[dict] = []
    skip_dirs = {".git", "node_modules", ".venv", "__pycache__", "dist"}
    for item in sorted(target.rglob("*")):
        if any(part in skip_dirs for part in item.parts) or not item.is_file():
            continue
        if item.stat().st_size > 1_048_576:
            continue
        results.extend(scan_text(item.read_text(encoding="utf-8", errors="ignore"), str(item)))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan files or directories for accidental credential leaks.")
    parser.add_argument("--path", required=True, help="File or directory to scan")
    args = parser.parse_args()
    findings = scan_path(Path(args.path))
    report = {"status": "blocked" if findings else "clean", "finding_count": len(findings), "findings": findings}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
