#!/usr/bin/env python3
"""Standalone open-source contribution rule extractor and pre-submit PR compliance gate.

Extracted from AutoVulMine (backend/app/services/rehearsal/contribution_agent.py).
Uses only the Python 3.11+ standard library and never mutates the target repository.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_CONVENTIONAL_TITLE_RE = re.compile(
    r"^(?:feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert|security)"
    r"(?:\([a-zA-Z0-9_./-]+\))?!?:\s+.+"
)
_ISSUE_REF_RE = re.compile(
    r"(?i)\b(?:fix(?:es|ed)?|clos(?:e|es|ed)|resolv(?:e|es|ed))\s+#\d+\b"
)
_HEADING_RE = re.compile(r"^#{1,4}\s+(.+?)\s*$", re.MULTILINE)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LATIN_WORD_RE = re.compile(r"\b[A-Za-z]{3,}\b")

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
)

_GUIDELINE_CANDIDATES = (
    "CONTRIBUTING.md",
    "contributing.md",
    ".github/CONTRIBUTING.md",
    "docs/CONTRIBUTING.md",
    "CONTRIBUTING_CN.md",
    "CONTRIBUTING_ZH.md",
)
_SECURITY_CANDIDATES = (
    "SECURITY.md",
    "security.md",
    ".github/SECURITY.md",
    "docs/SECURITY.md",
)
_PR_TEMPLATE_CANDIDATES = (
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    "docs/PULL_REQUEST_TEMPLATE.md",
    ".gitee/PULL_REQUEST_TEMPLATE.md",
)


def _safe_read(base_resolved: Path, path: Path, limit: int = 12000) -> tuple[str, str] | None:
    try:
        if path.is_symlink():
            return None
        resolved = path.resolve()
        if not resolved.is_relative_to(base_resolved) or not resolved.is_file():
            return None
        text = resolved.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            return None
        rel = resolved.relative_to(base_resolved).as_posix()
        return rel, text[:limit]
    except OSError:
        return None


def _extract_headings(markdown: str) -> list[str]:
    headings: list[str] = []
    for match in _HEADING_RE.finditer(markdown or ""):
        clean = match.group(1).strip().strip("*`")
        if clean and clean not in headings:
            headings.append(clean)
    return headings[:12]


def _detect_language(text: str) -> str:
    if not text:
        return "en"
    cjk_count = len(_CJK_RE.findall(text))
    latin_count = len(_LATIN_WORD_RE.findall(text))
    if cjk_count >= 12 and latin_count >= 20:
        return "bilingual"
    if cjk_count >= 12:
        return "zh"
    return "en"


def _detect_target_branch(contributing_text: str, default_branch: str) -> tuple[str, bool]:
    low = contributing_text.lower()
    if re.search(
        r"(?:target|base|merge|into|against|to\s+the|提交到|合入)\s+[`'\"\s]*(?:develop|dev)\b",
        low,
    ):
        return "develop", True
    if re.search(r"\b(?:develop|dev)\b\s+(?:branch|分支).{0,40}(?:pr|pull request|合入|提交)", low):
        return "develop", True
    return default_branch or "main", False


def _detect_test_commands(combined_text: str, workflow_texts: list[str]) -> list[str]:
    joined = "\n".join([combined_text, *workflow_texts])
    candidates = [
        (r"\bruff\s+check\b", "ruff check"),
        (r"\bruff\s+format\s+--check\b", "ruff format --check"),
        (r"\bpytest\b", "pytest"),
        (r"\bgo\s+test\b", "go test ./..."),
        (r"\bnpm\s+(?:run\s+)?test\b", "npm test"),
        (r"\bpnpm\s+(?:run\s+)?test\b", "pnpm test"),
        (r"\bcargo\s+test\b", "cargo test"),
        (r"\bmvn\s+test\b", "mvn test"),
        (r"\bflake8\b", "flake8"),
        (r"\bmypy\b", "mypy"),
        (r"\beslint\b", "eslint"),
    ]
    found: list[str] = []
    for pattern, label in candidates:
        if re.search(pattern, joined, re.IGNORECASE) and label not in found:
            found.append(label)
    return found[:8]


def discover_guidelines(repo_root: Path, *, default_branch: str = "main") -> dict[str, Any]:
    """Read repository docs, templates, and CI workflows inside repo_root."""
    base_resolved = Path(repo_root).resolve()
    if not base_resolved.is_dir():
        raise ValueError(f"repository directory not found: {repo_root}")

    source_files: list[str] = []
    contributing_text = ""
    security_text = ""
    pr_template_path: str | None = None
    pr_template_body = ""
    issue_template_path: str | None = None
    issue_template_body = ""
    workflow_texts: list[str] = []

    for rel in _GUIDELINE_CANDIDATES:
        hit = _safe_read(base_resolved, base_resolved / rel)
        if hit:
            source_files.append(hit[0])
            contributing_text = hit[1]
            break

    for rel in _SECURITY_CANDIDATES:
        hit = _safe_read(base_resolved, base_resolved / rel, limit=6000)
        if hit:
            source_files.append(hit[0])
            security_text = hit[1]
            break

    for rel in _PR_TEMPLATE_CANDIDATES:
        hit = _safe_read(base_resolved, base_resolved / rel, limit=6000)
        if hit:
            pr_template_path, pr_template_body = hit
            source_files.append(hit[0])
            break

    for issue_dir in (base_resolved / ".github" / "ISSUE_TEMPLATE", base_resolved / ".gitee" / "ISSUE_TEMPLATE"):
        if issue_dir.is_dir() and not issue_template_body:
            for item in sorted(issue_dir.glob("*"))[:5]:
                if item.suffix.lower() not in {".md", ".yml", ".yaml"}:
                    continue
                hit = _safe_read(base_resolved, item, limit=6000)
                if hit:
                    issue_template_path, issue_template_body = hit
                    source_files.append(hit[0])
                    break

    wf_dir = base_resolved / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf_file in sorted(wf_dir.glob("*.y*ml"))[:6]:
            hit = _safe_read(base_resolved, wf_file, limit=4000)
            if hit:
                source_files.append(hit[0])
                workflow_texts.append(hit[1])

    combined = "\n\n".join(
        part for part in (contributing_text, security_text, pr_template_body, issue_template_body) if part
    )
    low = combined.lower()
    target_branch, branch_explicit = _detect_target_branch(contributing_text, default_branch)
    language = _detect_language(pr_template_body or contributing_text or issue_template_body)

    title_convention = (
        "conventional_commits"
        if re.search(
            r"conventional\s+commit|semantic\s+pull\s+request|\b(?:feat|fix)\s*\([^)]+\)\s*:|commit\s+message\s+convention",
            low,
        )
        else "standard"
    )
    requires_dco = bool(
        re.search(r"signed-off-by|developer\s+certificate\s+of\s+origin|\bdco\b|git\s+commit\s+-s\b", low)
    )
    requires_cla = bool(
        re.search(r"\bcla\b|contributor\s+license\s+agreement|cla-assistant|签署\s*cla", low)
    )
    requires_linked_issue = bool(
        re.search(
            r"fixes\s+#|closes\s+#|related\s+issue|link(?:ed)?\s+(?:an?\s+)?issue|关联\s*issue|issue\s+number",
            low,
        )
    )
    private_security_disclosure = bool(
        security_text
        and re.search(
            r"private|do\s+not\s+(?:open|file|report).{0,30}(?:public|issue)|security\s+advis|pgp|email|私密|勿公开",
            security_text.lower(),
        )
    )

    return {
        "source_files": source_files,
        "has_contributing_doc": bool(contributing_text),
        "has_security_policy": bool(security_text),
        "pr_template_path": pr_template_path,
        "issue_template_path": issue_template_path,
        "target_branch": target_branch,
        "target_branch_explicit": branch_explicit,
        "language": language,
        "title_convention": title_convention,
        "requires_dco": requires_dco,
        "requires_cla": requires_cla,
        "requires_linked_issue": requires_linked_issue,
        "private_security_disclosure": private_security_disclosure,
        "test_commands": _detect_test_commands(combined, workflow_texts),
        "pr_template_headings": _extract_headings(pr_template_body),
        "issue_template_headings": _extract_headings(issue_template_body),
    }


def detect_secrets(text: str) -> list[str]:
    hits: list[str] = []
    for name, pattern in _SECRET_PATTERNS:
        if pattern.search(text or ""):
            hits.append(name)
    return hits


def evaluate_draft(guidelines: dict[str, Any], draft: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic pre-submission compliance checks against discovered guidelines."""
    pr_title = str(draft.get("pr_title") or "").strip()
    pr_body = str(draft.get("pr_body") or "")
    issue_body = str(draft.get("issue_body") or "")
    base_branch = str(draft.get("base_branch") or guidelines.get("target_branch") or "main").strip()
    has_dco_signoff = bool(draft.get("has_dco_signoff", False))
    has_diff = bool(draft.get("has_diff", True))
    checks: list[dict[str, Any]] = []

    if not pr_title:
        checks.append({"id": "pr_title_nonempty", "status": "fail", "detail": "PR title must be non-empty."})

    if not has_diff:
        checks.append({"id": "patch_present", "status": "fail", "detail": "No candidate diff attached to PR draft."})

    pr_headings = guidelines.get("pr_template_headings") or []
    if pr_headings:
        matched = sum(1 for h in pr_headings if h.lower() in pr_body.lower())
        ratio = matched / len(pr_headings)
        checks.append(
            {
                "id": "upstream_template",
                "status": "pass" if ratio >= 0.5 else "warn",
                "detail": f"Matched {matched}/{len(pr_headings)} upstream PR template headings.",
            }
        )

    expected_branch = str(guidelines.get("target_branch") or "main")
    branch_ok = base_branch.lower() == expected_branch.lower()
    checks.append(
        {
            "id": "target_branch",
            "status": "pass" if branch_ok else "warn",
            "detail": (
                f"Target branch '{base_branch}' matches repository guideline."
                if branch_ok
                else f"Repository expects '{expected_branch}', draft targets '{base_branch}'."
            ),
        }
    )

    if guidelines.get("title_convention") == "conventional_commits":
        title_ok = bool(_CONVENTIONAL_TITLE_RE.match(pr_title))
        checks.append(
            {
                "id": "title_convention",
                "status": "pass" if title_ok else "fail",
                "detail": (
                    "PR title conforms to Conventional Commits."
                    if title_ok
                    else "PR title does not match Conventional Commits (e.g. 'fix(scope): summary')."
                ),
            }
        )

    if guidelines.get("requires_linked_issue"):
        has_ref = bool(_ISSUE_REF_RE.search(pr_body))
        checks.append(
            {
                "id": "linked_issue",
                "status": "pass" if has_ref else "warn",
                "detail": (
                    "PR body includes a Fixes/Closes/Resolves #<number> reference."
                    if has_ref
                    else "Repository asks for a linked Issue reference (e.g. 'Fixes #123')."
                ),
            }
        )

    if guidelines.get("requires_dco"):
        checks.append(
            {
                "id": "dco_signoff",
                "status": "pass" if has_dco_signoff else "fail",
                "detail": (
                    "DCO Signed-off-by (git commit -s) is enabled."
                    if has_dco_signoff
                    else "Repository requires DCO Signed-off-by; commit with 'git commit -s'."
                ),
            }
        )

    if guidelines.get("requires_cla"):
        checks.append(
            {
                "id": "cla_notice",
                "status": "warn",
                "detail": "Repository mentions a CLA; verify account CLA status before opening PR.",
            }
        )

    if guidelines.get("private_security_disclosure"):
        checks.append(
            {
                "id": "security_policy",
                "status": "warn",
                "detail": "SECURITY.md requests private disclosure for sensitive security issues.",
            }
        )

    secret_hits = detect_secrets("\n".join([pr_title, pr_body, issue_body]))
    checks.append(
        {
            "id": "secret_hygiene",
            "status": "fail" if secret_hits else "pass",
            "detail": (
                f"Potential credentials detected: {', '.join(secret_hits)}."
                if secret_hits
                else "No common secret patterns detected in draft text."
            ),
        }
    )

    fail_count = sum(1 for c in checks if c["status"] == "fail")
    warn_count = sum(1 for c in checks if c["status"] == "warn")
    status = "blocked" if fail_count else ("needs_attention" if warn_count else "ready")
    return {
        "status": status,
        "fail_count": fail_count,
        "warn_count": warn_count,
        "pass_count": sum(1 for c in checks if c["status"] == "pass"),
        "checks": checks,
    }


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="contribution_guard.py",
        description="Discover OSS repository contribution rules and check PR draft compliance.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_disc = sub.add_parser("discover", help="Inspect repository docs, templates, and CI workflows.")
    p_disc.add_argument("--repo", required=True, type=Path, help="Path to local repository checkout.")
    p_disc.add_argument("--default-branch", default="main", help="Fallback branch when not specified in docs.")

    p_chk = sub.add_parser("check", help="Evaluate a PR draft JSON file against discovered repository rules.")
    p_chk.add_argument("--repo", required=True, type=Path, help="Path to local repository checkout.")
    p_chk.add_argument("--draft", required=True, type=Path, help="Path to PR draft JSON file.")
    p_chk.add_argument("--default-branch", default="main", help="Fallback branch when not specified in docs.")
    p_chk.add_argument("--strict", action="store_true", help="Exit 1 on warnings as well as failures.")

    args = parser.parse_args(argv)
    guidelines = discover_guidelines(args.repo, default_branch=args.default_branch)

    if args.cmd == "discover":
        print(json.dumps(guidelines, indent=2, ensure_ascii=False))
        return 0

    draft = json.loads(args.draft.read_text(encoding="utf-8"))
    report = evaluate_draft(guidelines, draft)
    output = {"guidelines": guidelines, "compliance": report}
    print(json.dumps(output, indent=2, ensure_ascii=False))
    if report["status"] == "blocked":
        return 1
    if args.strict and report["status"] != "ready":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main())
