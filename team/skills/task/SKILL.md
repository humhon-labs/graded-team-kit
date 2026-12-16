---
name: task
description: (In development) Takes one issue key from start to PR. Reads the issue, creates a work branch (worktree) and a plan file, sets the expected grade, and proceeds once the plan check agent passes (only grade 3 waits for confirmation). Writes tests first, implements, runs repo checks and runtime verification, self-reviews and fixes, then opens the PR with write-pr. Use for requests like "/task PROJ-123", "work on PROJ-123", "start PROJ-123". Also use after the PR is open, to apply review comments or design changes ("apply the review on PROJ-123", "fix the comments on #42") (§10).
argument-hint: <issue key, e.g. PROJ-123>
---

<!--
Source: graded-team-kit/team/skills/task/SKILL.md. Copied into repos by apply.sh as .claude/skills/task/SKILL.md. Do not edit the copy; change the source and re-run apply.sh.
Status: in development. The plan check agent and self-review (§4, §7) have not yet been run on real issues. The order and the stop points may change.
What differs per repo goes in the repo CLAUDE.md.
Based on: team rules §2, §3, §4, §7, §8, §10.
-->

# Running a task from one issue key

Run the task for the issue key in `$ARGUMENTS`. The team rules (`.claude/rules/team.md`), the area rules (`.claude/rules/area-*.md`) and the repo `CLAUDE.md` are already loaded. This skill only decides **in what order** those rules are applied. If a rule and this skill conflict, follow the rule. Between rules, the order is repo `CLAUDE.md` > area rules > team rules (see the top of the team rules).

> This skill is **in development**. At the start, tell the user in one line: "The task skill is in development; tell me if the order goes wrong."

Order: 1 Read the issue → 2 Workspace → 3 Plan and grade → **4 Plan check (grade 3 is confirmed)** → 5 Tests and implementation → 6 Verification → 7 Self-review and fixes → 8 PR → 9 Wrap-up.
Do not ask "Shall I continue?" between steps. When moving to the next step, report the state in one line and go straight on. Stop and ask only at the "Stop points" below, and continue once you have the answer. Anything missing from the spec that can be undone, fill in without asking and record it under temporary assumptions (team rules §2). If the user says `stop` (or similar) or presses Esc, stop right there and report how far you got.

## Stop points

When you hit one of these, stop on the spot, record it in the plan file, and ask the user in one line what needs to be decided. No answer means not approved.

**Scope and spec**

| What you hit | What you ask |
| --- | --- |
| You need to change a location that is not in the plan's change paths (whatever the grade) | "Shall I add this location too? <path> (reason)". Once answered, add it to the change paths in the plan file and continue |
| You are not sure of a spec value such as UI text, an API field name, a prop name, a style token, or a stored data format | "Is <value> right?" For things hard to undo (stored formats, APIs other repos use, policies users see), give the options and a recommendation, one line each. For UI text or style tokens, append the "UI value reminder" below |
| The issue or a linked spec doc links a design file, but no design tool MCP is connected or authenticated (§1) | "Please connect the design tool in `/mcp`, or give me the values (this issue needs values from the design)". Do not proceed from screenshots alone |
| A business rule in the issue spec (permission scope, state flow, who does what) disagrees with the domain docs or the code (§3, §4) | Show the spec sentence and the evidence (domain doc, or code file:line) and ask "Which one is right?" Record the answer under temporary assumptions in the plan file. If the domain docs need fixing, suggest it at wrap-up (team rules §3) |
| Every cause hypothesis for a bug turned out wrong (§5) | Show the hypotheses you checked and the evidence against each, and ask for new clues or a better plan |
| The target branch cannot be decided (branch name does not match the rules, hotfix) | "Please tell me the target branch" (write-pr §4) |
| The plan check agent reports problems with the plan (§4, still after one revision) | Show the problem list and the direction for fixing it |

**Risk** (team rules §3, §4, §10)

| What you hit | What you do |
| --- | --- |
| You touch a `kind: business` area in `.team/risk-areas.yml` | Do not implement that part until the product owner decides |
| A `must_keep` in `contracts/` has to change | Stop implementing |
| Expected grade 3 (from the start, or raised during work) | Show the plan and get confirmation |
| Something from "what humans do" in team rules §4 is needed (prod deploy or merge, releasing a feature flag, DB DDL, etc.) | Give it as a one-line command and stop |

**UI value reminder**: when asking about UI text or style tokens, append this to the end of the question.

```
Note: UI text and styles are for product and design to decide. Treat this answer as a temporary
decision, and confirm it with a comment on the issue or by asking the owner. Shall I draft an issue comment?
```

- If the user wants a comment, show the draft, get confirmation, then post it with "Comment on an issue" from `## Tools`. Either way, record it in the plan file as "awaiting product owner" in the "Who confirms" column of `## UI elements` and in `## Temporary assumptions` (it carries over into the PR body).
- If you attach a preview to an option, put in only values from the source that option points to. Do not put issue text into an option that picks the design. Once answered, set the "Source" column of the UI elements table to match the choice.

- If an exception or behavior in the issue is "undecided", do not ask. Skip implementing just that part, record it under temporary assumptions as "undecided, not implemented", and continue with the rest.
- A `kind: technical` area does not stop you; implement it. Just note in the PR that tech lead approval is needed before merge.
- If a check fails three times for the same reason, stop and report what you tried (§6, §7).

## 1. Read the issue

- First check the required setup: `python3 -I -B .claude/skills/check-setup/check.py --required`. If it exits 1 (a required item failed), stop, show those lines, and say "Please complete the setup with `/check-setup` first." Do not stop on warnings or `?`. If the script does not exist (an old apply), skip this and say in one line "check-setup missing; please re-run apply.sh."
- If there is no argument, find the key in the current branch name with `task_id_pattern` from `.team/config.yml`. If there is still none, ask. Do not guess the number.
- Open the issue with "Read an issue" from the repo `CLAUDE.md` `## Tools`. Read the description, acceptance criteria, comments, issue type, status, parent epic and linked issues. If spec docs are linked, read them too.
- If the issue tracker tool is missing or not authenticated, stop and tell the user what to connect (e.g. `/mcp` login). Do not fill in the issue content by guessing.
- If `## Tools` lacks a key you need (or it is still `<...>`), ask the user once and suggest adding it to `## Tools`.
- If the issue description, comments or spec docs link a design file, check once that a design tool MCP is connected. If it is, read values from it (§3). If not, stop and ask (see "Stop points"). Do not proceed from screenshots alone.
- Decide whether this is part of an epic (an epic or a feature under one) or a simple issue (a bug or small fix) (team rules §2).
- Show the user one line: `PROJ-123 (what it is, in one line) · type · status`.
- Move the issue to "Status when planning starts" from `## Tools`. If that value is `none`, skip this. Right before moving it, fetch the issue's available transitions fresh and pick the one whose name matches (ignoring spaces and case). If the issue is already in that status or a later one, do not move it backwards. If no such transition exists, do not move it and say so. As the record, leave the comment "/task started planning" with "Comment on an issue" (team rules §8).

## 2. Workspace

- If you are already on a branch or in a worktree that has this issue key, use it. If a plan file exists, read it and continue from there. If a PR for this issue already exists, go to §10.
- Otherwise, do not switch the branch of the shared checkout. Create a worktree from the remote (team rules §8). The base branch and the setup commands (dependency install, local env copy) come from the repo `CLAUDE.md` `## Workflow`.

```bash
git fetch origin
git worktree add <folder> -b <type>/<ISSUE-KEY>-<short-description> origin/<base branch>
```

- If the repo `CLAUDE.md` `## Workflow` or a repo rule gives a branch name format (e.g. `feat/`), follow it. Only when none is given, pick `type` from the issue type: bug → `fix`, feature or improvement → `feature`, refactoring → `refactor`, urgent production fix → `hotfix` (ask for the target as in write-pr §4).
- After creating the worktree, tell the user that work happens in that folder.
- You do not need to remove finished worktrees. At the start of a later session, the SessionStart hook `team_worktree_clean.py` removes worktrees whose remote branch is gone and that have no local changes or unpushed commits. Worktrees with modified or new files, or with unpushed commits, are kept and reported.

## 3. Plan and expected grade

Before writing the plan, read the domain docs listed in `domain_docs` in `.team/config.yml` and find the parts covering the business terms, states and permissions the issue deals with. If the value is empty or the files are missing, do not stop, but do not hide it either. Write "⚠ No domain docs: business rules (permissions, states, terms) checked against code only" under `## Temporary assumptions` in the plan file, and put the same warning at the top of the §4 summary and in the PR's `## Open uncertainties and known limits` (the plan check hook also reports it). This alone does not raise the grade. If a business rule in the issue spec differs from the domain docs, do not decide yourself whether the issue means to change the behavior or the spec is wrong; ask, as in "Stop points".

**Reading the design** (when a design file is linked and a design tool MCP is connected): before writing the plan, read each screen the issue covers.

1. Read the structure, text and styles, and the variables (colors, fonts, spacing), with the design tool. If the design tool's server points to a skill to read first, follow it.
2. Map variable names to the repo's design tokens (e.g. `Gray300` → `colors.gray300`, `BodyM14` → `fonts.bodyM14`). Use values with no matching token as they are, and record under temporary assumptions "no token: <value> (check with the design system)".
3. **Use screenshots only to see the layout (what is where). Do not decide colors, fonts, weights, spacing or text from a screenshot.** If you cannot read a value from the variables or the design context, do not guess; write "could not read" in the UI elements table.
4. Copy the values you read into the `## UI elements` table in the plan file. Add rows for states the design does not show (empty list, error, loading, long values) and for elements where the issue and the design differ. Rows whose source is `mixed` or `none` are asked all at once in the §4 summary.
5. If you are asked during work "did I match the design?", do not answer from memory. Compare the design variables with the changed style files right then and answer from that (team rules §10).

When looking for what to change, first check the index (e.g. `FEATURE_INDEX.md`) and the source-of-truth docs the repo `CLAUDE.md` points to, and open the defining line of each symbol you find (team rules §5). If the spec relies on existing behavior ("same as the existing X"), open that existing code and check that it really is the same.

**Plan file**: `<plan_dir>/<ISSUE-KEY>.md`, where `plan_dir` comes from `.team/config.yml` (default `.plan`); the repo `CLAUDE.md` `## Workflow` may state it. **Always** create one, for epics and simple issues alike. A simple issue may be short, but never drop the three required sections (write `- none` if empty). Keep the headings of the three required sections exactly as written (the plan check hook reads them; see `team/INTERFACE.md`). The plan file goes into the task commit in §8.

```markdown
# PROJ-123 <issue title>

## Goal
- Customer problem: <the customer problem from the issue, one line>
- Acceptance criteria: <copied from the issue, made checkable with numbers>

## Change paths
- src/billing/** (what changes)

## Contracts touched
- none

## Temporary assumptions
- <what you filled in by assumption because the spec did not say; only things that can be undone>. For the product owner to confirm

## Expected grade
2. Reason: <which question set the grade, and why>
- Persists after rollback: no — <evidence>
- Service-wide impact: no — <evidence>
- Who else must know: yes, product owner — <evidence>
- Paths: no risk area touched (plan check 1)

## UI elements   ← only when the UI changes
| Element | Issue | Design (variable, text) | Chosen value | Source | Who confirms |
| --- | --- | --- | --- | --- | --- |
| Table header background | - | Gray300 | colors.gray300 | design | - |
| Status change sentence | submitted → processed | only 2 examples | (ask) | mixed | product owner |
| Error message | none | none | (ask) | none | product owner |

## Test plan
- <acceptance criterion → test name. Why it should fail first>

## Steps
1. ...
```

**For a bug, form cause hypotheses first.** Compare with code in the same domain that works correctly, write 3 to 5 distinct cause hypotheses ordered by likelihood, and attach the evidence you found in the code for each (team rules §5). Put them under `## Cause hypotheses` in the plan file.

**Expected grade**: hold the plan's content (what is stored, what goes out, calculation logic, permissions, global settings, API shape, personal data, who must know) against grading questions 1 to 3 in the team rules `.claude/rules/team-grade.md`, and write the answer and evidence for each question, one line each, under `## Expected grade` in the plan file. When you save the plan file, the plan check hook compares the change paths with `.team/risk-areas.yml` and `contracts/` and returns `[plan check] … expected grade N`. The hook looks only at paths. Use the higher of the two and never lower it. If there is no hook result, decide by the questions alone. If the hook reports "required section missing" or a stop point, do as it says.

## 4. Plan check (grade 3 is confirmed)

Call the **plan check agent** once (Agent tool, general purpose). The user calling `/task` is the request for it (team rules §10). In the prompt, include the plan file path and content, the issue description, the domain doc paths (`domain_docs`, or "none"), and the path and content of the grading criteria `.claude/rules/team-grade.md`, and have it check the items below. A subagent is not guaranteed to read `.claude/rules/`, so pass the criteria in the prompt. If there are no domain docs, have it check item 7 against the code only and prefix its result with "No domain docs".

```
Verify that this plan file can be implemented to the end without asking for confirmation.
1. Does every acceptance criterion have a checkable expected behavior or number?
2. Are the change paths in the required format (- path (description)), and does every step
   change something inside them?
3. Is every step small enough to finish with one test and one implementation pass?
4. Are there 15 steps or fewer?
5. Does the test plan cover every acceptance criterion?
6. For a bug, are cause hypotheses present, each with evidence?
7. Is the spec itself right? Check the business rules in the issue and the plan (permission scope,
   state flow, operator vs. user) and any "same as the existing X" sentence against the domain
   docs and the actual code. If they disagree, give the evidence (file:line).
8. Does the expected grade section answer grading questions 1-3, each with evidence, and does it
   match the plan's content under the team-grade.md criteria given (no missing DB or storage
   format, outbound sends, calculation logic, permissions, global settings, API shape, personal data)?
9. If the UI changes, is there a UI elements table? Do style values come from design variables or
   design context (screenshot-based values are a problem)? Does any single element mix issue and
   design sources? Are states the design does not show (empty list, error, loading) present as rows?
If everything passes, output exactly one line: PLAN_OK
Otherwise, one JSON object per line: {"check":"1-9","part":"which part","issue":"one line","fix":"how to fix"}
```

Then show one summary screen.

```
PROJ-123 (…) · simple issue · expected grade 1 (no risk area touched) · plan check passed
Branch: fix/PROJ-123-… (worktree ../<repo>-PROJ-123)
Change paths: … / Test plan: …
Temporary assumptions: … / Undecided, not implemented: …
UI elements to confirm: <rows whose source is mixed or none, all at once; drop this line if none>
⚠ No domain docs: business rules checked against code only (please fill domain_docs)   ← only when domain_docs is empty or its files are missing
Proceeding. To stop, press Esc or type stop          ← grade 1 or 2, PLAN_OK
Shall I proceed? (tell me anything to change)        ← grade 3
```

| Result | What you do |
| --- | --- |
| `PLAN_OK`, expected grade 1 or 2 | Show it and go to §5 **without waiting** |
| `PLAN_OK`, expected grade 3, or the grade was set by you because there was no hook result | Show it and **wait for approval** |
| Problem lines | Revise the plan file and call the agent once more. If problems remain the second time, show the list and the fix directions, and stop |

- If the user steps in and asks for changes, edit the plan file and show it again.

## 5. Tests first, then implementation (team rules §7)

- For a bug, before fixing, test the cause hypotheses in order of likelihood with experiments that could disprove them (logs, runtime checks, a reproducing test). **Do not change code until the evidence confirms a cause.** If every hypothesis is wrong, stop.
- Write the acceptance criteria as tests first, run them, and confirm they fail **because the behavior is wrong** (RED). A failure because a symbol does not exist is not RED.
- Implement until they pass. If you need to change something outside the plan's change paths, **stop whatever the grade** and ask "Shall I add this location too?" Finding where the changed code is used (callers, variants of the same component) up front means fewer of these questions.
- If you added a test after the implementation, break the implementation on purpose, confirm the test fails, and record that (it goes into the PR).
- Do not do refactoring unrelated to the task, dependency updates, or edits to rule files (`CLAUDE.md`, `.claude/`, `.team/`). If they are needed, suggest them at wrap-up (team rules §3).

## 6. Verification

- Run every command in the repo checks table of the repo `CLAUDE.md` `## Verification`. If one fails, fix it and run again. If the same failure repeats three times, stop and report what you tried.
- If behavior changed, do runtime verification with the `verify` skill. The results table goes into the `## Runtime verification` section of the plan file. Write what you saw, not "works as expected".
- If the repo `CLAUDE.md` has no runtime verification row, find out and ask as in `verify` §2. Only when the app still cannot be started, or a real device is needed, give the user a table of items for a human to check and move on to §7. write-pr will ask for the results.

## 7. Self-review and fixes (before the PR)

Before opening the PR, review your own change the "self-review" way of the `review-pr` skill, and fix only real violations. The goal is that the PR a human reviewer gets has already been filtered once. Self-review does not replace human review.

1. **Review**: look at `origin/<target branch>...HEAD` from the viewpoints in `review-pr` §3. If the repo `CLAUDE.md` points to a repo review skill (conventions, architecture, other repo-specific viewpoints), run it too. Skip the step where the repo review skill writes PR comments. Even if the repo review skill excludes some files, look at every changed file (`review-pr` §3, "repo viewpoint").
2. **Classify**: for each "Must fix before merge" item, use one agent call to put it in one of three groups. **VALID** if a line added in this change really violates a rule; **false positive** if it was misread or a rule was misapplied; **pre-existing** if the violation is on a line that was already there. Decide each by opening and reading the current line and using `git diff` to check whether the line was added. In the agent prompt, include the finding plus the path and relevant part of the rule file it relies on (e.g. `.claude/rules/team-grade.md` for grading, the matching file in the repo `.claude/rules/` for conventions).
3. **Convergence check**: if the same file, line and rule you fixed in the previous round comes up again, do not chase it further; record it as "did not converge".
4. **Fix**: fix only VALID items, as in §5 (test first if a test can expose it). If the fix is outside the plan's change paths, stop and ask. If the grade becomes 3, stop.
5. **Verify again**: re-run the repo checks from §6. If the fix changes behavior, run `verify` again too.
6. **Repeat**: repeat 1 to 5 until there are no VALID items, **at most 2 rounds**. Anything left after that is not fixed; record it in the PR body and in your report.

- Do not fix or guess at "Product owner check" items (personal data, permissions). Show them separately in your report, write "personal data/permissions (grade 2, product owner check)" in the PR's expected grade reason, and leave a comment on the issue asking the product owner. Do not lower the grade below 2 until the product owner answers.
- Do not fix "Needs confirmation" and "Notes" items. Move them to the PR body's open uncertainties.
- Do not pull pre-existing violations into this PR. If there are many, suggest a separate refactoring issue (team rules §8).
- Do not post the results as a PR comment. In §8, add one line to the PR body's verification evidence: `Self-review: 2 rounds, 3 fixed, 1 false positive, 2 pre-existing, none left`.

## 8. PR (write-pr)

Follow the `write-pr` skill as it is (commit → grade → target branch → verify and push → body → create). Hand it the plan file, the RED and break-on-purpose records from §5, the verification table from §6 and the self-review result from §7 as material. The PR is created with "Create a PR" from the repo `CLAUDE.md` `## Tools`, as write-pr describes.

## 9. Wrap-up

- Comment the PR link and a one-line summary on the issue, and move the issue to "Status when the PR opens" from `## Tools` (skip if `none`). Right before moving it, fetch the available transitions fresh and pick the one whose name matches (ignoring spaces and case). If there is none, do not move it and say so (team rules §8). Transition IDs can differ by current status, so do not reuse anything fetched in §1.
- Report to the user: PR URL, expected grade, verification results (passed and failed counts, whether runtime verification was done), self-review (rounds, fixed, false positives, pre-existing, left over), remaining temporary assumptions and "undecided" items, and what humans must do (review, grade 3 approval, merge).
- "Merge is not deploy, and deploy is not done" (team rules §4). If something needs checking after merge, write in one line what to look at and when.
- If a problem came up two or more times in this task, suggest it as a candidate for a rule, a skill, or an ADR. Do not edit rule files yourself (team rules §10).

## 10. Changes after the PR

After the PR is open, apply review comments, design changes (from seeing real responses or screens), and product owner answers in this order. Repeat as many times as needed until merge.

1. **Where to work**: in the worktree of that PR's branch. If there is none, create it with `git fetch origin && git worktree add <folder> <PR branch>`. Do not switch the branch of the shared checkout or commit there (team rules §8). If the current folder is the shared checkout, stop and say so.
2. **Scope**: check whether what you change is inside the plan's change paths. If not, first update the change paths in the plan file and ask the user (team rules §2). The plan check hook runs again and reports the wider scope and grade.
3. **Record design changes**: if behavior or API shape changes, add a `## Changes after PR` section to the plan file, one line each for what changed, why, and who raised it. Update the steps and the test plan to match.
4. **Implement**: tests first, as in §5. Keep behavior commits and structure commits separate. Do not force-push; add commits.
5. **Verify**: re-run the repo checks from §6. If behavior or API responses changed, run `verify` again too.
6. **Self-review**: if behavior or API shape changed, review only the commits added this time, once, as in §7.
7. **Re-grade**: hold the changes against the grading questions in the team rules `team-grade.md` again and update `## Expected grade` in the plan file and the PR body. If the grade goes up, update the expected grade and label on the PR and tell the user. If it becomes 3, stop and get confirmation. Never lower it.
8. **Sync**: after pushing, update the PR body (key decisions, contracts changed and impact, verification evidence, open uncertainties) the way write-pr §7 edits a body. If the change came from a review comment, reply to that comment with the commit that addresses it. Leave a one-line comment on the issue saying what changed. Post comments only after the user confirms.

- For comments that do not change behavior (renames, typos, code comments), do only 1, 4, 5 and 8 (5 is repo checks only).
- If you disagree with a review comment, do not change the code; show the user your reasons first. Reply only after the user confirms.
- When done, report as in §9, but only what changed this time (commits, grade changes, checks re-run).

## What this skill does not do

- Merge PRs, push to protected branches, force-push, or run anything in prod
- Send direct chat messages to people (team notifications are automated; see "Team notification" in `## Tools`)
- Create sub-issues in the issue tracker (break the work down in the plan file, team rules §2)
