#!/usr/bin/env python3
# Plan check hook (PostToolUse: Write|Edit|MultiEdit).
# Source: graded-team-kit/team/hooks/. Copied into repos by apply.sh as .claude/hooks/. Do not edit the copy.
# Every time a plan file is written or edited:
#   1. Checks the three required sections (Change paths, Contracts touched, Temporary assumptions).
#   2. Matches change paths against .team/risk-areas.yml and contracts/ to compute a path-based expected grade (1-3).
#      Paths inside the plan folder (plan_dir) are left out. The grade from *what* changes is decided separately by
#      the AI with the grading questions in team-grade.md.
#      A risk-areas.yml or contract file that is there but cannot be read is never taken as "nothing touched":
#      the grade is 3 (risk-areas.yml) or at least 2 (a contract) until the file is fixed.
#   3. Returns the result to Claude (used on the plan confirmation screen and in the PR's expected grade).
#   4. Tells the user when change paths were added, the touched areas grew or the grade went up since last time.
#      A path already inside an earlier one (src/orders/api.py after src/orders/**) is not an addition.
# Never blocks work. Always exits 0.
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ in the repo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    import team_hook_lib as L

    inp = L.read_input()
    fp = (inp.get("tool_input") or {}).get("file_path") or ""
    if not fp.endswith(".md"):
        return
    fp = os.path.abspath(fp if os.path.isabs(fp) else os.path.join(inp.get("cwd") or L.project_dir(inp), fp))
    root = L.repo_root(fp, L.project_dir(inp))  # a plan file in a worktree is judged in that worktree
    cfg = L.load_config(root)
    rel = os.path.relpath(os.path.realpath(fp), os.path.realpath(root))
    plan_dir = cfg.get("plan_dir", ".plan").strip("/")
    if not (rel.startswith(plan_dir + "/") and fnmatch.fnmatch(os.path.basename(rel), cfg.get("plan_glob", "*.md"))):
        return
    m = re.search(cfg.get("task_id_pattern", L.DEFAULT_TASK_ID_PATTERN), os.path.basename(rel))
    if not m or not os.path.exists(fp):
        return
    key = m.group(0)

    with open(fp, encoding="utf-8") as f:
        sec = L.plan_sections(f.read())
    missing = [s for s in L.PLAN_SECTIONS if L.section(sec, s) is None]
    paths = [L.norm_path(p, root) for p in (L.section(sec, "Change paths") or []) if not L.is_none(p)]
    paths = [p for p in paths if p and not L.in_plan_dir(p, plan_dir)]
    contracts = [p for p in (L.section(sec, "Contracts touched") or []) if not L.is_none(p)]

    unreadable = []  # (grade, id, message): a file the grade depends on is there but cannot be read
    try:
        risk = L.load_risk_areas(root)
    except L.ConfigError as e:
        risk = {"areas": [], "shared": []}
        unreadable.append((3, "risk-areas.yml", f"⚠ .team/risk-areas.yml cannot be read ({e}). Risk areas could not "
                           "be matched, so the path-based grade is 3 until the file is fixed (INTERFACE §3)"))
    contract_defs, contract_errors = L.load_contracts(root)
    for err in contract_errors:
        name, _, why = err.partition(": ")
        unreadable.append((2, name, f"⚠ {name} cannot be read ({why}). Its paths could not be matched, so the "
                           "path-based grade is at least 2 until the file is fixed (INTERFACE §4)"))
    hits = []  # (grade, group, id, name, kind)
    for a in risk.get("areas") or []:
        if any(L.overlap(p, L.norm_path(r, root)) for p in paths for r in a.get("paths") or []):
            hits.append((3, "areas", a.get("id"), a.get("name") or a.get("id"), a.get("kind") or "technical"))
    for a in risk.get("shared") or []:
        if any(L.overlap(p, L.norm_path(r, root)) for p in paths for r in a.get("paths") or []):
            hits.append((2, "shared", a.get("id"), a.get("name") or a.get("id"), ""))
    for c in contract_defs:
        if any(L.overlap(p, L.norm_path(r, root)) for p in paths for r in c.get("paths") or []):
            hits.append((2, "contract", c["id"], c["id"], ""))
    grade = max([h[0] for h in hits] + [u[0] for u in unreadable] + [2 if contracts else 1])

    lines = [f"[plan check] {key} expected grade {grade} (path-based)",
             "This grade only looks at change paths and contracts touched. Decide the grade from what changes "
             "(irreversible changes, existing API shape, personal data and permissions, unknowns) with the grading "
             "questions in team-grade.md, and use the higher of the two"]
    if hits:
        lines.append("Touched: " + ", ".join(f"{h[2]}({h[1]}{', ' + h[4] if h[4] else ''})" for h in hits))
    elif contracts:
        lines.append("Touched: contracts listed in the plan: " + ", ".join(contracts))
    else:
        lines.append("Touched: unknown" if unreadable else "Touched: nothing")
    for u in unreadable:
        lines.append(u[2] + ". Do not read this as nothing touched. Tell the user; the fix goes in its own PR "
                     "(team rules §3)")
    dd = L.domain_docs_problem(cfg, root)
    if dd:
        lines.append(L.DOMAIN_DOCS_WARNING.format(why=dd)
                     + ". Put this warning on the plan confirmation screen and in the PR's open uncertainties")
    if missing:
        lines.append("Missing required sections: " + ", ".join(f"## {s}" for s in missing)
                     + " (use the heading exactly; write '- none' when empty)")
    if not paths and "Change paths" not in missing:
        lines.append("Change paths is empty. List repo-relative paths as '- path (description)'")
    biz = [h for h in hits if h[4] == "business"]
    if biz:
        lines.append("Stop point: " + ", ".join(h[2] for h in biz) + " is kind: business. Do not implement that part "
                     "until the product owner confirms it (team rules §3)")
    if any(h[4] == "technical" for h in hits):
        lines.append("A kind: technical area is touched. Implement it, but state in the PR that tech lead approval "
                     "is needed before merge")

    # compare with last time
    sp = os.path.join(L.state_dir(root), f"plan-{key}.json")
    prev = L.read_json(sp)  # None on the first run, and when the state file cannot be read
    prev = prev if isinstance(prev, dict) else None
    hit_ids = {f"{h[1]}:{h[2]}" for h in hits}
    now_ids = sorted(hit_ids | {f"unreadable:{u[1]}" for u in unreadable})
    L.write_json(sp, {"grade": grade, "hits": now_ids, "paths": sorted(set(paths))})
    new_ids = sorted(set(now_ids) - set(prev.get("hits", []))) if prev is not None else []
    # Paths to compare with: none on the first run, in a state file from before paths were stored, or while the
    # plan had no paths yet (filling in a draft is not growth).
    before = (prev or {}).get("paths") or []
    added = [p for p in sorted(set(paths)) if not any(L.covers(q, p) for q in before)] if before else []
    grew = prev is not None and (grade > prev.get("grade", 1) or bool(new_ids) or bool(added))
    user_msg = ""
    if prev is None or grew:
        new_hits = [i for i in new_ids if i in hit_ids]
        added_text = ", ".join(added[:8]) + (f" and {len(added) - 8} more" if len(added) > 8 else "")
        what = ["first run"] if prev is None else (
            ([f"grade {prev.get('grade')} -> {grade}"] if grade != prev.get("grade") else [])
            + (["newly touched: " + ", ".join(new_hits)] if new_hits else [])
            + (["change paths added: " + added_text] if added else []))
        user_msg = f"Plan check {key}: path-based expected grade {grade}" + (f" ({', '.join(what)})" if what else "")
        for u in unreadable:
            if prev is None or f"unreadable:{u[1]}" in new_ids:
                user_msg += "\n" + u[2]
        if dd and prev is None:
            user_msg += "\n" + L.DOMAIN_DOCS_WARNING.format(why=dd)
        if added:
            lines.append("Change paths added since the last check: " + added_text)
        if grew:
            lines.append("The scope grew or the grade went up since last time. If change paths were added, confirm "
                         "the user was asked and answered (team rules §2). If it is now grade 3, stop and get approval")
    L.emit("PostToolUse", "\n".join(lines), user_msg)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never block work
        print(json.dumps({"systemMessage": f"Plan check hook error (work continues): {e}"}, ensure_ascii=False))
    sys.exit(0)
