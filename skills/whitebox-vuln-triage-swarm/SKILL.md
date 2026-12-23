---
name: whitebox-vuln-triage-swarm
description: Four-role whitebox vulnerability discovery and zero-sharing isolated review SwarmSkill that separates attack-surface hunters from independent exploitability challengers to suppress false positives.
version: 1.0.0
kind: swarm-skill
license: Apache-2.0
author: AutoVulMine Team
tags:
  - swarmskill
  - security-audit
  - whitebox
  - vulnerability-triage
  - isolation
roles:
  - id: recon-mapper
    description: Map entry points, authentication boundaries, RPC/HTTP routes, and high-risk sinks without jumping to vulnerability conclusions.
  - id: sink-auditor
    description: Trace concrete source-to-sink dataflows with exact file paths, line numbers, and missing sanitizer evidence.
  - id: isolated-reviewer
    description: Challenge each candidate finding from a clean context with zero shared hunter conversation history to eliminate confirmation bias.
  - id: triage-lead
    description: Merge grounded findings, deduplicate by root cause, assign CWE/severity, and prioritize verified issues for isolated repair rehearsal.
---

# Whitebox Vulnerability Triage Swarm (`whitebox-vuln-triage-swarm`)

Coordinates four specialized security roles with strict context isolation between candidate hunters (`sink-auditor`) and exploitability challengers (`isolated-reviewer`), mirroring AutoVulMine's zero-sharing audit pipeline.

## Protocol

1. **`recon-mapper`** builds an explicit entry-point and trust-boundary inventory (`routes`, `auth_guards`, `sinks`).
2. **`sink-auditor`** traces concrete inputs to sinks and emits grounded candidate records (`file`, `line`, `cwe`, `source`, `sink`).
3. **`isolated-reviewer`** receives ONLY the source repository and the candidate claim—never the hunter's reasoning chain—and verifies reachability, authentication preconditions, and PoC reproducibility.
4. **`triage-lead`** classifies each candidate into `confirmed_with_poc`, `static_confirmed_needs_poc`, or `rejected_or_ungrounded`.

## Run the Bundled Triage Validator

```bash
python scripts/triage_bundle.py --input examples/sample_triage.json
```
