# Formats the shared checks read

The team rules (the side the AI writes) and the team hooks and scripts (the side that reads) both follow these
formats. If only one side changes, checks quietly miss things, so formats are defined here and nowhere else.

Source: graded-team-kit/team/INTERFACE.md. Not copied into repos. Changing this file is grade 3 (tech lead approval).

The team hooks (`team/hooks/`) and `team/skills/write-pr/check_pr_body.py` read §1–§5 exactly as written here.
They use only the Python standard library. YAML is read by one small reader, the same on every machine (pyyaml is not
used even when installed), so the grade never depends on what a machine has.

**What the reader takes in §3 and §4.** `key: value` lines, `- ` lists, and `[a, b]` lists (which may run over several
lines). `paths` may be written either way: `paths: ["a/**", "b/**"]` or one `- a/**` per line. Comments (`#`) and quotes
are fine; long text may continue on deeper-indented lines. Every value is read as text. Not read: `{...}` mappings,
`|` and `>` blocks, anchors, tags, tabs for indentation.

**A file that is there but outside these formats is an error, never "nothing configured".** A line the reader cannot
place, a misspelled key or a missing `paths` is reported with the reason (plan check hook, check-setup), and the
path-based grade goes up until the file is fixed: 3 for `.team/risk-areas.yml`, at least 2 for a file in `contracts/`.

## 1. Plan file

| Item | Format |
| --- | --- |
| Location | Under `plan_dir` in `.team/config.yml`. Default `.plan` |
| File name | A `.md` whose name contains the issue key. `<ISSUE-KEY>.md` is recommended; `<ISSUE-KEY>-plan.md` also works. The key is found with `task_id_pattern` |
| Required sections | `## Change paths`, `## Contracts touched`, `## Temporary assumptions`. Use these headings as written (the reader ignores case). Other sections are free; the checks do not read them |
| Items | One per line, under the section, starting with `- ` |

**Writing change paths (writer side)**

- Repo-relative paths. Example: `src/billing/**`, `api/external/orders/OrderController.kt`
- No backticks; put a description in parentheses after the path. Example: `- src/billing/** (billing amount calculation)`
- A whole folder is `folder/**`.

**Reading change paths (reader side)**

The checks read leniently, so an AI that breaks the rules above is still caught.

- Backticks and a trailing parenthesized description are dropped.
- A name without a trailing `/` or a glob stands for both the file `name` and everything under the folder `name/`. A folder that does not exist yet cannot be told apart from a file, so both are matched. The same holds for `paths` in §3 and §4.
- A plan pattern and an area pattern that **overlap** count as touched. `api/**` contains `api/external/**`, so it touches it.
- Paths inside the plan folder (`plan_dir`) are left out of area matching. Plan files ride along in every task PR, so they tell nothing about risk.
- A section whose only item is `none`, or `none` followed by a reason (`none (no contracts/)`, `None. reason`), has no items. `n/a` and `-` mean the same.
- The grade from these checks is path-based. The grade from what changes is decided by the AI with the grading questions in `team-grade.md`; the higher of the two wins.

## 2. `.team/config.yml`

One `key: value` per line at the top level. Lists are written on one line as `[a, b]`.

| Key | Meaning | Default |
| --- | --- | --- |
| `tech_lead` | Account that approves grade 3 (technical) changes | none (required) |
| `tech_lead_backup` | Who approves when the tech lead is away | none |
| `objection_hours` | Objection window for grade 2, in hours | `24` |
| `task_id_pattern` | Issue key regex. For several projects use something like `(PROJ\|OPS)-\d+`; for GitHub-style numbers `#\d+` | `[A-Z][A-Z0-9]+-\d+` |
| `domain_docs` | Paths of domain docs (confirmed business rules: terms, states, permissions). The repo owner fills it after apply.sh. The task skill reads them before planning and the plan check compares the spec against them. When empty or a file is missing, work continues, but the plan check hook, the task confirmation screen, the PR body and check-setup show a "⚠ No domain docs" warning. The grade is not raised | `[]` |
| `plan_dir` | Plan file folder | `.plan` |
| `plan_glob` | Plan file name pattern | `*.md` |
| `worktree_keep_ignored` | File name patterns (a pattern with a `/` is matched against the path). The worktree cleanup hook keeps a finished worktree that holds an ignored file matching one, because removing the worktree would delete the file. A list here replaces the default; `[]` turns the protection off. Quote patterns that start with `*` | `[.env, .env.*, "*.local"]` |
| `grade_override_label` | Label prefix the tech lead uses to lower a grade, as in `grade-override-1` | `grade-override-` |

## 3. `.team/risk-areas.yml`

```yaml
areas:                      # irreversible areas -> touching one is grade 3
  - id: billing             # unique short name. Renaming breaks history comparison
    name: Billing rules     # name shown in messages
    kind: business          # business (product owner confirms before implementation) | technical (tech lead approves before merge)
    paths: ["src/billing/**"]
    why: amounts already charged would need re-settlement with customers
shared:                     # areas other features also use (reversible) -> touching one is grade 2
  - id: ui-kit
    name: Shared UI kit
    paths: ["web/shared/**"]
```

Only `areas` and `shared` are read at the top level; any other key there is an error. Every item needs an `id`
(unique within its group) and a `paths` list with at least one path. `kind` is `business` or `technical`; an item
under `areas` without `kind` is taken as `technical`. Write `shared: []` (or leave the key out) when there are none.

**Standard item for every repo.** It turns team rules §3 (do not mix rule files into a task PR) into a check.

```yaml
  - id: ai-rules
    name: AI rules and check criteria
    kind: technical
    paths: ["CLAUDE.md", "AGENTS.md", "GEMINI.md", ".claude/rules/**", ".claude/skills/**",
            ".claude/settings.json", ".claude/hooks/**", ".cursor/rules/**", ".team/**", "contracts/**",
            ".mcp.json"]
    why: changing them changes every teammate's AI behavior and the check criteria
```

`.mcp.json` is in the list because an MCP server approved in the shared `.claude/settings.json` is approved by name:
a change to its command in `.mcp.json` runs on every teammate's machine without a prompt.

## 4. `contracts/<contract name>.yml`

```yaml
name: user.signup_completed      # contract name, shown as is in messages
kind: event                      # event | api | schema | config
paths: ["auth/signup/**"]        # a change here touches the contract (grade 2 or higher)
consumers: [marketing-automation, signup-stats]
must_keep:                       # changing these changes the meaning (grade 3). Paths cannot catch it; the test does
  - fires after email verification completes
  - fires exactly once
test: tests/contracts/test_signup_completed.py
grade_on_semantic_change: 3
```

`paths` is required, with at least one path. Without `name`, the file name is used. The checks read only `name` and
`paths`; the other keys are for people and for the contract test, but the whole file must still be in the format above.

## 5. Marks left on a PR

| Mark | Format |
| --- | --- |
| Grade label | Exactly one of `grade-1`, `grade-2`, `grade-3` |
| Work record | The PR body has the sections `## Purpose`, `## Expected grade`, `## Key decisions`, `## Contracts changed and impact`, `## Verification evidence`, `## Temporary assumptions`, `## Open uncertainties and known limits`, `## How to roll back`, none empty (`none` when not applicable). `## Expected grade` starts with the grade (`1`, `2` or `3`) and has one line for each grading question, `<question>: yes\|no — evidence`, with the questions `Persists after rollback`, `Service-wide impact`, `Who else must know`. The grade digit, the question labels and `yes`/`no` are written as shown, whatever language the rest of the body is in. The grade is never lower than the answers give (a `yes` on the first two is 3, on the third 2) or than the `(plan check N)` grade on the `Paths` line; higher is fine |
| Grade 3 enforcement | Labels alone do not block a merge. Make the tech lead's approval a required review in your code host (branch protection, CODEOWNERS or a required status check) |
| Temporary assumptions | The plan file's `## Temporary assumptions` is copied into the PR body's section of the same name |
