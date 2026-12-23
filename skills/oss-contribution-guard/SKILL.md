---
name: oss-contribution-guard
description: Discover repository contribution rules (CONTRIBUTING.md, SECURITY.md, Issue/PR templates, CI workflows) and run deterministic pre-submission PR compliance checks before opening an upstream Pull Request.
version: 1.0.0
license: Apache-2.0
author: AutoVulMine Team
tags:
  - open-source
  - pull-request
  - compliance
  - contributing
  - code-review
---

# OSS Contribution Guard (`oss-contribution-guard`)

Before drafting or submitting an Issue or Pull Request to any GitHub or Gitee repository, inspect the repository's own contribution rules and verify that the candidate PR title, body, target branch, sign-off settings, and secret hygiene satisfy upstream requirements. This skill never pushes branches or opens PRs automatically; it produces structured, auditable compliance evidence for the developer or review agent.

## Run the Bundled Example

Requires Python 3.11+ (standard library only). From the skill directory:

```bash
# 1. Discover repository contribution rules
python contribution_guard.py discover --repo examples/sample_repo

# 2. Check a compliant PR draft (expected exit code 0, status=ready)
python contribution_guard.py check --repo examples/sample_repo --draft examples/sample_repo/sample_pr_good.json

# 3. Check a non-compliant PR draft (expected exit code 1, status=blocked)
python contribution_guard.py check --repo examples/sample_repo --draft examples/sample_repo/sample_pr_bad.json

# 4. Run unit tests
python test_contribution_guard.py
```

## What It Checks

1. **Rule Discovery (`discover`)**: Reads `CONTRIBUTING.md`, `SECURITY.md`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/*`, and `.github/workflows/*.yml` within the repository boundary (rejecting symlinks/path escape) to extract:
   - target branch (`develop` vs default `main`)
   - primary documentation language (`en` / `zh` / `bilingual`)
   - title convention (`conventional_commits` vs `standard`)
   - DCO (`Signed-off-by` / `git commit -s`) and CLA requirements
   - linked Issue requirement (`Fixes #...` / `Closes #...`)
   - private security disclosure policy (`SECURITY.md`)
   - CI verification commands (`pytest`, `ruff check`, `go test ./...`, `npm test`, `cargo test`, etc.)
   - PR / Issue template headings
2. **Pre-Submit Compliance Gate (`check`)**: Evaluates a JSON draft (`pr_title`, `pr_body`, `base_branch`, `has_dco_signoff`, `has_diff`) against the discovered rules plus a deterministic credential leak check (blocking common API keys, private keys, and tokens). Returns `status: "ready" | "needs_attention" | "blocked"` and exits non-zero when blocked (or on `--strict` with warnings).

Origin: AutoVulMine open-source contribution workflow (`backend/app/services/rehearsal/contribution_agent.py`). License: Apache-2.0.
