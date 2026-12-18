# Shared functions for the team hooks.
# Source: graded-team-kit/team/hooks/. Copied into repos by apply.sh as .claude/hooks/. Do not edit the copy.
# Formats follow team/INTERFACE.md. Python 3 standard library only (runs on the macOS system python 3.9).
# YAML is read by one small reader for the INTERFACE.md formats, on every machine. No pyyaml, even when installed:
# the grade must not depend on what a machine has. A file outside the formats is an error, never "nothing there".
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
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for line in lines:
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


class ConfigError(Exception):
    """A file the grade depends on is there but is not in its INTERFACE.md format. Callers report it and raise the
    grade; they never read it as 'nothing configured'."""


_ENTRY = re.compile(r"^([A-Za-z_][\w.-]*|\"[^\"]*\"|'[^']*'):(?:\s+(.*))?$")


def _is_item(text: str) -> bool:
    return text == "-" or text.startswith("- ")


def _scalar(v: str, n: int) -> str:
    v = v.strip()
    if v[:1] in ("'", '"'):
        if len(v) < 2 or v[-1] != v[0] or v[0] in v[1:-1]:
            raise ConfigError(f"line {n}: the quoted value {v} is not closed on this line")
        return v[1:-1]
    if v[:1] in ("{", "[", "|", ">", "&", "!"):
        raise ConfigError(f"line {n}: '{v[:1]}' values are not read here (only text, [a, b] lists and '- ' lists)")
    return v


def _flow_end(s: str) -> int:
    """Index of the ']' that closes a '[a, b]' list, skipping quoted text. -1 when it is not closed."""
    q = None
    for i, ch in enumerate(s):
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch == "]":
            return i
    return -1


def _flow_items(s: str, n: int) -> list:
    end = _flow_end(s)
    items, cur, q = [], "", None
    for ch in s[1:end]:
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch == ",":
            items.append(cur); cur = ""
            continue
        elif ch in "[{}":
            raise ConfigError(f"line {n}: a '[' is not closed, or a list holds another list or a {{...}}")
        cur += ch
    if s[end + 1:].strip():
        raise ConfigError(f"line {n}: text after ']'")
    return [_scalar(x, n) for x in items + [cur] if x.strip()]


def _inline(L: list, i: int, ind: int, v: str) -> tuple:
    """The value that starts on line i with text v: a [a, b] list (may run over several lines) or plain text (may
    continue on deeper-indented lines). Returns (value, next index)."""
    n = L[i][0]
    if v.startswith("["):
        while _flow_end(v) < 0:
            i += 1
            if i >= len(L):
                raise ConfigError(f"line {n}: '[' is not closed")
            v += " " + L[i][2]
        return _flow_items(v, n), i + 1
    v, quoted = _scalar(v, n), v[:1] in ("'", '"')
    i += 1
    while not quoted and i < len(L) and L[i][1] > ind and not _is_item(L[i][2]) and not _ENTRY.match(L[i][2]):
        v += " " + L[i][2]; i += 1
    return v, i


def _map(L: list, i: int, ind: int) -> tuple:
    out = {}
    while i < len(L) and L[i][1] == ind and not _is_item(L[i][2]):
        n, m = L[i][0], _ENTRY.match(L[i][2])
        if not m:
            raise ConfigError(f"line {n}: expected 'key: value'")
        k, v = _scalar(m.group(1), n), (m.group(2) or "").strip()
        if k in out:
            raise ConfigError(f"line {n}: key '{k}' appears twice")
        if v:
            out[k], i = _inline(L, i, ind, v)
        elif i + 1 < len(L) and (L[i + 1][1] > ind or L[i + 1][1] == ind and _is_item(L[i + 1][2])):
            out[k], i = _block(L, i + 1)  # '- ' items may sit at the indent of their key
        else:
            out[k], i = None, i + 1
    if i < len(L) and L[i][1] > ind:
        raise ConfigError(f"line {L[i][0]}: indented deeper than the lines above it")
    return out, i


def _list(L: list, i: int, ind: int) -> tuple:
    out = []
    while i < len(L) and L[i][1] == ind and _is_item(L[i][2]):
        n, text = L[i][0], L[i][2]
        rest = text[1:].lstrip(" ")
        if not rest:
            raise ConfigError(f"line {n}: '-' with nothing after it")
        if _ENTRY.match(rest):  # '- id: x': a mapping whose keys line up with the first one
            L[i] = (n, ind + len(text) - len(rest), rest)
            v, i = _map(L, i, L[i][1])
        else:
            v, i = _inline(L, i, ind, rest)
        out.append(v)
    if i < len(L) and L[i][1] > ind:
        raise ConfigError(f"line {L[i][0]}: indented deeper than the lines above it")
    return out, i


def _block(L: list, i: int) -> tuple:
    return (_list if _is_item(L[i][2]) else _map)(L, i, L[i][1])


def parse_yaml_subset(text: str):
    """Reads the part of YAML the INTERFACE.md §3 and §4 formats use: 'key: value' lines, '- ' lists (of text or of
    'key: value' groups), and [a, b] lists. Every value is text. Anything else raises ConfigError with the line
    number; no line is skipped. One reader for every machine, so the result never depends on what is installed."""
    L = []
    for n, raw in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        line = _uncomment(raw).rstrip()
        body = line.lstrip(" ")
        if not body.strip():
            continue
        if body.startswith("\t"):
            raise ConfigError(f"line {n}: a tab is used for indentation (use spaces)")
        L.append((n, len(line) - len(body), body))
    if L and L[0][2] == "---":
        L.pop(0)
    if not L:
        return {}
    out, i = _block(L, 0)
    if i < len(L):
        raise ConfigError(f"line {L[i][0]}: does not line up with the lines above it")
    return out


def _read_yaml(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            return parse_yaml_subset(f.read())
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(str(e))


def _paths(item: dict, where: str) -> list:
    p = item.get("paths")
    if not isinstance(p, list) or not p or not all(isinstance(x, str) and x.strip() for x in p):
        raise ConfigError(f'{where}paths must be a list with at least one path, e.g. paths: ["src/billing/**"]')
    return p


def load_risk_areas(root: str) -> dict:
    """.team/risk-areas.yml as {"areas": [...], "shared": [...]} (INTERFACE.md §3). A missing file has no areas.
    Raises ConfigError when the file is there but not in that format."""
    out = {"areas": [], "shared": []}
    path = os.path.join(root, ".team", "risk-areas.yml")
    if not os.path.exists(path):
        return out
    data = _read_yaml(path)
    if not isinstance(data, dict):
        raise ConfigError("the top level must be the keys areas: and shared:")
    extra = sorted(set(data) - set(out))
    if extra:
        raise ConfigError("unknown top-level key: " + ", ".join(extra) + " (only areas and shared are read)")
    for group in out:
        items = data.get(group) or []
        if not isinstance(items, list):
            raise ConfigError(f"{group}: must be a list of '- id:' items")
        seen = set()
        for n, a in enumerate(items, 1):
            if not isinstance(a, dict) or not isinstance(a.get("id"), str) or not a["id"].strip():
                raise ConfigError(f"{group} item {n}: needs an id")
            where = f"{group} '{a['id']}': "
            if a["id"] in seen:
                raise ConfigError(where + "this id appears twice")
            seen.add(a["id"])
            _paths(a, where)
            if group == "areas" and a.get("kind", "technical") not in ("business", "technical"):
                raise ConfigError(where + f"kind must be business or technical, not {a.get('kind')!r}")
        out[group] = items
    return out


def load_contracts(root: str) -> tuple:
    """([{id, paths}], [error text]) for contracts/*.yml (INTERFACE.md §4). A file that is not in that format is
    left out of the first list and named in the second, so callers can raise the grade for it."""
    d = os.path.join(root, "contracts")
    out, errors = [], []
    if not os.path.isdir(d):
        return out, errors
    for name in sorted(os.listdir(d)):
        if not name.endswith((".yml", ".yaml")):
            continue
        try:
            c = _read_yaml(os.path.join(d, name))
            if not isinstance(c, dict):
                raise ConfigError("the top level must be 'key: value' lines")
            cid = c.get("name")
            out.append({"id": cid if isinstance(cid, str) and cid else name.rsplit(".", 1)[0],
                        "paths": _paths(c, "")})
        except ConfigError as e:
            errors.append(f"contracts/{name}: {e}")
    return out, errors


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
    # A name without a glob may be a folder that does not exist yet, so it also covers everything under it.
    if not a_glob and bb.startswith(a.rstrip("/") + "/"):
        return True
    if not b_glob and ba.startswith(b.rstrip("/") + "/"):
        return True
    return False


def covers(old: str, new: str) -> bool:
    """True when everything `new` can match was already inside `old`. src/billing/** covers src/billing/calc.py,
    and so does the plain name src/billing (see overlap)."""
    if old == new or fnmatch.fnmatch(new, old):
        return True
    return _base(old) == old and new.startswith(old.rstrip("/") + "/")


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


DEFAULT_KEEP_IGNORED = (".env", ".env.*", "*.local")


def keep_ignored_patterns(cfg: dict) -> list:
    """Name patterns of ignored files a person may have written by hand (worktree_keep_ignored in .team/config.yml,
    INTERFACE.md §2). A list in the config replaces the default; [] turns the protection off."""
    raw = cfg.get("worktree_keep_ignored")
    if raw is None:
        return list(DEFAULT_KEEP_IGNORED)
    raw = raw.strip()
    return _flow_list(raw) if raw.startswith("[") else ([_strip(raw)] if raw else [])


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


def read_json(path: str, default=None):
    """The JSON in a state file, or `default` when the file is missing or cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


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
