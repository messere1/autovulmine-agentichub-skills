#!/usr/bin/env python3
"""Unit tests for oss-contribution-guard."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contribution_guard import discover_guidelines, evaluate_draft

SKILL_DIR = Path(__file__).resolve().parent
SAMPLE_REPO = SKILL_DIR / "examples" / "sample_repo"


class TestContributionGuard(unittest.TestCase):
    def test_discover_sample_repo(self) -> None:
        g = discover_guidelines(SAMPLE_REPO)
        self.assertTrue(g["has_contributing_doc"])
        self.assertTrue(g["has_security_policy"])
        self.assertEqual(g["target_branch"], "develop")
        self.assertTrue(g["target_branch_explicit"])
        self.assertEqual(g["title_convention"], "conventional_commits")
        self.assertTrue(g["requires_dco"])
        self.assertTrue(g["requires_linked_issue"])
        self.assertIn("pytest", g["test_commands"])
        self.assertIn("ruff check", g["test_commands"])
        self.assertIn("Summary", g["pr_template_headings"])
        self.assertIn("Verification", g["pr_template_headings"])

    def test_good_draft_passes_with_no_failures(self) -> None:
        g = discover_guidelines(SAMPLE_REPO)
        draft = json.loads((SAMPLE_REPO / "sample_pr_good.json").read_text(encoding="utf-8"))
        res = evaluate_draft(g, draft)
        self.assertEqual(res["fail_count"], 0)
        self.assertIn(res["status"], {"ready", "needs_attention"})

    def test_bad_draft_is_blocked(self) -> None:
        g = discover_guidelines(SAMPLE_REPO)
        draft = json.loads((SAMPLE_REPO / "sample_pr_bad.json").read_text(encoding="utf-8"))
        res = evaluate_draft(g, draft)
        self.assertEqual(res["status"], "blocked")
        failed_ids = {c["id"] for c in res["checks"] if c["status"] == "fail"}
        self.assertIn("title_convention", failed_ids)
        self.assertIn("dco_signoff", failed_ids)
        self.assertIn("secret_hygiene", failed_ids)

    def test_cli_exit_codes(self) -> None:
        good = subprocess.run(
            [
                sys.executable,
                str(SKILL_DIR / "contribution_guard.py"),
                "check",
                "--repo",
                str(SAMPLE_REPO),
                "--draft",
                str(SAMPLE_REPO / "sample_pr_good.json"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(good.returncode, 0, good.stderr)
        bad = subprocess.run(
            [
                sys.executable,
                str(SKILL_DIR / "contribution_guard.py"),
                "check",
                "--repo",
                str(SAMPLE_REPO),
                "--draft",
                str(SAMPLE_REPO / "sample_pr_bad.json"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1, bad.stdout)

    def test_empty_repo_falls_back_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = discover_guidelines(Path(tmp), default_branch="main")
            self.assertEqual(g["target_branch"], "main")
            self.assertEqual(g["title_convention"], "standard")
            self.assertFalse(g["requires_dco"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
