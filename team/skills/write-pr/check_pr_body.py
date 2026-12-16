#!/usr/bin/env python3
# PR body check (write-pr §6). Run it on the body file before creating or editing a PR with any tool.
# Source: graded-team-kit/team/skills/write-pr/. Copied into repos by apply.sh as .claude/skills/write-pr/.
# Do not edit the copy.
#
#   python3 -I -B .claude/skills/write-pr/check_pr_body.py <body-file> [--title "<PR title>"] [--repo <path>]
#
# Checks:
#   - every work record section exists and is not empty (write "none" when it does not apply)
#   - "## Expected grade" answers each grading question in team-grade.md, one line each
#   - the title, when given, contains an issue key (task_id_pattern in .team/config.yml)
# Exit codes: 0 ok; 1 problems (fix the body and run again); 2 only the title has no issue key (ask the user
# whether the work really has no issue). Reads only; changes nothing.
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

SECTIONS = ("Purpose", "Expected grade", "Key decisions", "Contracts changed and impact", "Verification evidence",
            "Temporary assumptions", "Open uncertainties and known limits", "How to roll back")
GRADE_QUESTIONS = ("Persists after rollback", "Service-wide impact", "Who else must know")
DEFAULT_TASK_ID_PATTERN = r"[A-Z][A-Z0-9]+-\d+"


def body_sections(text: str) -> dict:
    """Heading (lower-cased) -> joined non-blank text under it. Only '## ' headings start a section."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1).strip().lower()
            out[cur] = ""
        elif cur is not None and line.strip() and not line.strip().startswith("<!--"):
            out[cur] += line.strip() + "\n"
    return out


def find(sections: dict, name: str):
    """Text of the section whose heading starts with `name` (case-insensitive), or None."""
    for h, v in sections.items():
        if h.startswith(name.lower()):
            return v
    return None


def body_problems(text: str) -> list:
    sec = body_sections(text)
    missing = [s for s in SECTIONS if find(sec, s) is None]
    empty = [s for s in SECTIONS if s not in missing and not find(sec, s).strip()]
    problems = []
    if missing:
        problems.append("missing sections: " + ", ".join(f"## {s}" for s in missing))
    if empty:
        problems.append("empty sections: " + ", ".join(f"## {s}" for s in empty) + " (write 'none' if not applicable)")
    grade = find(sec, "Expected grade")
    if grade:
        low = grade.lower()
        gmiss = [q for q in GRADE_QUESTIONS if q.lower() not in low]
        if gmiss:
            problems.append("## Expected grade does not answer: " + ", ".join(gmiss)
                            + " (one line per question with the answer and the reason, as team-grade.md shows)")
    return problems


def task_id_pattern(repo: str) -> str:
    path = os.path.join(repo, ".team", "config.yml")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            m = re.match(r"^task_id_pattern:\s*(.+?)\s*$", line)
            if m:
                v = m.group(1).split(" #", 1)[0].strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                    v = v[1:-1]
                if v:
                    return v
    return DEFAULT_TASK_ID_PATTERN


def repo_root(start: str) -> str:
    try:
        r = subprocess.run(["git", "-C", start, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=5)
        return r.stdout.strip() or start
    except Exception:
        return start


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description="Check a PR body file against the write-pr work record format.")
    ap.add_argument("body_file")
    ap.add_argument("--title", default=None)
    ap.add_argument("--repo", default=None, help="repo root (default: the git repo of the current folder)")
    a = ap.parse_args(argv)
    try:
        text = open(a.body_file, encoding="utf-8").read()
    except OSError as e:
        print(f"[PR body check] cannot read {a.body_file}: {e}")
        return 1
    problems = body_problems(text)
    if problems:
        print("[PR body check] The body does not match the write-pr §6 format. " + " / ".join(problems)
              + ". Fix the body file and run this again.")
        return 1
    if a.title is not None:
        pat = task_id_pattern(a.repo or repo_root(os.getcwd()))
        if not re.search(pat, a.title):
            print(f"[PR body check] Body OK. The title has no issue key ({pat}): \"{a.title}\". "
                  "Ask the user whether this work really has no issue.")
            return 2
    print("[PR body check] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
