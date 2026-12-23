---
name: repair-rehearsal-swarm
description: Multi-role repair rehearsal SwarmSkill built on openjiuwen==0.1.21 (Workflow + BranchComponent + agent_teams InProcessMessager/SharedMemoryManager/HumanAgentInbox + tracer_otel), JiuwenMemory==0.2.1, and openjiuwen-security==0.0.2.
version: 2.0.0
kind: swarm-skill
license: Apache-2.0
author: AutoVulMine Team
tags:
  - swarmskill
  - openjiuwen
  - agent_teams
  - workflow
  - shared-board
  - mention-doorbell
  - verifier-arbitrator
  - rehearsal
roles:
  - id: leader-blueprint
    description: Classify vulnerability complexity into Tier 1/2/3, recall prior lessons from JiuwenMemory, and dispatch specialist fixers via the shared board.
  - id: minimal-fixer
    description: Produce the smallest unified-diff candidate patch that preserves business behavior while closing the vulnerability.
  - id: defensive-fixer
    description: Produce a defense-in-depth candidate patch (Tier 2/3 parallel track) for comparative arbitration.
  - id: failure-analyst
    description: Inspect redacted Round-1 failure evidence and publish targeted Round-2 rework guidance on the shared board.
  - id: verifier-arbitrator
    description: Run isolated double-regression checks, score candidates deterministically, and notify the human reviewer via HumanAgentInbox without auto-approving.
---

# Dynamic Repair Rehearsal SwarmSkill (`repair-rehearsal-swarm` v2.0.0)

## Purpose

Showcases AutoVulMine's **v1 Dynamic Repair Swarm** architecture built natively on `openjiuwen==0.1.21`, `JiuwenMemory==0.2.1`, and `openjiuwen-security==0.0.2`:

1. **Adaptive Leader Blueprint (`Tier 1 / 2 / 3`)**: Classifies vulnerability complexity and spawns only the needed specialists (`Tier 1`: `minimal-fixer`; `Tier 2`: parallel `minimal-fixer` + `defensive-fixer`; `Tier 3`: adds `failure-analyst` on Round-2 rework).
2. **Monotonic-Seq Shared Board (`#seq`)**: Append-only board with integer `#seq`, `#ref` citations, atomic `swarm_board.jsonl` persistence, and `openjiuwen-security` `security_mask.mask_complete` redaction before every post.
3. **`@mention` Zero-Poll Doorbell**: Integrates `openjiuwen.agent_teams.messager.inprocess.InProcessMessager` + `openjiuwen.agent_teams.interaction.router` + `asyncio.Event` wakeup routing so passive status updates cost zero turns.
4. **Independent Verifier & Deterministic Arbitrator**: Scores candidates on double-regression (security + business + clean `git apply` + minimal diff) and routes Round-1 rejections through `openjiuwen.core.workflow.BranchComponent` into Round-2 `refining`.
5. **Notify-Only HITS Inbox**: Probes `openjiuwen.agent_teams.interaction.human_agent_inbox.HumanAgentInbox` and posts an `@human` `approval_request` summary without ever auto-approving live changes.
6. **Shared Blackboard, Cross-Session Memory & OTel**: Combines `SharedMemoryManager` (`TEAM_MEMORY.md`), `JiuwenMemory==0.2.1` (`LocalMemoryAPI` via `asyncio.to_thread`), and `OtelWorkflowHandler` (`otel_spans.json`).

## Workflow Topology

```mermaid
flowchart TD
    S["Start (openjiuwen Workflow 0.1.21)"] --> L["leader_blueprint<br/>Tier 1/2/3 + JiuwenMemory recall"]
    L --> B1["Shared Board (#seq) + @mention Doorbell<br/>(InProcessMessager + security_mask)"]
    B1 --> F["parallel_fixers<br/>minimal-fixer (+ defensive-fixer)"]
    F --> V["verifier_arbitrator<br/>Double-regression + deterministic scoring"]
    V --> R{"round_router<br/>BranchComponent"}
    R -- "Round 1 rejected" --> RF["refining (Round 2)<br/>failure-analyst + masked #seq feedback"]
    RF --> V2["Re-verify & Arbitrate"]
    R -- "Winner passed" --> H["hits_inbox<br/>HumanAgentInbox notify-only @human"]
    V2 --> H
    H --> E["End<br/>JiuwenMemory.add + SharedMemoryManager + OtelWorkflowHandler"]
```

## CLI Invocation

```bash
# Tier-2 parallel swarm (cmdi: minimal-fixer + defensive-fixer, Round 1 fail -> BranchComponent -> Round 2 pass)
python workflow_template.py --vuln-type cmdi --output-dir ./out

# Tier-1 single-fixer fast path (sqli with Round 1 pass)
python workflow_template.py --vuln-type sqli --simulate-round1-pass
```
