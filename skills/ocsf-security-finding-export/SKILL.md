---
name: ocsf-security-finding-export
description: Convert vulnerability audit and patch rehearsal reports into standard OCSF Detection Finding (class_uid=2004) JSON accompanied by a verifiable SHA-256 tamper-evident audit hash chain.
version: 1.0.0
license: Apache-2.0
author: AutoVulMine Team
tags:
  - ocsf
  - security
  - compliance
  - audit-chain
  - evidence-export
---

# OCSF Security Finding Export (`ocsf-security-finding-export`)

Standardize heterogeneous vulnerability scan outputs and patch-verification records into Open Cybersecurity Schema Framework (**OCSF**) Detection Finding (`class_uid=2004`) JSON plus a deterministic SHA-256 audit hash chain for offline compliance verification.

## Usage

```bash
python scripts/export_ocsf.py --input examples/sample_findings.json
python scripts/export_ocsf.py --input examples/sample_findings.json --output ocsf_bundle.json
```

## Output Guarantees

1. **OCSF Schema Alignment**: Populates `class_uid=2004`, `type_uid=200401`, `severity_id`, `status_id`, `finding_info`, `resources`, and `evidences`.
2. **Tamper-Evident Chain**: Every finding is linked via `prev_hash` + `payload_sha256` -> `entry_sha256`, and verified before exit (`chain_valid: true`).
3. **Zero External Dependencies**: Runs offline on Python 3.10+ standard library only.
