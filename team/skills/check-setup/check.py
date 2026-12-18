#!/usr/bin/env python3
# Source: graded-team-kit/team/skills/check-setup/check.py. Copied into repos by apply.sh as
# .claude/skills/check-setup/check.py. Do not edit the copy; change the source and re-run apply.sh.
#
# Setup check (check-setup skill). After apply.sh, looks at the repo values people must fill in and the
# tools each person needs on their machine. Read-only: it changes nothing.
#
#   python3 -I -B .claude/skills/check-setup/check.py [repo path] [--required] [--offline]
#     --required  check required items only and print only failures (task §1 runs this at start)
#     --offline   skip checks that need the network (currently there are none; kept for compatibility)
#   Exit code: 0 if no required item is ❌, otherwise 1. Items that could not be checked (?) do not block.
#
# One line per result: "<✅|❌|⚠|?> <required|warning> <repo|personal> · <item>: <state> → <how to fix>"
# Never reads or prints token values; at most checks that they exist (team rules §9).
# Python 3.9+, standard library only.
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
TEAM_HOOKS = ("team_plan_check.py", "team_commit_check.py", "team_worktree_clean.py")
TEAM_SKILLS = ("task", "verify", "write-pr", "review-pr", "check-setup")
DEFAULT_TASK_ID_PATTERN = r"[A-Z][A-Z0-9]+-\d+"
# `## Tools` keys in the repo CLAUDE.md. True = required, False = warning.
TOOLS_KEYS = (
    ("Issue tracker", True),
    ("Read an issue", True),
    ("Comment on an issue", False),
    ("Status when planning starts", False),
    ("Status when the PR opens", False),
    ("Code host", True),
    ("Create a PR", True),
    ("Edit a PR body", False),
    ("Add a label", False),
    ("Read a PR and its diff", False),
    ("Comment on a PR", False),
    ("Team notification", False),
)
# Tags that may appear in markdown and are not placeholders.
HTML_TAGS = {"a", "b", "i", "em", "strong", "br", "hr", "p", "div", "span", "img", "sub", "sup", "kbd",
             "code", "pre", "details", "summary", "table", "thead", "tbody", "tr", "td", "th", "ul", "ol", "li"}

results = []  # (status, level, where, item, state, fix)


def add(ok, level, where, item, state, fix=""):
    status = "?" if ok is None else ("✅" if ok else ("❌" if level == "required" else "⚠"))
    results.append((status, level, where, item, state, fix))


def run(cmd, root, timeout=10):
    try:
        p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip()
    except Exception:
        return -1, ""


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return ""


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def strip_comments(md):
    return re.sub(r"<!--.*?-->", "", md, flags=re.S)


def section(md, title):
    """Text from '## <title>' up to the next '## '. HTML comments removed. None if the section is absent."""
    md = strip_comments(md)
    m = re.search(rf"^##\s+{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", md, flags=re.M | re.S)
    return m.group(1) if m else None


def without_section(md, title):
    return re.sub(rf"^##\s+{re.escape(title)}\s*$.*?(?=^##\s|\Z)", "", md, flags=re.M | re.S)


def is_placeholder(value):
    v = value.strip().strip("`").strip()
    return not v or (v.startswith("<") and v.endswith(">"))


def placeholders(md):
    """Unfilled `<...>` placeholders outside comments, code and the `## Tools` section (checked on its own)."""
    body = without_section(strip_comments(md), "Tools")
    body = re.sub(r"```.*?```", "", body, flags=re.S)
    body = re.sub(r"`[^`\n]*`", "", body)
    found = set()
    for m in re.finditer(r"<([^<>\n]+)>", body):
        inner = m.group(1).strip()
        if re.match(r"(https?|mailto):", inner):  # autolink
            continue
        tag = re.match(r"/?([A-Za-z][A-Za-z0-9]*)\b", inner)
        if tag and tag.group(1).lower() in HTML_TAGS and (inner == tag.group(0) or "=" in inner or inner.endswith("/")):
            continue
        found.add(m.group(0))
    return sorted(found)


def check_tools(md):
    tools = section(md, "Tools")
    if tools is None:
        add(False, "required", "repo", "CLAUDE.md ## Tools", "missing",
            "add the ## Tools section from project-template and fill in how this repo reads issues and opens PRs")
        return
    add(True, "required", "repo", "CLAUDE.md ## Tools", "present")
    for key, required in TOOLS_KEYS:
        m = re.search(rf"^\s*[-*]\s+{re.escape(key)}\s*:(.*)$", tools, flags=re.M)
        level = "required" if required else "warning"
        if not m:
            add(False, level, "repo", f"Tools: {key}", "missing", f"add '- {key}: ...' under ## Tools")
        elif is_placeholder(m.group(1)):
            add(False, level, "repo", f"Tools: {key}", "not filled in (<...>)",
                "write the tool or command, or 'none' if it does not apply")
        else:
            add(True, level, "repo", f"Tools: {key}", m.group(1).strip())


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    required_only = "--required" in sys.argv
    # --offline: accepted for compatibility. No check uses the network at the moment.
    start = os.path.abspath(args[0]) if args else os.getcwd()
    rc, root = run(["git", "rev-parse", "--show-toplevel"], start)
    if rc != 0 or not root:
        print("❌ run this inside a git repo")
        sys.exit(1)

    hooks_dir = os.path.join(root, ".claude", "hooks")
    sys.path.insert(0, hooks_dir)
    try:
        import team_hook_lib as L
    except Exception:
        L = None

    # ── repo: .team/config.yml ──
    cfg_path = os.path.join(root, ".team", "config.yml")
    cfg = L.load_config(root) if L else {}
    if not os.path.exists(cfg_path):
        add(False, "required", "repo", ".team/config.yml", "missing", "run apply.sh")
    else:
        def hole(v):
            return v.startswith("<")  # placeholder left by apply.sh's default file (<tech lead account>)

        tl = cfg.get("tech_lead", "")
        add(bool(tl) and not hole(tl), "required", "repo", "config tech_lead", tl or "empty",
            "write the code host account of the grade 3 approver (INTERFACE §2)")
        pat = cfg.get("task_id_pattern", DEFAULT_TASK_ID_PATTERN)
        try:
            re.compile(pat)
            valid = not hole(pat)
        except re.error:
            valid = False
        add(valid, "required", "repo", "config task_id_pattern", pat if valid else f"{pat} (not a valid regex)",
            "write this repo's issue key format as a regex, e.g. '(PROJ|OPS)-\\d+'")
        if valid and pat == DEFAULT_TASK_ID_PATTERN:
            add(False, "warning", "repo", "config task_id_pattern value", f"{pat} (still the template default)",
                "write this repo's issue key format, e.g. '(PROJ|OPS)-\\d+', so other KEY-123 strings are not taken for issue keys")
        pd = cfg.get("plan_dir", ".plan").strip("/")
        ok = pd == ".plan" or os.path.isdir(os.path.join(root, pd))
        add(ok, "required", "repo", "config plan_dir", pd if ok else f"folder {pd} does not exist",
            "write the real plan file folder (same as the plan file location in CLAUDE.md ## Workflow)")
        dd = (L.domain_docs_problem(cfg, root) if hasattr(L, "domain_docs_problem")
              else "could not check (.claude/hooks is an older version; re-run apply.sh)")
        add(not dd, "warning", "repo", "config domain_docs", dd or cfg.get("domain_docs", ""),
            "write the domain doc paths. If empty, /task checks business rules against the code only")

    # ── repo: risk-areas ──
    ra_path = os.path.join(root, ".team", "risk-areas.yml")
    if not os.path.exists(ra_path):
        add(False, "required", "repo", ".team/risk-areas.yml", "missing", "run apply.sh")
    elif L and not hasattr(L, "ConfigError"):
        add(None, "required", "repo", ".team/risk-areas.yml format",
            "could not check (.claude/hooks is an older version; re-run apply.sh)")
    elif L:
        try:
            ra = L.load_risk_areas(root)
        except L.ConfigError as e:
            add(False, "required", "repo", ".team/risk-areas.yml format", f"cannot be read ({e})",
                "write it as INTERFACE §3 shows. Until it is fixed the plan check reports grade 3 for every plan")
        else:
            add(True, "required", "repo", ".team/risk-areas.yml format", "readable")
            own = [a["id"] for k in ("areas", "shared") for a in ra[k] if a["id"] != "ai-rules"]
            add(bool(own), "warning", "repo", "risk-areas repo areas", ", ".join(own) if own else "only ai-rules",
                "list the places that cannot be rolled back (areas) and the places shared by features (shared). "
                "Without them the path-based grade is always 1")
    if L and hasattr(L, "ConfigError") and os.path.isdir(os.path.join(root, "contracts")):
        errors = L.load_contracts(root)[1]
        add(not errors, "required", "repo", "contracts/ format", "; ".join(errors) if errors else "readable",
            "write each file as INTERFACE §4 shows (paths is required). Until they are fixed the plan check "
            "reports at least grade 2 for every plan")

    # ── repo: team hooks and skills ──
    st = load_json(os.path.join(root, ".claude", "settings.json"))
    cmds = " ".join(h.get("command", "") for ev in (st.get("hooks") or {}).values() for g in ev for h in g.get("hooks", []))
    miss = [h for h in TEAM_HOOKS if h not in cmds or not os.path.exists(os.path.join(hooks_dir, h))]
    add(not miss, "required", "repo", "team hooks", "registered" if not miss else "missing: " + ", ".join(miss),
        "re-run apply.sh")
    miss = [s for s in TEAM_SKILLS if not os.path.exists(os.path.join(root, ".claude", "skills", s, "SKILL.md"))]
    add(not miss, "required", "repo", "team skills", "present" if not miss else "missing: " + ", ".join(miss),
        "re-run apply.sh")

    # ── repo: CLAUDE.md ──
    md = read(os.path.join(root, "CLAUDE.md"))
    if not md:
        add(False, "required", "repo", "CLAUDE.md", "missing", "run apply.sh and fill it in following project-template")
    else:
        holes = placeholders(md)
        add(not holes, "required", "repo", "CLAUDE.md placeholders",
            "none" if not holes else "not filled in: " + ", ".join(holes[:5]),
            "fill in the <...> from project-template, or delete sections that do not apply")
        check_tools(md)
        ver = section(md, "Verification")
        has_table = bool(ver and re.search(r"^\|.*\|\s*$", ver, flags=re.M))
        add(has_table, "required", "repo", "CLAUDE.md verification table", "present" if has_table else "missing",
            "under ## Verification, write a table of commands to run before committing (task §6 runs this table)")
        has_run = bool(ver and re.search(r"^\|\s*\**\s*runtime verification", ver, flags=re.M | re.I))
        add(has_run, "warning", "repo", "CLAUDE.md runtime verification row", "present" if has_run else "missing",
            "add a '| Runtime verification |' row: start command, profile, which DB/backend, URL, how to log in. "
            "Without it, verify asks every time")
        if re.search(r"core\.hooksPath", md):
            _, hp = run(["git", "config", "core.hooksPath"], root)
            add(bool(hp), "warning", "personal", "git core.hooksPath", hp or "not set",
                "set it as CLAUDE.md says (e.g. a script under .githooks/)")

    # ── personal: tools ──
    for tool in ("git", "python3"):
        ok = shutil.which(tool) is not None
        add(ok, "required", "personal", tool, "present" if ok else "missing", "install it")

    # ── Playwright, for repos that list it in .mcp.json ──
    mcp = load_json(os.path.join(root, ".mcp.json"))
    if "playwright" in (mcp.get("mcpServers") or {}):
        local = load_json(os.path.join(root, ".claude", "settings.local.json"))
        en = (st.get("enabledMcpjsonServers") or []) + (local.get("enabledMcpjsonServers") or [])
        ok = "playwright" in en or bool(st.get("enableAllProjectMcpServers") or local.get("enableAllProjectMcpServers"))
        add(ok, "warning", "repo", "Playwright approval", "present" if ok else "missing",
            "re-run apply.sh (enabledMcpjsonServers in settings.json). Without it, verify cannot check screens")
        ok = shutil.which("npx") is not None
        add(ok, "warning", "personal", "npx", "present" if ok else "missing",
            "install Node (the Playwright MCP server starts with npx)")

    # ── output ──
    req_fail = [r for r in results if r[1] == "required" and r[0] == "❌"]
    unknown = [r for r in results if r[0] == "?"]
    shown = req_fail + unknown if required_only else results
    name = os.path.basename(root)
    for s, level, where, item, state, fix in shown:
        line = f"{s} {level} {where} · {item}: {state}"
        if s != "✅" and fix:
            line += f" → {fix}"
        print(line)
    n_req = sum(1 for r in results if r[1] == "required")
    n_warn = sum(1 for r in results if r[1] == "warning" and r[0] != "✅")
    n_ok = sum(1 for r in results if r[1] == "required" and r[0] == "✅")
    print(f"check-setup {name}: required {n_ok}/{n_req} passed, warnings {n_warn}"
          + (f", not checked {len(unknown)}" if unknown else ""))
    if req_fail:
        print("→ fill in the ❌ required items, then use /task")
    else:
        print("→ no required item is missing. You can use /task" + (" (check the ? items again later)" if unknown else ""))
    sys.exit(0 if not req_fail else 1)


if __name__ == "__main__":
    main()
