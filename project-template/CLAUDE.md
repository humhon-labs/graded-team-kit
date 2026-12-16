<!--
Source: graded-team-kit/project-template/CLAUDE.md. apply.sh copies it into a repo as CLAUDE.md only when the repo has none.
After that the repo owns its CLAUDE.md: fill in the placeholders and keep it up to date there.

Maintenance rules. Read these before adding anything to this file.
(Block HTML comments are not loaded into the AI's context. The example comments below are not either.)

1. Add only mistakes that have happened twice or more. Once is an accident; twice is a pattern.
2. Leave out what reading the code already tells you (directory layout, dependencies, architecture overview, style the linter enforces).
3. Write it so it can be checked. Not "run the tests" but "run `X` before committing; if it fails, do not commit".
4. Do not copy numbers into the text; name the file that is the source of truth. Copied numbers drift from the code.
5. Write each fact in one file only and point to it from elsewhere. A fact written in two places goes stale on one side.
6. Do not write personal machine paths (~/code/..., /home/<name>/...). Use $CLAUDE_PROJECT_DIR or repo-relative paths.
7. Knowledge needed only for certain paths goes in .claude/rules/*.md with paths: frontmatter (see .claude/rules/_example.md).
   Multi-step procedures go in .claude/skills/. Anything that must always hold becomes a hook, not a sentence.
8. Do not repeat what the team rules (.claude/rules/team.md) already say. Write only how this repo differs.
9. Keep this file under 200 lines. If it grows past that, move content out as in rule 7.
10. Delete a trap once it is fixed. If it stays, the next person works around a problem that no longer exists.
11. Changing this file is grade 3 (tech lead approval). Do not mix it into an epic PR.

Fill in every <...> and then delete the example comments. Delete any section that does not apply, except
the Workflow, Tools and Verification sections: skills read those, and ask the user when a value is missing.
-->

# <repo name>

<!-- One or two lines: what this is and which repos it works with.
Example (a Go service): Billing API (Go). Serves the web console; invoices are sent through the separate notifications service. -->
<one-line description>

## Read first

- Team rules: `.claude/rules/team.md` (loaded automatically at session start)
- Area rules: `.claude/rules/area-<backend|frontend>.md` (loaded automatically at session start)
- Business terms and confirmed business rules: `domain_docs` in `.team/config.yml` (the task skill reads them before planning)
- Areas that cannot be rolled back: `.team/risk-areas.yml`
- Contracts: `contracts/`

<!-- If a file does not exist yet, write "none (PROJ-123 will create it)". A bare path makes the AI look for a file that is not there.
     Keep @-import lines only for files that actually exist. -->

## Workflow

<!-- Skills read these values. Fill in every line.
Example (a Next.js app): worktree setup is `pnpm install` and copying `.env.local` from the main checkout. -->

- Language for responses, commits, PR bodies and issue comments: <e.g. English>
- Plan file location: `<path>` (team default `.plan/<ISSUE-KEY>.md`; keep `plan_dir` in `.team/config.yml` the same)
- Issue key format: `<PROJ-123>` (keep `task_id_pattern` in `.team/config.yml` the same)
- Base branch: `<main>`
- Branch name format: `<type>/<ISSUE-KEY>-<short-desc>` (e.g. `fix/PROJ-123-short-desc`)
- Worktree setup: `<commands that install dependencies and copy local env files into a new worktree, or none>`
- Merge method: see `## Merge and deploy`
- Repo review skill: <none | skill name (what it checks)>. The `task` self-review and `review-pr` run it alongside the team checks

## Tools

<!-- How skills reach your issue tracker, code host and chat. Name the tool and give the exact command or MCP tool.
If a key is missing or still <...>, the skill asks instead of guessing. Write none where it does not apply.
Example (GitHub): Create a PR: `gh pr create --base <target> --title "<title>" --body-file <file>` -->

- Issue tracker: <e.g. Jira, Linear, GitHub Issues>
- Read an issue: <MCP tool or CLI command>
- Comment on an issue: <how>
- Status when planning starts: <status name, or none>
- Status when the PR opens: <status name, or none>
- Code host: <e.g. GitHub, GitLab, Bitbucket, Gitea>
- Create a PR: <command; takes the body from a file>
- Edit a PR body: <command; takes the body from a file>
- Add a label: <command, or none>
- Read a PR and its diff: <command>
- Comment on a PR: <command>
- Team notification: <how, or none>

## Verification

<!-- Write what actually protects the code: does CI run on PRs, or only a local hook?
Example (a Go service): CI runs only on pushes to main, so PRs get no checks. The commands below are the only automatic verification.
Example (a Next.js app): no CI. A pre-push hook runs lint, type check and unit tests.
The Runtime verification row tells the verify skill how to start the app: command, URL, which backend it talks to, how to log in. -->

| Check | Command | What it proves |
| --- | --- | --- |
| <tests> | `<command>` | <e.g. unit and integration tests pass; do not commit if it fails> |
| <static checks> | `<same command and options as CI>` | <e.g. no lint or type errors; do not commit if it fails> |
| Runtime verification | `<command to start the app>` | <URL, which backend or DB it uses, how to log in (test account, never a password in this file)> |

## Merge and deploy

<!-- Merge method (a table if it differs by branch), branch flow, and where and by whom deploys happen.
Write only what differs from team rules §4 (the environment table).
Example (a Next.js app): only merge commits are allowed. Merging into release is not a prod deploy; a human promotes the build.
Example (a Go service): deploys happen from a separate deployment repo. Do not report "done" after merging; confirm the running version changed. -->

- Merge method: <e.g. squash into main>
- Branches and environments: <e.g. main → dev, release → stage, tag → prod>
- Deploy: <where, and who triggers it>
- How to confirm the running version: <e.g. a /version endpoint, the image tag in the deploy dashboard>
- Flag mechanism: <where flags are defined and toggled, or none (PROJ-123 will build one); see team rules §4>

## Breaks without errors

<!-- Behavior that breaks silently, and what catches it.
Example (a Go service): if the currency rounding mode is dropped, the API still returns 200 with slightly wrong totals.
Only `go test ./internal/billing/ -run Rounding` catches it. -->

## Source of truth for runtime values

<!-- Cases where the value in the code is not the value in production.
Example (a Next.js app): feature flags come from the flag service; the defaults in code apply only when the service has no value.
Example (a Go service): prod and stage settings live in the deployment repo, not in this repo. -->

## Where incident causes show up

<!-- Example (a Go service): the real reason for a 5xx is in the container logs under the `[REQUEST_FAILED]` event.
The caller wraps the response and drops the original message, so the response body alone is not enough. -->

## Path rules

| File | Loaded when (paths) | Content |
| --- | --- | --- |
| `.claude/rules/<topic>.md` | `<path pattern>` | <one line> |
