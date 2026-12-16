<!--
Source: graded-team-kit/team/GRADE.md. Copied into repos by apply.sh as .claude/rules/team-grade.md. Do not edit the copy; change the source and re-run apply.sh.
Changing this file is grade 3 (tech lead approval). It changes every team member's grades.

The copy has no paths: frontmatter, so Claude Code loads it at the start of every session.
These are the grading criteria for team rules §3, kept in their own file because they are long.
The task, write-pr and review-pr skills and the plan check hook all use this file.
-->

# Change grade

The grade says how much people must look at a change before it merges.

| Grade | Before merge |
| --- | --- |
| 3 | Merge only after the tech lead approves (the product owner also approves if business policy changes) |
| 2 | People connected to the work get to look at it (objection period: `objection_hours` in `.team/config.yml`) |
| 1 | Normal review |

## Grading questions

Ask them in order. The questions are the standard; the case list below only illustrates them.

1. Does anything persist after the change is rolled back? → 3 (label: `Persists after rollback`)
2. Can a mistake stop or skew the whole service? → 3 (label: `Service-wide impact`)
3. Does anyone besides the author and the reviewer need to know? → 2 (label: `Who else must know`)
4. All no → 1

If you cannot state the evidence, use 2, not 1. Do not guess your way to 1.

## Cases

Concrete cases for the questions. If the list and the questions give different answers, use the higher grade.

**3**: something persists after rollback, or a mistake affects the whole service.
- Stored data: any change that writes DB schema or data (additions included; DML, batch jobs and scripts included; read-only queries excluded). Format changes to caches, queue messages, files or browser storage (localStorage, cookies).
- Outbound: a change to the content, conditions, recipients, timing or frequency of anything sent to customers, partners or external systems, or a change that starts sending something new as soon as it deploys (external lookups and internal notifications excluded).
- Stored computed results: changes to existing calculation or decision logic for billing, settlement, order state and other stored computed results.
- Permissions: changes to the logic that decides permissions or organization boundaries.
- Contracts: changes to `must_keep` of a contract in `contracts/`.
- Global: production config, shared processing that every request passes through (authentication, session, interceptors, middleware), build and deploy config, major-version dependency upgrades.
- Risk areas: paths under `areas` in `.team/risk-areas.yml`.
- AI rules: rule and check-criteria files (`CLAUDE.md`, `AGENTS.md`, `.claude/`, `.team/`). Do not mix them into an epic PR (team rules §3).

**2**: rolling back restores everything, but someone else needs to know.
- A change to the shape of an existing API (URL, request or response fields, error codes, the meaning of status codes).
- Personal data or another organization's data newly appears on screen or in a response (even if the permission logic is unchanged). The product owner checks this.
- A change that has to wait for another repo's deploy. Write down the deploy order.
- Changes to shared code used by several features (`shared` paths in `risk-areas.yml`, paths in `contracts/`).
- A new write path into a risk area.
- A new outbound send added switched off (a human switches it on, team rules §4).
- Changes to log wording or format (monitors and search queries depend on them).
- Screen text or behavior that product or design must confirm (you chose a value the design does not give).

**1**: rolling back restores everything, and only the author and the reviewer need to know.
- A new read API (same permission scope, no newly visible personal data).
- A new feature that does not change existing results.
- Edits and refactoring outside risk, global and shared paths.

## How to decide

- Write one line per question 1 to 3 with the answer and the evidence, under `## Expected grade` in the plan file and in the PR body. Use the matching case line or file as evidence.
  ```
  2. Reason: who else must know (product owner) — response newly shows another org's user names
  - Persists after rollback: no — no DB/storage format change, only a new read API
  - Service-wide impact: no — no shared middleware/config touched
  - Who else must know: yes, product owner — another org's user names (personal data)
  - Paths: no risk area touched (plan check 1)
  ```
- Compare with the grade the plan check hook reports from the change paths, and use the higher one. The plan file itself is left out of the path check.
- Never lower a grade. Only the tech lead lowers a grade. Exposure of personal data stays at 2 or above until the product owner answers.
- Decide the grade when planning (`task` §3), again from the actual change when opening the PR (`write-pr` §3), and again if the scope, API shape or storage format changes after the PR is open. If the grade changes, update the PR body and the `grade-1` / `grade-2` / `grade-3` label.
