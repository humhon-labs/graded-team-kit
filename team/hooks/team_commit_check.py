#!/usr/bin/env python3
# Commit check hook (PostToolUse: Bash).
# Source: graded-team-kit/team/hooks/. Copied into repos by apply.sh as .claude/hooks/. Do not edit the copy.
# Right after Claude runs git commit, looks at the commit it just made (team rules §8):
#   - does the subject contain an issue key (task_id_pattern in .team/config.yml)?
# On failure, sends it back to Claude to fix before push (git commit --amend). Merge commits are skipped.
from __future__ import annotations

import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True  # leave no __pycache__ in the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    import team_hook_lib as L

    inp = L.read_input()
    cmd = (inp.get("tool_input") or {}).get("command") or ""
    if not re.search(r"(^|[;&|(\s])git(\s+-C\s+\S+)?\s+commit\b", cmd) or "--dry-run" in cmd:
        return
    # Commits often run as `cd <worktree> && git commit`. Look at the folder the command really ran in.
    root = L.command_dir(cmd, inp, r"\bgit(\s+-C\s+\S+)?\s+commit\b")
    info = L.git(root, "log", "-1", "--format=%ct%n%P%n%s%n%b")
    if not info:
        return
    ts, parents, subject, *body = info.split("\n")
    if len(parents.split()) > 1 or time.time() - int(ts or 0) > 120:
        return  # a merge commit, or not a commit made just now (the commit failed)
    cfg = L.load_config(L.git(root, "rev-parse", "--show-toplevel") or root)
    pat = cfg.get("task_id_pattern", L.DEFAULT_TASK_ID_PATTERN)
    if not re.search(pat, subject):
        reason = (f"[commit check] The subject has no issue key ({pat}): \"{subject}\". Team rules §8 format is "
                  "'<type>: <summary> (PROJ-123)'. Take the key from the branch name; if the work has no issue, "
                  "confirm with the user. Before push, fix it with git commit --amend. If it is already pushed, "
                  "do not rewrite it; tell the user.")
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
