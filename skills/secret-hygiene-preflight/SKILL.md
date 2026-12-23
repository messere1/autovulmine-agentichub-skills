---
name: secret-hygiene-preflight
description: Deterministic pre-commit and pre-PR secret hygiene scanner that detects API tokens, private keys, JWTs, database DSNs, and Bearer headers with safe redacted reporting before submission.
version: 1.0.0
license: Apache-2.0
author: AutoVulMine Team
tags:
  - security
  - secret-scanning
  - preflight
  - privacy
  - pull-request
---

# Secret Hygiene Preflight (`secret-hygiene-preflight`)

Run this preflight gate before committing code, opening an upstream Pull Request, or exporting competition/audit evidence packs. It detects accidental credential leaks deterministically and prints only masked excerpts so findings never re-expose secrets in logs.

## Usage

```bash
# Scan a clean fixture (expected exit code 0, status=clean)
python scripts/scan_secrets.py --path examples/clean_config.yaml

# Scan any target directory or patch file
python scripts/scan_secrets.py --path ./your_repo_or_patch
```

## Covered Patterns

- GitHub personal/app tokens, generic `sk-` API keys, AWS Access Key IDs
- PEM private key blocks, JWT tokens, Bearer Authorization headers
- Database connection DSNs containing embedded passwords
