---
paths:
  - "internal/billing/rounding/**"
  - "internal/billing/invoice/**"
---

<!--
Source: graded-team-kit/project-template/.claude/rules/_example.md. An example of a path-scoped rule; copy it, then rename it and change paths.

- This file enters the AI's context only when it reads or edits a file that matches paths:.
  So knowledge that is not needed in every session goes here, not in CLAUDE.md.
- Without paths: the file is loaded at the start of every session. The team rules (team.md) work that way.
- Write each section in this order: the heading is the conclusion → why → what actually happened (date, commit, issue) → how to check (test name).
- Name the file after its topic. After copying, change the file name (_example.md) and paths.
-->

# Invoice rounding

## Round once, at the invoice total

Do not round each line item. Rounding per line makes the total differ from the sum the customer computes
by up to one cent per line. Rounding per line was tried once and reverted (commit abc1234, PROJ-123).
Line items keep full precision; only `Invoice.Total()` rounds.

## The rounding mode comes from the currency, not from config

`RoundingMode` is read from the currency table. The `rounding_mode` config key is a leftover and is ignored.
Setting it looks like it works in local tests because the default currency happens to use the same mode.

## How to check

- `rounding_test.go` checks totals against a fixed set of invoices. If you change the rounding, `TestTotalIsPinned` names the other places to update.
- The known edge cases are pinned in `rounding_edge_test.go` at their current behavior. Fixing one breaks that test, and its message says what to review.
