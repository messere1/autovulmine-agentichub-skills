# AutoVulMine Agentic Hub Skills & SwarmSkills

Standalone Apache-2.0 Skills and SwarmSkills published to [openJiuwen Agentic Hub](https://agentichub.openjiuwen.com) by the AutoVulMine team.

## Included Assets (`skills/`)

### Skills
- `oss-contribution-guard` (`v1.0.0`) — Repository contribution rule discovery & deterministic pre-submission PR compliance checks.
- `cwe-remediation-playbook` (`v1.0.0`) — Deterministic remediation checklists, pitfall guards, and dual-regression criteria for 10 high-frequency CWEs.
- `ocsf-security-finding-export` (`v1.0.0`) — OCSF Detection Finding (`class_uid=2004`) JSON exporter with verifiable SHA-256 audit hash chain.
- `secret-hygiene-preflight` (`v1.0.0`) — Pre-commit / pre-PR deterministic credential leak scanner with redacted output.

### SwarmSkills
- `repair-rehearsal-swarm` (`v2.0.0`) — 5-role adaptive Tier 1/2/3 repair rehearsal SwarmSkill built on `openjiuwen==0.1.21`.
- `patch-evidence-swarm` (`v1.0.0`) — 3-role independent behavior & provenance patch evidence review SwarmSkill.
- `whitebox-vuln-triage-swarm` (`v1.0.0`) — 4-role zero-sharing isolated whitebox vulnerability discovery & verification SwarmSkill.
- `oss-pr-maintenance-swarm` (`v1.0.0`) — 4-role multi-repository PR conflict, CI failure, and maintainer review workflow SwarmSkill.
