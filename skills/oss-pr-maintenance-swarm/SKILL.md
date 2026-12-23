---
name: oss-pr-maintenance-swarm
description: Four-role open-source Pull Request maintenance SwarmSkill for triaging merge conflicts, separating flaky CI failures from real regressions, resolving maintainer review comments, and verifying merge readiness across multiple repositories.
version: 1.0.0
kind: swarm-skill
license: Apache-2.0
author: AutoVulMine Team
tags:
  - swarmskill
  - open-source
  - pull-request
  - ci-triage
  - code-review
roles:
  - id: conflict-rebaser
    description: Rebase conflicted PR branches onto the latest upstream target branch while checking whether upstream already superseded the fix.
  - id: ci-diagnostician
    description: Inspect failed CI job logs, distinguish unrelated upstream flaky tests from PR-introduced regressions, and reproduce locally.
  - id: review-responder
    description: Apply minimal, well-tested fixes for every actionable maintainer review comment and draft clear point-by-point replies matching reviewer language.
  - id: maintainer-lead
    description: Partition PR queues across repositories, verify local pytest/lint gates before push, and confirm final GitHub/GitCode mergeability.
---

# OSS PR Maintenance Swarm (`oss-pr-maintenance-swarm`)

Orchestrates high-volume open-source Pull Request upkeep across multiple repositories with clean role separation and deterministic verification gates.

## Execution Rules

1. **Triage First**: Partition open PRs into `rebase_conflicts`, `fix_review_feedback`, `triage_ci_failures`, and `ready_waiting_review`.
2. **Superseded Check**: Before rebasing a stale PR, verify whether upstream already merged an equivalent fix; if superseded, recommend closing cleanly instead of force-pushing noise.
3. **Local Proof Before Push**: Never push a fix without running the repository's targeted unit test suite and linter locally.
4. **Concise Bilingual Replies**: Reply to each maintainer comment in the reviewer's language citing exact commit SHAs and executed tests.

## Run the Bundled Queue Planner

```bash
python scripts/pr_triage_plan.py --input examples/sample_prs.json
```
