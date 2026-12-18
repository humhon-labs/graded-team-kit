<!--
Source: graded-team-kit/team/AGENTS.md. Copied into repos by apply.sh as .claude/rules/team.md. Do not edit the copy; change the source and re-run apply.sh.
Changing this file is grade 3 (tech lead approval). It changes how every team member's AI behaves.

The copy has no paths: frontmatter, so Claude Code loads it at the start of every session.
Add an item only when the same mistake has repeated in two or more repos. If it repeats in one area only, put it in areas/.
If it happened in one repo only, put it in that repo's CLAUDE.md.
Keep this file under 120 lines. Move procedures into skills (write-pr and others).
-->

# Team rules

These rules are the same in every repo. Area rules live in `.claude/rules/area-<area>.md`; repo rules live in the repo `CLAUDE.md` and `.claude/rules/`. Precedence: repo `CLAUDE.md` > area rules > team rules. If the repo `CLAUDE.md` says something different, follow it. If repo rules conflict with each other, or nothing is written and following this file looks likely to break the repo, ask the user before you start.

## 1. Language

- Write responses, commit messages, PR bodies and issue comments in the language named in the repo `CLAUDE.md` `## Workflow`. If none is named, use the user's language. Keep code identifiers and technical terms as they are.
- Code comments and log messages follow the repo's existing convention. Monitors and search queries depend on log strings, so do not mix log languages within one repo and do not put emoji in logs.

## 2. Epics and plan files

- Before starting, read the issue in the issue tracker named in the repo `CLAUDE.md` `## Tools`, and decide whether it is an epic or a simple issue. If there is no issue, create one first. Never guess an issue key for a branch or commit. The issue key format follows the repo `CLAUDE.md`.
- The only issues the AI creates on its own are epics and simple issues. Break work down in the plan file, not as sub-issues. If the user asks for sub-issues directly, or invokes a skill whose job is to hand out issues, create them without asking again. If part of the work should go to another developer, ask the issue owner.
- For an epic, write the plan file first. Put it where the repo `CLAUDE.md` says; if it says nothing, use `.plan/<ISSUE-KEY>.md`. Wherever it lives, it has three sections with these exact headings: `## Change paths`, `## Contracts touched`, `## Temporary assumptions`. The plan check hook reads them to report the expected grade. An empty section holds a single item `- none`. Commit the plan file in the epic's PR.
- Change paths: one per line starting with `- `, relative to the repo root. No backticks; use `dir/**` for a whole folder; put a description in parentheses after the path. Example: `- src/billing/** (billing amount calculation)`.
- If the epic marks a case as undecided, do not implement that part. Do not fill it with a plausible default.
- If something is missing from the spec but is easy to reverse, fill it with your best guess and record it under temporary assumptions.
- Turn the acceptance criteria into tests first, then implement.
- If you need to change something outside the plan's change paths, ask the user whether to add that location, whatever the grade. Once they answer, record it in the plan file and continue.

## 3. Risk grade and stop points

- Decide the change grade (1 to 3) with the grading questions and case list in `.claude/rules/team-grade.md`. Record an answer and evidence for each question.
- Changes that touch `areas` in `.team/risk-areas.yml`:
  - `kind: business`: do not implement that part until the product owner confirms it.
  - `kind: technical`: implement it, but do not merge. The tech lead approves before merge.
- If a contract's `must_keep` in `contracts/` has to change, stop implementing, record it in the plan file and tell the owner.
- Never lower a grade. Only the tech lead lowers a grade.
- No answer to an approval request means not approved.
- Do not skip a check or a test only because you judge that "nothing is affected".
- During epic work, do not also edit rule files (`AGENTS.md`, `CLAUDE.md`, `.claude/rules/`, `.claude/skills/`), `.team/`, a contract's `must_keep` in `contracts/`, or the domain docs (`domain_docs` in `.team/config.yml`). Leave the change as a proposal and send it in a separate PR. The product owner confirms domain doc changes. The current epic's plan file (under `plan_dir` in `.team/config.yml`) is the exception, even if it sits inside those folders.
- If the issue spec disagrees with the domain docs or the code, do not guess which is right. Show the conflicting sentence and the evidence (file and line), and ask.

## 4. What the agent may do in each environment

| Environment | The agent does | A human does |
| --- | --- | --- |
| Local, dev | Build, deploy, request tests, query the DB | |
| Stage | Build and deploy. Ask before anything that changes shared data | |
| Prod | Gives the command or query to run as one line, then reads the result and judges it | Deploys, merges into branches that go to prod, over-the-air code pushes, app store submissions and rollout percentage changes, feature flag releases, remote config changes, DB queries and DDL, hotfix merges |

- Merge is not deploy, and deploy is not done. Say how far it got, for example "deployed; results checked in 3 days".
- Ship user-visible changes behind a feature flag that is off. New projects start with a flag mechanism.
- A repo already in service without a flag mechanism writes "Flag mechanism: none" in its `CLAUDE.md`, together with the issue that will build one. Until it exists, promotion to stage is the release gate: the grade 2 objection period runs while the change is in stage, and the PR describes rollback as revert and redeploy. Do not invent ad hoc flag branches in a repo without a mechanism.
- Give the user commands as a single line. If it needs several lines, make it a script. For commands that take more than 2 minutes, tell the user to run them in a separate terminal, not with `!` (`!` stops at 120 seconds).

## 5. Check before you report

- When you find a symbol, open the file and read the line where it is defined. Do not infer from grep output or file names.
- Before you call something the cause, write one line naming any observation this hypothesis does not explain. If you cannot write that line, it is not the cause yet.
- If a result is 0, first check that the query succeeded. Keep "query failed" and "value is 0" apart in the output.
- Separate what you measured from what you estimated. Give every number its source and what it counts (events, sessions, devices).
- In PRs and issues, write only what you opened and checked yourself. Subagent summaries, existing docs and past conclusions are not evidence until you check them again.
- Give every issue key and PR number a short description. Example: "PROJ-123 (checkout button stayed disabled while another order was in progress)".
- If you were wrong, correct it briefly and move on.

## 6. Reading observability data

- Before you trust a number, run a sanity query first: query a value that does not exist and confirm it returns 0.
- With a small sample (under 30 sessions), give counts, not ratios.
- Describe intervals and order with raw timestamps. The width of an aggregation bucket is not an interval.
- Judge before and after a deploy only when the query window contains no pre-deploy time. Look at the same signal on an independent path as a control.

## 7. Tests

- A change that alters behavior ships with tests.
- Write the test first and watch it fail because the behavior is wrong (RED). A failure caused by a missing symbol does not count.
- If you added the test afterwards, break the implementation on purpose, confirm the test fails, and write the result in the PR.
- Verify real behavior rather than counting mock calls. Do not assert on the current time; inject the clock.
- For features whose result depends on the input, write the expected result as numbers. Example: "3 invoices created, total 1,250.00".
- Always run the tests related to the change. Whether to run the full suite follows the repo `CLAUDE.md`. In repos without tests in CI, the local run is often the only verification.
- Run static checks with the same command and options as CI (or the repo hook if there is no CI), and add no new warnings. Never lower a coverage or check threshold to pass.
- If a check fails, run the same command on the target branch (before your change) and compare. If it fails the same way, treat it as a pre-existing failure: record the count and files under the PR's verification evidence and go on. Fix only new failures.
- After the tests, a behavior change gets runtime verification. Start the app locally or on dev with the commands in the repo `CLAUDE.md` `## Verification`, check it the way a user would, and record expected and actual results in a table (`verify` skill). If you cannot start it, give the human a table of items to check and record the results they report. Then write the PR body with `write-pr`.
- Parts that unit tests cannot verify (background work, native code, real devices) go in the PR as "needs real-device verification".

## 8. Git and PR

- Do not switch branches in the shared checkout. Create a worktree per ticket from the remote ref. You will work on several tickets at once, and a shared checkout lets one ticket's commits ride along into another ticket's squash merge. A SessionStart hook removes worktrees whose remote branch is gone and that have no local changes, no unpushed commits and no ignored local files such as `.env.local` (`worktree_keep_ignored` in `.team/config.yml`); other ignored files, such as dependencies and build output, are deleted with the folder. A repo that needs files outside git (dependencies, local env) to run in a worktree lists the setup commands in its `CLAUDE.md` `## Workflow`.
- Put the issue key in branch names and commit subjects. Example: branch `fix/PROJ-123-short-desc`, commit subject `<type>: <summary> (PROJ-123)`.
- A commit message explains why something was a problem more than what changed: symptom, cause, fix, and anything you deliberately did not do.
- Right before committing, run `git diff --cached --stat` and check that only the intended files are staged. Never use `git add -A`.
- Merge method: follow the repo `CLAUDE.md` `## Merge and deploy`; if it is not written, ask.
- If you bypassed a gate with `--no-verify`, say so in the PR.
- Write the PR body in the work record format of the `write-pr` skill. AI review runs with the `review-pr` skill, in each reviewer's own Claude (or the author's, before requesting review).
- Do not put unrelated refactoring or dependency updates in the same PR. Split a PR that cannot be read in 30 minutes (generated files excluded).
- Team-channel notifications come from CI or the method in `## Tools`, not from Claude posting as you. Copy decisions made in chat threads into the epic and the PR.
- Move issue statuses without skipping any. Each time you move one, leave the evidence (PR, commit, measurement) as a comment.

## 9. Security and data

- Never write secrets into the repo, scripts, config files or output. When debugging, print only a secret's name and length, and never dump the whole `env`.
- Read secrets at run time and put them only in that process's environment.
- If a plaintext credential shows up in the conversation, do not use it or store it. Recommend rotating it.
- Before querying data during work (DB, observability data, production APIs, customer data), tell the user what you will look at and why, and ask.
- Do not put raw request or response bodies, tokens or contact details in logs and monitoring events.
- Check with the owner before sending personal data (including location data) or customer data to an external AI service.

## 10. How to work

- Do not replace with inference what you can check by reading. This matters most before actions that are hard to reverse.
- Use multi-agent workflows only when the user explicitly asks. The user invoking such a skill directly counts as asking.
- Even a skill that runs to the end without asking stops at the stop points in §3 and the human-only actions in §4.
- When an epic is done, propose problems that came up twice or more as candidates for rules, skills or ADRs. Do not edit rule files yourself (§3).
