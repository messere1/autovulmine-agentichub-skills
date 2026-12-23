# CWE Remediation Playbook

Deterministic remediation checklists, pitfall guards, and dual-regression verification criteria for 10 high-frequency CWEs, extracted from AutoVulMine's security repair workflow.

## Quick Start

```bash
python scripts/cwe_lookup.py --list
python scripts/cwe_lookup.py --cwe CWE-89
python scripts/cwe_lookup.py --cwe ssrf
```

No third-party dependencies or API keys required (Python 3.10+ standard library only).
