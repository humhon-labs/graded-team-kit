<p align="center">
  <img src="docs/banner.svg" alt="Graded Team Kit: give each code change the review it needs" width="100%">
</p>

Graded Team Kit helps teams using Claude Code apply the same review policy across repositories.
Each change gets a risk grade from 1 to 3. The grade tells the author who needs to review the change
and when to ask for approval.

## How grading works

Imagine three changes to the same billing service.

| Grade | Example | What the team does |
| --- | --- | --- |
| **1 · Standard review** | Refactor a local helper without changing the result. | Follow the usual PR review process. |
| **2 · Notify affected teams** | Rename a field in the API response used by another team. | Notify consumers and give them time to raise concerns. The default window is 24 hours. |
| **3 · Require approval** | Change how the service calculates and stores invoice totals. | Get tech lead approval before merge. Changes to business policy also need product owner approval. |

Claude checks what survives a rollback, whether a mistake could affect the entire service, and who else
needs to know. A hook checks the planned file paths against each repository's risk areas and contracts.
The higher grade wins. For example, a local refactor in a designated high-risk path still gets grade 3.

See the [grading criteria](team/GRADE.md) and [repository configuration](team/INTERFACE.md).

## From issue to pull request

1. **Plan.** `/task PROJ-123` prepares a worktree and records the expected grade. For grade 3, it asks for plan confirmation before implementation.
2. **Test and verify.** Write a failing test, implement the change, then use `/verify` to check the running app and record the results.
3. **Open the PR.** `/write-pr` reassesses the actual diff, records the evidence for each grading decision and applies the corresponding `grade-1`, `grade-2` or `grade-3` label.
4. **Review.** A reviewer can run `/review-pr` to compare the diff with the issue, grade and verification evidence.

**Status · v0.1.0** — The end-to-end `/task` skill is in development. The plan hook reports risk and scope
changes. To enforce grade 3 approval at merge time, configure required reviews on your code host.

## Applying to a repo

You need Claude Code, Bash and Python 3. The kit assumes no particular issue tracker, code host or chat tool.
Each project lists its own tools and commands in the `## Tools` section of its `CLAUDE.md`.

**Before installing**, check for custom files at the [managed paths](#layout). Each run replaces the kit's
rules, hooks and same-named skill directories. Keep shared edits in Graded Team Kit and rerun `apply.sh`
to distribute them. The script runs no Git commands.

Clone this repository and run `apply.sh` with the path to your existing project in place of `~/code/my-service`.

```bash
git clone https://github.com/humhon-labs/graded-team-kit.git ~/graded-team-kit
cd ~/graded-team-kit
./apply.sh ~/code/my-service backend
```

Use `backend`, `frontend` or `backend,frontend` as the second argument. For frontend projects the installer
also configures Playwright MCP and enables it in the shared Claude Code settings.

1. Review the changes in your project. The installer merges `.claude/settings.json` and creates `CLAUDE.md`,
   `.team/config.yml` and `.team/risk-areas.yml` only if they are missing.
2. **A repo with both backend and frontend:** apply both areas and add a `paths:` frontmatter (`backend/**`,
   `frontend/**`) on top of each area file. The area file's header comment shows the format.
3. Fill in `CLAUDE.md`. If the repo already had one, reorganize it into the template's sections and remove what the
   team and area rules already say. Keep it within 200 lines.
4. **Fill in `## Tools`.** This is where the skills learn how to read an issue, move its status, create a PR from a
   body file, add a label, read a PR and comment. Write the exact commands or MCP tools your team uses, for example:
   ```
   - Issue tracker: GitHub Issues
   - Read an issue: gh issue view <number> --comments
   - Code host: GitHub
   - Create a PR: gh pr create --base <target> --title "<title>" --body-file <file>
   - Add a label: gh pr edit <number> --add-label grade-<N>
   ```
   A key the repo does not use is `none`. When a key the skill needs is missing, the skill asks instead of guessing.
5. Fill in `.team/config.yml` (`tech_lead`, `task_id_pattern`, `plan_dir`, `domain_docs`) and add the repo's
   irreversible and shared areas to `.team/risk-areas.yml`. Formats are in `team/INTERFACE.md`.
6. Create the `grade-1`, `grade-2`, `grade-3` labels in your code host once per repo, and make the tech lead a
   required reviewer for grade 3 changes (branch protection, CODEOWNERS or a required check). Labels alone block
   nothing.
7. Check `.gitignore`. A repo that ignores `.claude/*` needs exceptions for `rules/`, `skills/`, `hooks/` and
   `settings.json`, or teammates will not see the same files.
8. Open Claude Code in the repo and run `/check-setup`. Use `/task` once every required item passes.
9. When this source changes, announce it and re-run `apply.sh` in each repo (a grade 3 PR).

## First time for each developer

1. Make sure Claude Code can use the tools named in the repo's `## Tools`: install and log in to the CLI, or
   connect the MCP server with `/mcp`. Never hand tokens or passwords to Claude.
2. Prepare the repo as its `CLAUDE.md` says under `## Read first` and `## Verification` (dependencies, local env
   file, a dev account). `/task` creates a separate worktree per issue and runs the setup commands from
   `## Workflow` there.
3. Approve the repo's MCP servers when Claude Code asks (for example Playwright in web repos).
4. Run `/check-setup`, then try `/task` on a small issue.

## Layout

| Layer | Source | Copied to | Holds |
| --- | --- | --- | --- |
| Team rules | `team/AGENTS.md` | `.claude/rules/team.md` | The same way of working in every repo: issues and plan files, change grades and stop points, what each environment allows, reporting, observability, tests, git and PRs, security |
| Grade criteria | `team/GRADE.md` | `.claude/rules/team-grade.md` | Grading questions and the case list behind team rules §3 |
| Team skills | `team/skills/task/` | `.claude/skills/task/` | **In development.** `/task PROJ-123` runs one issue end to end: read the issue, worktree, plan file and expected grade, plan review, tests first, repo checks and runtime verification, self-review, PR, issue comment |
| | `team/skills/write-pr/` | `.claude/skills/write-pr/` | Commit, run repo checks, push, write the PR work record, check it with `check_pr_body.py`, open the PR with the repo's own tool |
| | `team/skills/verify/` | `.claude/skills/verify/` | Runtime verification: start the app and check it like a user (Playwright MCP for web); a human checklist for what cannot be automated |
| | `team/skills/review-pr/` | `.claude/skills/review-pr/` | Review one PR with your own Claude, against the rules, the task scope, the expected grade and the work record. Comments only after you confirm |
| | `team/skills/check-setup/` | `.claude/skills/check-setup/` | After `apply.sh`, shows which repo values and personal tools are still missing |
| Team hooks | `team/hooks/*.py` | `.claude/hooks/` + `hooks` in settings | Plan check (required sections, path-based expected grade, scope growth), commit check (issue key in the subject), finished-worktree cleanup at session start. Python 3 standard library only |
| Team permissions | `team/settings.json` | merged into `.claude/settings.json` | deny/ask rules that back the team rules, and the hook registrations |
| Area rules | `areas/backend.md`, `areas/frontend.md` | `.claude/rules/area-<area>.md` | Starter rules for one kind of repo. Replace them with what repeats across your own repos |
| Repo template | `project-template/CLAUDE.md` | `CLAUDE.md` (only when missing) | What is risky in this code and where the source of truth is, plus `## Tools`. A skeleton with `<...>` blanks |
| | `project-template/.claude/rules/_example.md` | `.claude/rules/<topic>.md` | Example of a rule read only when certain paths are touched |
| Formats | `team/INTERFACE.md` | (not copied) | Plan file, `.team/config.yml`, `.team/risk-areas.yml`, `contracts/`, PR marks. Rules and checks both follow it |
| License notice | `LICENSE` | `.claude/LICENSE.graded-team-kit.txt` | This kit's MIT license, with a line on top saying it covers only the copied files. Your repo's own `LICENSE` is not touched |
| Apply script | `apply.sh` | (not copied) | Copies the shared files and merges settings. Runs no git commands |

Team and area rule files have no `paths` frontmatter, so Claude Code reads them at the start of every session. The
repo `CLAUDE.md` does not need to import them.

**Precedence is repo `CLAUDE.md` > area rules > team rules.** Team rules are the default; a repo that must work
differently writes that in its `CLAUDE.md`.

**Add to area rules only what repeated in two or more repos of that area,** and to team rules only what repeated
across areas. Anything from a single repo stays in that repo's `CLAUDE.md`.

## Rules and the checks behind them

A rule file is input the AI reads; it enforces nothing. Rules that must hold are paired with a check.
The table shows what each check reports, which actions it blocks and which decisions depend on your code host.

| Rule | Check | Notes |
| --- | --- | --- |
| Plan file sections and expected grade (team rules §2, §3) | `team_plan_check.py` (PostToolUse) | Reports missing sections, computes a path-based grade, tells the user when scope or grade grows. Does not block |
| Commit subject carries an issue key (team rules §8) | `team_commit_check.py` (PostToolUse) | Sends Claude back to amend before push |
| PR work record format (team rules §8) | `check_pr_body.py`, run by write-pr before any PR create or edit | Missing or empty sections and unanswered grading questions fail; a title without an issue key makes Claude ask |
| One worktree per ticket; clean up finished ones (team rules §8) | `team_worktree_clean.py` (SessionStart) | Removes a worktree only when its remote branch is gone, every commit was pushed, nothing is modified, and it holds no ignored local file such as `.env.local` (`worktree_keep_ignored`). Never deletes remote branches |
| No `--no-verify`, `git add -A`, force push, direct push to `main`/`master`, branch switching in the shared checkout, dumping env (team rules §4, §8, §9) | `team/settings.json` deny | Add your other protected branches (e.g. `develop`, `release/*`) |
| Production database access is done by a person (team rules §4) | `team/settings.json` ask (`mysql`, `mongosh`, `psql`) | It cannot tell dev from prod, so it always asks |
| Do not mix rule files into a task PR (team rules §3) | `ai-rules` item in `.team/risk-areas.yml` | Touching them makes the plan grade 3 |
| Grade 3 needs tech lead approval (team rules §3) | Your code host's required review | Not provided here; it depends on the host |

`settings.json` deny rules stop the command forms an AI usually types; they are not a security boundary. Claude
Code's own documentation notes that calling the same program another way gets through. Keep server-side branch
protection as well.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests build throwaway git repos and run the hooks and `check_pr_body.py` the way Claude Code does.

## Security

Found a way to make the installer, a hook or a check script do something its user did not ask for? Report it privately
as [SECURITY.md](SECURITY.md) describes, not in a public issue.

## License

[MIT](LICENSE). `apply.sh` writes the license next to the files it copies (`.claude/LICENSE.graded-team-kit.txt`), so
the notice stays with them. Keep that file when you commit the copies.
