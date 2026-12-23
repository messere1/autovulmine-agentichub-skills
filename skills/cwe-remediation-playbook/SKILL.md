---
name: cwe-remediation-playbook
description: Deterministic CWE vulnerability remediation checklists, common pitfall guards, and dual-regression verification templates for 10 high-frequency CWEs (SQLi, CMDi, Path Traversal, SSRF, XSS, IDOR, Deserialization, CSV Injection, Hardcoded Secrets, Trojan Source).
version: 1.0.0
license: Apache-2.0
author: AutoVulMine Team
tags:
  - security
  - cwe
  - remediation
  - code-review
  - vulnerability-fix
---

# CWE Remediation Playbook (`cwe-remediation-playbook`)

Use this skill when diagnosing a confirmed vulnerability or drafting a minimal-diff security patch. It provides structured, language-agnostic repair guidance, common partial-fix pitfalls, and mandatory business + security regression criteria for 10 high-frequency CWE classes extracted from AutoVulMine's repair rehearsal knowledge base.

## Workflow

1. Identify the primary CWE ID or vulnerability keyword (e.g., `CWE-22`, `CWE-918`, `ssrf`, `idor`).
2. Run the bundled deterministic lookup tool to fetch the minimal-fix pattern, pitfalls to avoid, and required dual-regression checks:
   ```bash
   python scripts/cwe_lookup.py --list
   python scripts/cwe_lookup.py --cwe CWE-22
   python scripts/cwe_lookup.py --cwe ssrf
   ```
3. Keep the candidate patch minimal and scoped strictly to the vulnerable dataflow boundary without altering unrelated code.
4. Verify BOTH business behavior preservation (`must_keep`) and exploit neutralization (`must_remove`) before proposing a Pull Request.

## Bundled Files

- `references/cwe_matrix.json`: Structured remediation matrix for 10 CWE classes.
- `scripts/cwe_lookup.py`: Zero-dependency Python 3.10+ CLI for exact ID and keyword lookup.
