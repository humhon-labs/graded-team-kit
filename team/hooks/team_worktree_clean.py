#!/usr/bin/env python3
# Finished-worktree cleanup hook (SessionStart).
# Source: graded-team-kit/team/hooks/. Copied into repos by apply.sh as .claude/hooks/. Do not edit the copy.
# One worktree per ticket (team rules §8) piles up folders. When a session opens, remove worktrees whose work is done.
# Uses git only, so it works with any code host. "Done" = the branch was pushed and its remote branch is now gone
# (most hosts delete it on merge). Squash merges leave no trace in git history, so the remote branch is the signal.
# Removes a worktree only when ALL of these hold:
#   - not the main checkout, not the worktree this session runs in, not locked
#   - the branch name contains an issue key (task_id_pattern in .team/config.yml): only worktrees the task skill made
#   - the branch has an upstream, and after `git fetch --prune` that remote branch no longer exists
#   - the local branch tip equals the last remote tip this hook saw (no commits after the last push)
#   - no modified or new files (`git worktree remove` without --force succeeds)
#   - no ignored file a person may have written by hand. `git worktree remove` deletes ignored files without
#     asking, so the hook looks first: a worktree holding a file whose name matches worktree_keep_ignored in
#     .team/config.yml (default .env, .env.*, *.local) is kept. Other ignored files (dependencies, build output,
#     logs) go with the folder.
# Otherwise it keeps the worktree and says why. It never deletes remote branches. It deletes the local branch only
# with `git branch -d` (git refuses unless it is merged); otherwise it keeps the branch and says so.
# The last remote tip of each candidate branch is remembered in .git/team-hook-state/worktree-remote-tips.json,
# because `fetch --prune` removes the remote-tracking ref together with its history.
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FETCH_TIMEOUT = 20
STATUS_TIMEOUT = 15


def worktrees(root: str) -> list:
    out, cur = [], {}
    for line in (subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"],
                                capture_output=True, text=True).stdout or "").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
            continue
        k, _, v = line.partition(" ")
        cur[k] = v or True
    return out


def tracking_ref(L, root: str, br: str) -> tuple:
    """(remote, refs/remotes/<remote>/<branch>) from the branch's upstream config, or ('', '') when never pushed."""
    remote = L.git(root, "config", "--get", f"branch.{br}.remote")
    merge = L.git(root, "config", "--get", f"branch.{br}.merge")
    if not remote or remote == "." or not merge:
        return "", ""
    return remote, "refs/remotes/{}/{}".format(remote, re.sub(r"^refs/heads/", "", merge))


def rev(L, root: str, ref: str) -> str:
    return L.git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}")


def ignored_local_files(path: str, patterns: list):
    """Ignored files in the worktree that match the keep patterns, by file name, or by path when the pattern has a
    '/'. None when they could not be listed. '--ignored=matching' shows a file inside a folder that is not itself
    ignored (apps/web/.env) but only the name of an ignored folder (node_modules/), not what is in it."""
    if not patterns:
        return []
    try:
        r = subprocess.run(["git", "-C", path, "status", "--porcelain", "-z", "--ignored=matching"],
                           capture_output=True, text=True, timeout=STATUS_TIMEOUT)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    out = []
    for entry in r.stdout.split("\0"):
        if not entry.startswith("!! "):
            continue
        rel = entry[3:].rstrip("/")
        if any(fnmatch.fnmatch(rel if "/" in p else os.path.basename(rel), p) for p in patterns):
            out.append(rel)
    return sorted(out)


def main() -> None:
    import team_hook_lib as L

    inp = L.read_input()
    here = L.repo_root(inp.get("cwd") or L.project_dir(inp), L.project_dir(inp))
    if not here or not os.path.isdir(here):
        return
    wts = worktrees(here)
    if len(wts) < 2:
        return
    main_root = wts[0].get("worktree", "")
    subprocess.run(["git", "-C", main_root, "worktree", "prune"], capture_output=True)  # forget folders already gone
    cfg = L.load_config(main_root)
    pat = cfg.get("task_id_pattern", L.DEFAULT_TASK_ID_PATTERN)
    keep = L.keep_ignored_patterns(cfg)
    cands = []  # (path, branch, head, remote, tracking ref)
    for w in worktrees(main_root)[1:]:
        path, br = w.get("worktree", ""), str(w.get("branch", "")).replace("refs/heads/", "")
        if not br or w.get("locked") or w.get("bare") or not re.search(pat, br):
            continue
        if os.path.realpath(path) == os.path.realpath(here):
            continue
        remote, ref = tracking_ref(L, main_root, br)
        if ref:
            cands.append((path, br, str(w.get("HEAD", "")), remote, ref))
    if not cands:
        return

    state_path = os.path.join(L.state_dir(main_root), "worktree-remote-tips.json")
    try:
        tips = json.load(open(state_path))
    except Exception:
        tips = {}
    for _, br, _, _, ref in cands:  # remember tips before prune removes them
        sha = rev(L, main_root, ref)
        if sha:
            tips[br] = sha
    json.dump(tips, open(state_path, "w"))

    failed = []
    for remote in sorted({c[3] for c in cands}):
        try:
            r = subprocess.run(["git", "-C", main_root, "fetch", "--prune", "--quiet", remote],
                               capture_output=True, text=True, timeout=FETCH_TIMEOUT)
            ok = r.returncode == 0
        except Exception:
            ok = False
        if not ok:
            failed.append(remote)

    done, kept = [], []
    for path, br, head, remote, ref in cands:
        if remote in failed:
            continue
        now = rev(L, main_root, ref)
        if now:
            tips[br] = now
            continue  # remote branch still there: not finished. Say nothing
        name = os.path.basename(path)
        last = tips.get(br)
        if not last:
            kept.append(f"{name} (remote branch is gone, but this hook never saw its last pushed commit)")
            continue
        if head != last:
            kept.append(f"{name} (has commits that were never pushed)")
            continue
        local = ignored_local_files(path, keep)
        if local is None:
            kept.append(f"{name} (could not list its ignored files)")
            continue
        if local:
            more = f" and {len(local) - 5} more" if len(local) > 5 else ""
            kept.append(f"{name} (has ignored local files that would be deleted: {', '.join(local[:5])}{more})")
            continue
        r = subprocess.run(["git", "-C", main_root, "worktree", "remove", path], capture_output=True, text=True)
        if r.returncode != 0:
            kept.append(f"{name} (has modified or new files)")
            continue
        tips.pop(br, None)
        b = subprocess.run(["git", "-C", main_root, "branch", "-d", br], capture_output=True, text=True)
        done.append(name + ("" if b.returncode == 0 else f" (local branch {br} kept: git does not see it merged)"))
    json.dump(tips, open(state_path, "w"))

    msg = []
    if done:
        msg.append("Removed finished worktrees: " + ", ".join(done))
    if kept:
        msg.append("Remote branch gone but kept: " + "; ".join(kept)
                   + ". Check them (move local files you still need), then remove with git worktree remove")
    if failed:
        msg.append("Worktree cleanup skipped for remote(s) " + ", ".join(failed) + " (git fetch failed)")
    if msg:
        L.emit("SessionStart", " / ".join(msg), " / ".join(msg))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # a cleanup failure never blocks the session
    sys.exit(0)
