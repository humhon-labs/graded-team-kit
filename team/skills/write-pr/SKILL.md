---
name: write-pr
description: Commits the changes on the current branch, runs the repo checks, pushes, and opens a PR whose body (the work record) follows the team format. Gathers the plan file, commit history and check results to fill in purpose, expected grade, key decisions, contracts changed, verification evidence, temporary assumptions, open uncertainties and how to roll back. Use for "write a PR", "open a PR", "create the PR", "open the PR for PROJ-123", or requests to fix a PR description.
---

<!--
Source: graded-team-kit/team/skills/write-pr/SKILL.md. Copied into repos by apply.sh as .claude/skills/write-pr/SKILL.md. Do not edit the copy; change the source and re-run apply.sh.
If the repo has its own skill that does the same job (e.g. `pr`), delete it or make it call this skill.
-->

# Opening a PR and writing the work record

The work record is read when the owner changes or when something breaks. Its purpose is to leave no code that only its author understands. The AI writes the draft and the author reviews it.

Order: 1 gather material → 2 commit → 3 expected grade → 4 target branch → 5 checks and push → 6 write and check the body → 7 create the PR.
If the commits are already made and pushed, skip §2 and §5. If the request is only to fix a PR body, do §1, §3, §6 and the "edit the body" part of §7.

## 1. Gather material

Write only what you ran and read yourself. Do not fill anything in from memory or from a subagent's summary.

```bash
git status --short
git branch --show-current
git log --oneline <base>..HEAD              # commit history
git diff --stat <base>...HEAD               # size of the change
```

- **Issue key**: find it in the branch name with `task_id_pattern` from `.team/config.yml` (e.g. `fix/PROJ-123-short` → `PROJ-123`). If you cannot find it, ask the user. Do not guess (team rules §2).
- **Plan file**: read the file under `plan_dir` in `.team/config.yml` whose name contains the issue key (`plan_glob`). Without config, use `.plan/<ISSUE-KEY>.md`. Carry `## Change paths`, `## Contracts touched`, `## Temporary assumptions` and `## Runtime verification` (left by the `verify` skill) into the body. If there is no plan file, write "none".
- If there are no changes and no commits, stop and say so.

## 2. Commit (when there are uncommitted changes)

```bash
git add <intended file paths...>            # never git add -A or git add . (denied in settings)
git diff --cached --stat                    # confirm only the intended files are staged
git commit -m "<type>: <summary> (PROJ-123)"
```

- Put the issue key at the end of the subject. `type` follows the branch prefix (`feature/` → `feat`, `fix/` → `fix`, `hotfix/` → `hotfix`, `refactor/` → `refactor`).
- The body says why it was a problem rather than what changed: symptom, cause, fix (team rules §8).
- The plan file (`<plan_dir>/<ISSUE-KEY>.md`) goes into the task commit (team rules §2). It is not a rule file.
- If files outside the plan's change paths, or rule files (`CLAUDE.md`, `.claude/`, `.team/`), are mixed in, leave them out of the commit and tell the user (team rules §3).
- If the commit check hook flags the issue key in the subject, fix it with `git commit --amend` before pushing.
- If a commit hook fails only because it reformatted files, stage them again with `git add -u` and retry once. If the second attempt also fails, stop and report. Never stage new files automatically.

## 3. Decide the expected grade

The standard is the team rule `.claude/rules/team-grade.md` (grading questions and the list of cases). This section only sets how to write it in the PR.

- Hold the **actual change** (`git diff origin/<target branch>...HEAD`), not the plan file, against grading questions 1–3. For each question, write the answer and its evidence (the matching list line or file) on its own line under `## Expected grade` (template in §6). Do not skip a question.
  - `Persists after rollback` (question 1 → 3)
  - `Service-wide impact` (question 2 → 3)
  - `Who else must know` (question 3 → 2)
  - All no → 1. If you cannot state the evidence, use 2, not 1.
- Compare with the grade the plan check hook gave from paths, use the higher one, and record that value on the `Paths` line.
- If it differs from the expected grade in the plan file, say in the evidence what changed to make it differ.
- Exposure of personal data is a product owner check item. If there is something you do not know, write what you do not know and use 2.
- A change that waits on another repo's deploy is grade 2. Also write the deploy order under `## Open uncertainties and known limits`.
- If the scope, API shape or storage format changes after the PR is opened, decide again. If the grade changes, fix the PR body and the label.

## 4. Decide the target branch

If the user gives `--base=<branch>`, use it. Otherwise read the target branch from the repo `CLAUDE.md`: `## Merge and deploy` first, then the base branch in `## Workflow`. Decide from what is written and only report the result.

| Branch | Target |
| --- | --- |
| Name contains `hotfix` | Ask the user for the target. Merges to production are done by a person (team rules §4) |
| Anything else (feature, fix, refactor, chore, ...) | The branch the repo `CLAUDE.md` names for this kind of branch |

If the repo `CLAUDE.md` does not say which branch to target, ask the user. Do not guess from branch names on the remote.

## 5. Run the checks and push

- Run the commands in the repo `CLAUDE.md` `## Verification` table **on this commit**. If any fails, do not push. Fix the cause and run them again. Do not reuse results from an earlier commit.
- When they pass, push only the working branch. Settings deny pushing to protected branches and force pushes.

```bash
git push -u origin "$(git branch --show-current)"
```

## 6. Write and check the body

Do not delete a section that has nothing in it; write "none". A blank and "none" are different. `check_pr_body.py` fails when a section is missing or empty.

Under `## Expected grade` it also fails when the first line does not start with the grade, when a question line has no `yes` or `no` or no evidence after it, when a `<...>` from the template is left, and when the grade is lower than the answers give (a `yes` on the first two questions is 3, on the third 2) or lower than the `(plan check N)` grade on the `Paths` line. Keep the grade digit, the question labels and `yes`/`no` as written, whatever language the body is in.

```markdown
## Purpose
- Issue: PROJ-123 (what it is, one line) <issue URL>
- Customer problem: <one line from the issue's customer problem>. For a simple issue, how to reproduce and the expected behavior

## Expected grade
<1|2|3>. Reason: <the question that set the grade and why, one line>
- Persists after rollback: <yes|no> — <evidence>
- Service-wide impact: <yes|no> — <evidence>
- Who else must know: <yes (who)|no> — <evidence>
- Paths: <risk areas and contract ids touched, or "no risk area touched"> (plan check <N>)

## Key decisions
- <decision>. Alternative not chosen: <alternative>, because: <reason>

## Contracts changed and impact
- <contract name in contracts/>: <what changed and how>, affected: <consumers>
- "none" if there are none

## Verification evidence
- <command run>: <result (N passed, N failed)>
- Runtime verification: table of <item | expected | actual | result | checked by (AI or the author's name)>. If the author checked it by hand, also say where (local, dev, which real device)
- Self-review: <rounds> rounds, fixed N, false positives N, pre-existing violations N, remaining <none | what>. Only when done through `task` §7
- If tests were added after the code: the names of the tests that failed when the implementation was broken on purpose
- Not covered by automated tests: <what> → needs checking on a real device
- If a gate was skipped with `--no-verify`, say so and why

## Temporary assumptions
- <the plan file's temporary assumptions, as written>. These are for the product owner to confirm

## Open uncertainties and known limits
- <what was not measured, what is not fixed yet>
- <if `domain_docs` in `.team/config.yml` is empty or its files are missing, put this first: "⚠ No domain docs: business rules (permissions, states, terms) were checked against the code only">

## How to roll back
- <whichever applies: revert commit, turn off the feature flag, migration rollback steps>
```

Check these before creating the PR.

- If the change alters behavior and there is no runtime verification result, ask the user: "If you checked it yourself, tell me what you checked and where. Otherwise, shall I run runtime verification now?" Fill the table from the answer and create the PR. If the user says to open it without checking, write "no runtime verification" and the reason, then open it. In no case block the PR.
- Are unrelated refactors or dependency updates mixed in? If so, suggest splitting them out.
- Can it be read in 30 minutes (excluding generated files)? If not, suggest how to split it.
- Is the title in the form `<summary> (PROJ-123)`?
- If decisions were made in a chat thread (e.g. Slack), are they copied into `## Key decisions`?

Write the body to a temporary file, check it, create the PR from that same file, and delete the file afterwards.

```bash
BODY="$(mktemp -d)/pr-body.md"              # write the body here using the template above
python3 -I -B .claude/skills/write-pr/check_pr_body.py "$BODY" --title "<summary> (PROJ-123)"
```

- Exit 0: the body is ok. Go on to §7.
- Exit 1: the problems are printed. Fix the body file and run the check again until it passes.
- Exit 2: the only finding is that the title has no issue key. Ask the user whether that is intended before going on.

Run the check every time before creating a PR or editing a PR body, whatever tool does the upload.

## 7. Create the PR

Use the methods in the repo `CLAUDE.md` `## Tools` section: `Create a PR`, `Edit a PR body` and `Add a label` (e.g. `gh`, `glab`, a REST call). Always pass the body from the file checked in §6, never typed inline.

1. **Create**: run the `Create a PR` method with the target branch from §4, the current branch as head, the title `<summary> (PROJ-123)` and the body file.
2. **Label**: add the label `grade-<1|2|3>` with the `Add a label` method. Then read the PR back (`Read a PR and its diff`) and confirm the `grade-N` label is really there. If it is not, write "label not applied" in the report. Without the label, notifications and grade enforcement miss the PR. If the label does not exist in the repo, say only the label is missing and leave the PR as it is; the repo owner creates `grade-1`, `grade-2` and `grade-3` once. If `Add a label` is `none`, tell the user the label must be added by hand.
3. **Edit the body** of an existing PR: run the check in §6 on the new body file first, then use the `Edit a PR body` method with that file.

If `## Tools` has no method for the step you need, or it is still a `<...>` placeholder, do not guess a command. Ask the user how to do it, show the path of the checked body file (and the title and target branch), and suggest adding the method to `## Tools`.

Common rules:

- Never extract token values (from git credentials or a CLI's config files) and never print or store them in files, command history or output (team rules §9). If a call fails for lack of permission, ask the user to check that their token can write pull requests and labels.
- After creating the PR, give the user its URL.
- If a call fails, show the error as it is and do not repeat the same command. If no method works, give the user the title, target branch and body file path so they can create the PR in the code host's web UI. Do not point them to the link `git push` prints; it may compare against the default branch rather than the target branch.

## What this skill does not do

- Merge PRs, poll and respond to review comments (e.g. from review bots), or review code (that is the `review-pr` skill; the author may run it before asking for review)
- Push to protected branches or force-push
