---
name: check-setup
description: After apply.sh, checks whether this repo and your machine are ready for /task. Looks at repo values (.team/config.yml, risk-areas, the CLAUDE.md `## Tools` section, verification table and runtime verification row, team hooks and skills) and personal tools (issue tracker and code host access, Playwright, git hooks), then lists what is missing and who fills it in and how. Read-only; it fixes nothing. Use for "check setup", "check-setup", "I ran apply.sh, what's missing?", "am I ready to use task?".
---

<!--
Source: graded-team-kit/team/skills/check-setup/SKILL.md. Copied into repos by apply.sh as .claude/skills/check-setup/SKILL.md (with check.py). Do not edit the copy; change the source and re-run apply.sh.
Why: values apply.sh cannot fill in (domain_docs, the runtime verification row, the ## Tools methods) and personal tools (logins, Playwright approval) otherwise only turn up in the middle of a task.
-->

# Setup check

`apply.sh` only copies and merges files. Use this skill to check the values the repo owner must fill in and the tools each person needs on their machine. Use `/task` once every required item passes.

**Read-only.** Do not change or create files, settings, labels or git config. The repo owner fixes repo values through a PR (team rules §3); each user sets up their own personal tools.

## 1. Run the script

Run it at the top of the repo (or of the worktree, if you are in one).

```bash
python3 -I -B .claude/skills/check-setup/check.py
```

- Each result line is one item: `<✅|❌|⚠|?> <required|warning> <repo|personal> · item: state → how to fix`.
- **required** means `/task` gets stuck partway without it. **warning** means quality drops without it. `?` means it could not be checked.
- The script does not use the network. `--offline` is still accepted.
- If the script is missing, or it says `team_hook_lib` is an older version, suggest re-running `apply.sh`.

## 2. What the script cannot see

Check these yourself and add them in the same format.

| Level | Where | Item | How to check |
| --- | --- | --- | --- |
| required | personal | Issue tracker access | Call the `Read an issue` method from `## Tools` once on an issue the user names (or one from recent commits). If the tool is missing or returns an auth error, ❌ "log in to the issue tracker (e.g. `/mcp` for an MCP server, or the CLI's login command)" |
| required | personal | Code host access | Run a read-only status command for the tool in `Create a PR` (e.g. `gh auth status`, `glab auth status`). If the tool is missing or not logged in, ❌. Only look at whether it is logged in; do not print tokens |
| warning | repo | Grade labels | If `Add a label` is not `none`, check with a read-only call that `grade-1`, `grade-2` and `grade-3` exist on the code host. If you cannot check, `?` |
| warning | repo | CLAUDE.md `## Workflow` | Whether it has the base branch and the worktree setup commands (install dependencies, copy local env). If the section was deleted because the team defaults apply, ✅ |
| warning | repo | Branch name format | If the repo uses a format other than the team default (`feature/`, `fix/`, ...) (check recent remote branches with `git branch -r`), whether `CLAUDE.md` says so |
| warning | repo | Runtime verification row contents | If the row exists, whether it has the command, the backend and DB it connects to, the URL, and how to log in (where the token goes). List the missing parts |
| warning | repo | `plan_dir` and CLAUDE.md | Whether the plan file location in `## Workflow` matches `plan_dir` and `plan_glob` in `.team/config.yml` |

- Do not judge a file without reading it to the end. Leave what you could not check as `?`.
- Never open secrets. For tokens, `.env.local` and values in config files, only check that they exist (team rules §9).

## 3. Report

Combine the script output and §2 and show it to the user. Count the ✅ lines only, and group the rest by **who fixes it**.

```
check-setup billing-api: required 13/14 passed, warnings 4

❌ Required (fill in first)
- personal · no issue tracker access → log in through /mcp or the issue tracker CLI

⚠ For the repo owner, in a PR
- domain_docs is empty → add domain doc paths to .team/config.yml
- CLAUDE.md runtime verification row missing → start command, profile, DB/cache, URL, how to log in
- Tools: Add a label not filled in → the label command, or none

⚠ On my machine
- git core.hooksPath not set → run the setup script CLAUDE.md names

→ fill in the required items, then use /task
```

- If there is work for the repo owner, gather the files and lines to change so it can go in one PR, and suggest them. Do not change them yourself.
- When the user says they have filled things in, run §1 again and show the result.

## What this skill does not do

- Change or create files, settings, labels or git config (including running apply.sh on the user's behalf)
- Read or print tokens and secrets
- Block `/task` because of warning items
