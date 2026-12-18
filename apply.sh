#!/usr/bin/env bash
# Puts the team rules into a repo, at the places Claude Code reads them. This folder is the only source.
#
#   ./apply.sh <repo folder> <backend|frontend>[,<area>...]
#
#   e.g. ./apply.sh ~/code/my-service backend
#        ./apply.sh ~/code/monorepo backend,frontend
#
# What it does
#   - Copies the shared files again from the source: .claude/rules/team.md, team-grade.md, area-<area>.md, and
#     every skill in team/skills/. Copies are not edited in the repo.
#   - Copies the team hooks (team/hooks/*.py) to .claude/hooks/.
#   - Writes .claude/LICENSE.graded-team-kit.txt: this kit's license, with a line on top saying it covers only
#     the copied files. The repo's own LICENSE is not touched.
#   - .claude/settings.json: copies it when missing; otherwise adds only what is missing to permissions deny/ask
#     and hooks (the same command only once). Nothing in the repo's file is removed.
#   - frontend area: adds the Playwright MCP server to .mcp.json (used by the verify skill), approves it in the
#     shared settings.json so it also works in worktrees, and ignores .playwright-mcp/ in .gitignore. A "playwright"
#     entry that is already there and is not the one this kit installs is left as it is and not approved.
#   - Looks before it changes anything. It stops, with the repo untouched, when .claude/settings.json or .mcp.json
#     cannot be read as JSON, or when a skill folder it would replace was not installed by this kit.
#   - Creates CLAUDE.md (from project-template/), .team/config.yml and .team/risk-areas.yml only when missing.
#     Existing files are left untouched.
# What it does not do
#   - No git commands (branches, worktrees, commits). People decide the workspace and the commit.
#   - No deleting or overwriting the repo's own files.
#   - No labels, CI workflows or tool logins: those depend on your code host and tools (see README).
set -euo pipefail

usage() { sed -n '4,7p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
[ $# -eq 2 ] || usage

G="$(cd "$(dirname "$0")" && pwd)"
R="$1"; AREAS="$2"
[ -d "$R" ] || { echo "No such folder: $R" >&2; exit 1; }
R="$(cd "$R" && pwd)"

IFS=',' read -r -a AREA_LIST <<< "$AREAS"
for a in "${AREA_LIST[@]}"; do
  [ -f "$G/areas/$a.md" ] || { echo "No such area: $a (available: $(ls "$G/areas" | sed 's/\.md$//' | tr '\n' ' '))" >&2; exit 1; }
done

say() { printf '  %-34s %s\n' "$1" "$2"; }
echo "Target: $R"

# 0. Look before changing anything. A problem found here stops the run with the repo untouched; found later, it
#    would leave the rules and skills copied but the hooks not registered.
problems="$(python3 - "$R" <<'PY'
import json, os, sys
R = sys.argv[1]
def load(rel):
    path = os.path.join(R, rel)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except ValueError as e:
        print(f"{rel} is not valid JSON ({e})")
        return {}
    if not isinstance(data, dict):
        print(f"{rel} must hold one {{...}} object")
        return {}
    return data
def want(rel, name, value, kind, what):
    if value is not None and not isinstance(value, kind):
        print(f'{rel}: "{name}" must be {what}')
        return False
    return True
s = load(".claude/settings.json")
perm = s.get("permissions")
if want(".claude/settings.json", "permissions", perm, dict, "an object"):
    for key in ("deny", "ask"):
        want(".claude/settings.json", "permissions." + key, (perm or {}).get(key), list, "a list")
hooks = s.get("hooks")
if want(".claude/settings.json", "hooks", hooks, dict, "an object"):
    for event, groups in (hooks or {}).items():
        ok = isinstance(groups, list) and all(isinstance(g, dict) and isinstance(g.get("hooks", []), list)
                                              and all(isinstance(h, dict) for h in g.get("hooks", [])) for g in groups)
        if not ok:
            print(f'.claude/settings.json: "hooks.{event}" must be a list of {{"hooks": [...]}} groups')
want(".claude/settings.json", "enabledMcpjsonServers", s.get("enabledMcpjsonServers"), list, "a list")
want(".mcp.json", "mcpServers", load(".mcp.json").get("mcpServers"), dict, "an object")
PY
)"
for sk in "$G"/team/skills/*/; do
  n=$(basename "$sk")
  [ -e "$R/.claude/skills/$n" ] || continue
  grep -qs "Source: graded-team-kit/team/skills/$n/" "$R/.claude/skills/$n/SKILL.md" && continue
  problems="${problems:+$problems
}.claude/skills/$n/ is already there and was not installed by this kit, and apply.sh would replace it. Rename or remove it (or make it call the kit's skill)"
done
if [ -n "$problems" ]; then
  echo "Nothing was changed. Fix this and run again:" >&2
  printf '%s\n' "$problems" | sed 's/^/  ! /' >&2
  exit 1
fi

# 1. Shared files: copy again from the source
mkdir -p "$R/.claude/rules" "$R/.claude/skills" "$R/.claude/hooks" "$R/.team"
cp "$G/team/AGENTS.md" "$R/.claude/rules/team.md"
say ".claude/rules/team.md" "<- team/AGENTS.md"
cp "$G/team/GRADE.md" "$R/.claude/rules/team-grade.md"
say ".claude/rules/team-grade.md" "<- team/GRADE.md"
for a in "${AREA_LIST[@]}"; do
  dst="$R/.claude/rules/area-$a.md"
  # keep a paths: frontmatter the repo added on top
  front=""
  [ -f "$dst" ] && [ "$(head -1 "$dst")" = "---" ] && front="$(awk 'NR==1{next} /^---$/{exit} {print}' "$dst")"
  if [ -n "$front" ]; then
    { echo "---"; echo "$front"; echo "---"; echo; cat "$G/areas/$a.md"; } > "$dst"
    say ".claude/rules/area-$a.md" "<- areas/$a.md (paths: kept)"
  else
    cp "$G/areas/$a.md" "$dst"
    say ".claude/rules/area-$a.md" "<- areas/$a.md"
  fi
done
for hk in "$G"/team/hooks/*.py; do
  cp "$hk" "$R/.claude/hooks/$(basename "$hk")"
done
say ".claude/hooks/team_*.py" "<- team/hooks/ (plan check, commit check, worktree cleanup)"
SKILLS=""
for sk in "$G"/team/skills/*/; do
  n=$(basename "$sk")
  SKILLS="${SKILLS:+$SKILLS, }$n"
  rm -rf "$R/.claude/skills/$n"
  cp -R "$sk" "$R/.claude/skills/$n"
  find "$R/.claude/skills/$n" -name '__pycache__' -type d -prune -exec rm -rf {} +
  say ".claude/skills/$n/" "<- team/skills/$n/"
done
# The copies stay under this kit's license, and the license asks that its text travels with them. The lines on top
# keep it from being read as the license of the repo itself.
{
  echo "This notice covers only the files that graded-team-kit's apply.sh copied into this repository:"
  echo ".claude/rules/team.md, .claude/rules/team-grade.md, .claude/rules/area-*.md, .claude/hooks/team_*.py,"
  echo "and these folders under .claude/skills/: $SKILLS."
  echo "It does not cover the rest of this repository."
  echo
  cat "$G/LICENSE"
} > "$R/.claude/LICENSE.graded-team-kit.txt"
say ".claude/LICENSE.graded-team-kit.txt" "<- LICENSE (covers the copied files only)"

# 2. settings.json: copy when missing, otherwise merge deny/ask and hooks
if [ -f "$R/.claude/settings.json" ]; then
  python3 - "$G/team/settings.json" "$R/.claude/settings.json" <<'PY'
import json, sys
team = json.load(open(sys.argv[1], encoding="utf-8"))
path = sys.argv[2]
repo = json.load(open(path, encoding="utf-8"))
perm = repo.setdefault("permissions", {})
added = 0
for key in ("deny", "ask"):
    cur = perm.setdefault(key, [])
    for item in team["permissions"].get(key, []):
        if item not in cur:
            cur.append(item); added += 1
hooks = repo.setdefault("hooks", {})
for event, groups in team.get("hooks", {}).items():
    cur = hooks.setdefault(event, [])
    have = {h.get("command") for g in cur for h in g.get("hooks", [])}
    for g in groups:
        if any(h.get("command") not in have for h in g.get("hooks", [])):
            cur.append(g); added += 1
if not hooks:
    del repo["hooks"]
json.dump(repo, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
open(path, "a", encoding="utf-8").write("\n")
print(f"  {'.claude/settings.json':<34} added {added} item(s) to the existing file (deny/ask, hooks)")
PY
else
  cp "$G/team/settings.json" "$R/.claude/settings.json"
  say ".claude/settings.json" "<- team/settings.json"
fi

# 2-1. Area tools. Existing entries are left as they are
python3 - "$R" "${AREA_LIST[@]}" <<'PY'
import json, os, sys
R, areas = sys.argv[1], sys.argv[2:]
mcp = {"frontend": {"playwright": {"command": "npx", "args": ["@playwright/mcp@0.0.83", "--isolated"]}}}
def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
def save(path, data):
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")
mp = os.path.join(R, ".mcp.json"); m = load(mp); madd = []
for a in areas:
    for name, conf in mcp.get(a, {}).items():
        servers = m.setdefault("mcpServers", {})
        if name not in servers:
            servers[name] = conf; madd.append(name)
if madd:
    save(mp, m)
    print(f"  {'.mcp.json':<34} added MCP server(s): {', '.join(madd)}")
# Approve area MCP servers in the shared settings.json. Approvals in settings.local.json are outside git and do
# not follow into worktrees. An approval is by name and lets the entry's command run on every teammate's machine
# without a prompt, so only the entry this kit installs is approved. Any other entry under the same name is for a
# person to read and approve.
sp = os.path.join(R, ".claude/settings.json"); st = load(sp); eadd = []
for a in areas:
    for name, conf in mcp.get(a, {}).items():
        have = (m.get("mcpServers") or {}).get(name)
        if have is None or name in (st.get("enabledMcpjsonServers") or []):
            continue
        if have != conf:
            cmd = have.get("command") if isinstance(have, dict) else have
            print(f"  ! .mcp.json already has a \"{name}\" server that is not the one this kit installs "
                  f"(command: {cmd}). It was left as it is and NOT approved. Read it, then approve it yourself "
                  f"(enabledMcpjsonServers in .claude/settings.json) or replace it with: {json.dumps({name: conf})}")
            continue
        st.setdefault("enabledMcpjsonServers", []).append(name); eadd.append(name)
if eadd:
    save(sp, st)
    print(f"  {'.claude/settings.json':<34} approved MCP server(s): {', '.join(eadd)}")
# Keep the snapshots and console logs Playwright MCP leaves in the session folder out of git
if "playwright" in (m.get("mcpServers") or {}):
    gp = os.path.join(R, ".gitignore")
    lines = open(gp, encoding="utf-8").read().splitlines() if os.path.exists(gp) else []
    if not any(l.strip().rstrip("/") in (".playwright-mcp", "/.playwright-mcp") for l in lines):
        with open(gp, "a", encoding="utf-8") as f:
            if lines and lines[-1].strip():
                f.write("\n")
            f.write("# Playwright MCP output (graded-team-kit apply.sh)\n.playwright-mcp/\n")
        print(f"  {'.gitignore':<34} added .playwright-mcp/")
PY

# 3. Repo-owned files: create only when missing
if [ -e "$R/CLAUDE.md" ]; then say "CLAUDE.md" "exists, left as is"
else cp "$G/project-template/CLAUDE.md" "$R/CLAUDE.md"; say "CLAUDE.md" "<- project-template/CLAUDE.md (fill in the <...> blanks)"; fi

if [ -e "$R/.team/config.yml" ]; then say ".team/config.yml" "exists, left as is"
else
  cat > "$R/.team/config.yml" <<'YML'
# Format: graded-team-kit/team/INTERFACE.md §2
tech_lead: <tech lead account>   # required
task_id_pattern: '[A-Z][A-Z0-9]+-\d+'   # issue key regex. Set your own, e.g. 'PROJ-\d+' or '#\d+'
plan_dir: .plan
domain_docs: []   # domain doc paths, filled by the repo owner. e.g. [docs/domain-model.md]
YML
  say ".team/config.yml" "<- default (fill in the blanks)"
fi

if [ -e "$R/.team/risk-areas.yml" ]; then say ".team/risk-areas.yml" "exists, left as is"
else
  cat > "$R/.team/risk-areas.yml" <<'YML'
# Format: graded-team-kit/team/INTERFACE.md §3. Add this repo's irreversible areas
areas:
  - id: ai-rules
    name: AI rules and check criteria
    kind: technical
    paths: ["CLAUDE.md", "AGENTS.md", "GEMINI.md", ".claude/rules/**", ".claude/skills/**",
            ".claude/settings.json", ".claude/hooks/**", ".cursor/rules/**", ".team/**", "contracts/**",
            ".mcp.json"]
    why: changing them changes every teammate's AI behavior and the check criteria
shared: []
YML
  say ".team/risk-areas.yml" "<- default (includes ai-rules)"
fi
grep -q 'id: ai-rules' "$R/.team/risk-areas.yml" || echo "  ! .team/risk-areas.yml has no ai-rules item. Add it (INTERFACE.md §3)"
grep -q '\.mcp\.json' "$R/.team/risk-areas.yml" || echo "  ! .team/risk-areas.yml does not list .mcp.json. Add \".mcp.json\" to the paths of the ai-rules item: a change there changes what runs on every teammate's machine (INTERFACE.md §3)"

# 4. Things to check
echo
[ "${#AREA_LIST[@]}" -gt 1 ] && echo "  ! More than one area. Add a paths: frontmatter on top of each area file (see the area file's header comment)"
lines=$(wc -l < "$R/CLAUDE.md" | tr -d ' ')
if [ "$lines" -le 200 ]; then echo "  CLAUDE.md: $lines lines (within 200)"; else echo "  ! CLAUDE.md: $lines lines, over 200"; fi
if [ -f "$R/.gitignore" ] && grep -qE '^/?\.claude/?\*?$' "$R/.gitignore"; then
  echo "  ! .gitignore ignores .claude. Add !.claude/rules/, !.claude/skills/, !.claude/hooks/, !.claude/settings.json and !.claude/LICENSE.graded-team-kit.txt exceptions so the team shares them"
fi
if python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("worktree",{}).get("bgIsolation")=="none" else 1)' "$R/.claude/settings.json" 2>/dev/null; then
  echo "  ! .claude/settings.json has worktree.bgIsolation: none. Background sessions would edit the shared checkout (team rules §8). Remove it"
fi
dd_msg=$(python3 -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import team_hook_lib as L; print(L.domain_docs_problem(L.load_config(sys.argv[2]), sys.argv[2]))' "$R/.claude/hooks" "$R" 2>/dev/null || true)
[ -n "$dd_msg" ] && echo "  ! No domain docs: ${dd_msg}. List them in domain_docs in .team/config.yml; without them /task cannot check domain rules (permissions, states, terms) (INTERFACE §2)"
grep -q '^## Tools' "$R/CLAUDE.md" || echo "  ! CLAUDE.md has no '## Tools' section. Copy it from project-template/CLAUDE.md: the skills read the issue tracker and code host commands from there"
grep -q 'Flag mechanism:' "$R/CLAUDE.md" || echo "  ! CLAUDE.md has no 'Flag mechanism:' line. Write where flags live, or none and the issue that will build one (team rules §4)"
echo "  No git operations were run. Ship rule changes in their own PR (grade 3), separate from task PRs"
echo
echo "  Next: open Claude Code in the repo and run /check-setup to see which values and personal tools are missing."
echo "        Use /task once every required item passes. To run it directly: python3 -I -B .claude/skills/check-setup/check.py"
