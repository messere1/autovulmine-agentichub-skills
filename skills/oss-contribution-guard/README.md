# oss-contribution-guard

Standalone open-source contribution rule extractor and pre-submit PR compliance gate extracted from AutoVulMine (`backend/app/services/rehearsal/contribution_agent.py`).

## Dependencies

- Python 3.11+ standard library only (zero third-party runtime dependencies).

## Quick Start

```bash
python contribution_guard.py discover --repo examples/sample_repo
python contribution_guard.py check --repo examples/sample_repo --draft examples/sample_repo/sample_pr_good.json
python test_contribution_guard.py
```

## Packaging for openJiuwen Agentic Hub

```bash
agentichub validate ./oss-contribution-guard
agentichub pack ./oss-contribution-guard -o ./dist
agentichub publish ./oss-contribution-guard --plugin-version 1.0.0
```
