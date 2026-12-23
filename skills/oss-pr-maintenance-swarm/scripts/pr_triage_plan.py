#!/usr/bin/env python3
"""Classify open upstream Pull Requests into conflict, CI-failure, review-feedback, or ready queues."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_plan(prs: list[dict]) -> dict:
    plan = {"rebase_conflicts": [], "fix_review_feedback": [], "triage_ci_failures": [], "ready_waiting_review": []}
    for pr in prs:
        ref = f"{pr.get('repo', 'repo')}#{pr.get('number')}"
        if pr.get("mergeable") == "CONFLICTING":
            plan["rebase_conflicts"].append(ref)
        elif pr.get("human_review_comments", 0) > 0:
            plan["fix_review_feedback"].append(ref)
        elif pr.get("ci_state") in ("FAILURE", "ERROR"):
            plan["triage_ci_failures"].append(ref)
        else:
            plan["ready_waiting_review"].append(ref)
    return {
        "total": len(prs),
        "actionable": len(plan["rebase_conflicts"]) + len(plan["fix_review_feedback"]) + len(plan["triage_ci_failures"]),
        "queues": plan,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build prioritized maintenance plan for open upstream PRs.")
    parser.add_argument("--input", required=True, help="JSON file containing PR metadata list")
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    prs = data if isinstance(data, list) else data.get("prs", [])
    print(json.dumps(build_plan(prs), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
