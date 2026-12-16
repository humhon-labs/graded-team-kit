# Shared functions for the team hooks.
# Source: graded-team-kit/team/hooks/. Copied into repos by apply.sh as .claude/hooks/. Do not edit the copy.
# Formats follow team/INTERFACE.md. Python 3 standard library only (runs on the macOS system python 3.9).
# Uses pyyaml when available; otherwise a small parser that reads only the INTERFACE.md formats.
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import sys

PLAN_SECTIONS = ("Change paths", "Contracts touched", "Temporary assumptions")
DEFAULT_TASK_ID_PATTERN = r"[A-Z][A-Z0-9]+-\d+"


def read_input() -> dict:
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def project_dir(inp: dict) -> str:
    return os.environ.get("CLAUDE_PROJECT_DIR") or inp.get("cwd") or os.getcwd()


def repo_root(path: str, fallback: str) -> str:
    """Top of the git repo (worktrees included) that holds `path`. The task skill works in worktrees outside the
    session folder, so the repo is found from the real file or command location, not CLAUDE_PROJECT_DIR."""
    d = path if os.path.isdir(path) else os.path.dirname(path)
    while d and not os.path.isdir(d):
        d = os.path.dirname(d)
    return git(d, "rev-parse", "--show-toplevel") or fallback if d else fallback


def command_dir(cmd: str, inp: dict, before: str) -> str:
    """The folder a Bash command really runs in: the last `cd <path>` before the `before` pattern, or `git -C <path>`.
    Falls back to the hook input's cwd. Example: `cd ../repo-PROJ-1 && git commit ...` -> ../repo-PROJ-1"""
    base = inp.get("cwd") or project_dir(inp)
    m = re.search(before, cmd)
    head = cmd[:m.start()] if m else cmd
    found = ""
    for mm in re.finditer(r"(?:^|[;&|(]\s*|\s)cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|)]+)", head):
        found = mm.group(1)
    g = re.search(r"\bgit\s+-C\s+(\"[^\"]+\"|'[^']+'|\S+)", cmd[m.start():] if m else "")
    if g:
        found = os.path.join(found.strip("'\"") or ".", g.group(1).strip("'\"")) if found else g.group(1)
    if not found:
        return base
    p = os.path.expanduser(found.strip("'\""))
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(base, p))


def _strip(v: str) -> str:
    v = v.split(" #", 1)[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        v = v[1:-1]
    return v


def load_config(root: str) -> dict:
    cfg = {"task_id_pattern": DEFAULT_TASK_ID_PATTERN, "plan_dir": ".plan", "plan_glob": "*.md"}
    path = os.path.join(root, ".team", "config.yml")
    if not os.path.exists(path):
        return cfg
    for line in open(path, encoding="utf-8"):
        if line.lstrip().startswith("#") or ":" not in line or line.startswith(" "):
            continue
        k, v = line.split(":", 1)
        v = _strip(v)
        if v:
            cfg[k.strip()] = v
    return cfg


def _flow_list(text: str) -> list:
    inner = text.strip()
    inner = inner[1:inner.rindex("]")] if "]" in inner else inner[1:]
    return [_strip(x) for x in re.split(r",\s*", inner) if _strip(x)]


def _uncomment(line: str) -> str:
    """Drop everything from a '#' that is outside quotes."""
    q = None
    for i, ch in enumerate(line):
        if q:
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
            return line[:i]
    return line


def _mini_yaml_items(path: str) -> dict:
    """Reads only the INTERFACE.md §3 format: '- id:' items under top-level keys; paths on one line or several [..]."""
    out, cur_key, item, buf = {}, None, None, None
    for raw in open(path, encoding="utf-8"):
        line = _uncomment(raw).rstrip()
        if not line.strip():
            continue
        if buf is not None:
            buf += " " + line.strip()
            if "]" in line:
                item["paths"] = _flow_list(buf); buf = None
            continue
        if not line.startswith(" ") and line.endswith(":") or re.match(r"^[A-Za-z_]+:\s*\[\]\s*$", line):
            cur_key = line.split(":", 1)[0].strip(); out[cur_key] = []; item = None
            continue
        m = re.match(r"^\s*-\s+(\w+):\s*(.*)$", line)
        if m and cur_key:
            item = {}; out[cur_key].append(item)
            k, v = m.group(1), m.group(2)
        else:
            m = re.match(r"^\s+(\w+):\s*(.*)$", line)
            if not (m and item is not None):
                continue
            k, v = m.group(1), m.group(2)
        if v.startswith("["):
            if "]" in v:
                item[k] = _flow_list(v)
            else:
                buf = v
                if k != "paths":
                    buf = None
        else:
            item[k] = _strip(v)
    return out


def load_yaml(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        import yaml  # use it when installed
        return yaml.safe_load(open(path, encoding="utf-8")) or {}
    except ImportError:
        return _mini_yaml_items(path)
    except Exception:
        return {}


def load_contracts(root: str) -> list:
    d = os.path.join(root, "contracts")
    if not os.path.isdir(d):
        return []
    out = []
    for name in sorted(os.listdir(d)):
        if not name.endswith((".yml", ".yaml")):
            continue
        path = os.path.join(d, name)
        try:
            import yaml
            c = yaml.safe_load(open(path, encoding="utf-8")) or {}
        except ImportError:
            c = {}
            for line in open(path, encoding="utf-8"):
                m = re.match(r"^(name|paths):\s*(.*)$", line)
                if m:
                    c[m.group(1)] = _flow_list(m.group(2)) if m.group(2).startswith("[") else _strip(m.group(2))
        except Exception:
            continue
        out.append({"id": c.get("name") or name.rsplit(".", 1)[0], "paths": c.get("paths") or []})
    return out


def norm_path(p: str, root: str) -> str:
    """INTERFACE.md §1 'reading': drop backticks and a trailing (description); a folder without a glob becomes folder/**."""
    p = p.strip().strip("`").strip()
    p = re.sub(r"\s*\(.*\)\s*$", "", p).strip().strip("`").strip()
    p = p[2:] if p.startswith("./") else p
    if not p:
        return ""
    if p.endswith("/"):
        return p + "**"
    if not any(ch in p for ch in "*?[") and os.path.isdir(os.path.join(root, p)):
        return p.rstrip("/") + "/**"
    return p


def _base(p: str) -> str:
    m = re.search(r"[*?\[]", p)
    return p[: m.start()] if m else p


def overlap(a: str, b: str) -> bool:
    """True when two patterns can match the same file. api/** and api/external/** overlap."""
    if not a or not b:
        return False
    if fnmatch.fnmatch(a, b) or fnmatch.fnmatch(b, a):
        return True
    ba, bb = _base(a), _base(b)
    a_glob, b_glob = ba != a, bb != b
    if a_glob and bb.startswith(ba):
        return True
    if b_glob and ba.startswith(bb):
        return True
    return False


def plan_sections(text: str) -> dict:
    """Collect the '- ' lines under each '## Heading'. Headings are matched case-insensitively by callers."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s*(.+?)\s*$", line)
        if m:
            cur = m.group(1); out.setdefault(cur, [])
            continue
        if cur and re.match(r"^\s*-\s+", line):
            out[cur].append(re.sub(r"^\s*-\s+", "", line).strip())
    return out


def section(sections: dict, title: str):
    """The items of the section whose heading equals `title` (case-insensitive), or None when absent."""
    for k, v in sections.items():
        if k.strip().lower() == title.lower():
            return v
    return None


def is_none(item: str) -> bool:
    """A line that says there is nothing: 'none', 'none (no contracts/)', 'None. reason', 'n/a', '-'."""
    s = item.strip().strip("`").strip()
    if s in ("-", "—"):
        return True
    return re.match(r"^(none|n/a)(?=$|[\s(:.,;—-])", s, re.IGNORECASE) is not None


DOMAIN_DOCS_WARNING = ("⚠ No domain docs: {why}. Business rules in the spec (permissions, states, domain terms) can "
                       "only be checked against code. Fill domain_docs in .team/config.yml (INTERFACE §2)")


def domain_docs_problem(cfg: dict, root: str) -> str:
    """Why domain_docs is unusable (empty, or a listed file is missing), or '' when fine. Never changes the grade."""
    raw = (cfg.get("domain_docs") or "").strip()
    docs = _flow_list(raw) if raw.startswith("[") else ([_strip(raw)] if raw else [])
    if not docs:
        return "domain_docs is empty"
    missing = [d for d in docs if not os.path.exists(os.path.join(root, d))]
    return ("domain_docs files not found: " + ", ".join(missing)) if missing else ""


def in_plan_dir(p: str, plan_dir: str) -> bool:
    """True when a change path is inside the plan folder. Plan files ride along in every task PR, so they are left
    out of risk-area matching (team-grade.md)."""
    d = plan_dir.strip().strip("/")
    return bool(d) and (p == d or p == d + "/**" or p.startswith(d + "/"))


def git(root: str, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def state_dir(root: str) -> str:
    g = git(root, "rev-parse", "--git-common-dir")
    if g and not os.path.isabs(g):
        g = os.path.join(root, g)
    d = os.path.join(g or os.path.join(root, ".git"), "team-hook-state")
    os.makedirs(d, exist_ok=True)
    return d


def emit(event: str, context: str = "", user_msg: str = "", **extra) -> None:
    out = {}
    if context:
        out["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": context}
    if user_msg:
        out["systemMessage"] = user_msg
    out.update(extra)
    if out:
        print(json.dumps(out, ensure_ascii=False))
