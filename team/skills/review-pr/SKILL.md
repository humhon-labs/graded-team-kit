---
name: review-pr
description: Reviews one PR with your own Claude. The default is a reviewer running it on someone else's PR; an author may also run it on their own PR before asking for review. Looks for rule violations, changes outside the issue's scope, the work record (PR body) and the expected grade, and posts a PR comment only after the user confirms. Use for "review this PR", "review #1888", "take a look at this PR", "self-review my PR".
---

<!--
Source: graded-team-kit/team/skills/review-pr/SKILL.md. Copied into repos by apply.sh as .claude/skills/review-pr/SKILL.md. Do not edit the copy; change the source and re-run apply.sh.
Review lenses specific to one repo belong in that repo's CLAUDE.md or its own review skill.
-->

# PR review (your own Claude)

The aim is for the AI to go over a PR before a person does, so that people spend their time where judgment is needed. The review never blocks a merge. People approve and merge.

- **Reviewer**: run it on a PR you were asked to review. For a grade 3 PR, the tech lead is the reviewer.
- **Author**: run it on your own PR before asking for review, and fix things first. Put "self-review" in the comment title.
- **`task` §7 (self-review)**: `task` calls this before the PR is opened. Skip §1 (find the PR) and §5 (post the comment), and read the change as `origin/<target branch>...HEAD`. Return the result to `task` §7 without asking the user. `task` does the fixing.

## 1. Find the PR

- Use the PR number if one is given. Otherwise find the open PR for the current branch. If you cannot find it, ask for the number.
- Read the PR with the `Read a PR and its diff` method in the repo `CLAUDE.md` `## Tools` section (e.g. `gh pr view`, `glab mr view`, a REST call). If it is missing or still a `<...>` placeholder, ask the user how to read the PR instead of guessing, and suggest adding it to `## Tools`. Never extract, print or store token values (team rules §9).
- Read the title, body, label (`grade-N`), target and head branches, and author.

## 2. Get the changes

Do not switch branches in the shared checkout (team rules §8). Read the diff from remote refs.

```bash
git fetch origin <target branch> "<PR head ref>:refs/remotes/origin/pr-<number>"
git diff --stat origin/<target branch>...origin/pr-<number>
git diff origin/<target branch>...origin/pr-<number>
```

- The PR head ref depends on the code host (e.g. `pull/<number>/head` on GitHub and Gitea, `merge-requests/<number>/head` on GitLab). You can also fetch the PR's head branch by name.
- If you need to run the code to judge it, open it separately with `git worktree add ../<repo>-pr-<number> origin/pr-<number>`. Remove it when done.
- Read the plan file (`<plan_dir>/<ISSUE-KEY>.md`) and the issue (with the `Read an issue` method in `## Tools`) to pin down the task's scope.

## 3. What to look at

| Lens | What to look for | Basis |
| --- | --- | --- |
| Rule violations | Changes that break team, area or repo rules (`.claude/rules/`, `CLAUDE.md`). Where the repo `CLAUDE.md` differs from the team rules, follow the repo | Top of the team rules |
| Out of scope | Changes outside the plan file's change paths and the issue's scope; refactors or dependency updates mixed in | Team rules §2, §8 |
| Expected grade | Hold the change itself against grading questions 1–3 in the team rule `team-grade.md`. Point out where the answers under `## Expected grade` in the PR body differ, where a question is missing, or where the label is too low. Never suggest lowering it | Team rules §3, `team-grade.md` |
| Personal data and permissions | Whether another user's or organization's data, names or contact details newly appear on screen or in a response, and whether a permission check is missing or widened. Whether that is right is for the product owner to decide, so file it under "Product owner check" | `team-grade.md` grade 2 |
| Design match | When the UI changes, compare tokens and copy in the style files (e.g. `*.css.ts` on the web) with the plan file's `## UI elements` table or the design tool's variables. For values set differently from the design, check that "who confirms" is filled in | Frontend area rules (reading designs) |
| Work record | Missing sections in the PR body, "checked" with no verification evidence, how to roll back | `write-pr` §6 |
| Repo lens | If the repo `CLAUDE.md` points to a repo review skill or checklist, apply it too. **Do not drop changed files.** Even if the repo review skill excludes some files (e.g. style files), review them against any repo rule (`.claude/rules/`) that applies to them. If the excluded scope and the repo rules disagree, list it under "Needs confirmation" so the repo owner knows | Repo `CLAUDE.md` |

- Do not report what lint and formatters catch.
- Do not change code. Suggest a fix in a line or two at most.
- Do not write "no impact" without evidence. Write "not checked" for what you could not check (team rules §3).

## 4. Summarize and confirm

Show the user first. One line per finding, in four groups: "Must fix before merge", "Product owner check" (personal data, permissions), "Needs confirmation" and "Notes".

```markdown
**AI review** (<reviewer name>'s Claude, does not block merge)   ← "AI self-review" when the author runs it

### Must fix before merge
- `src/a.ts:42` <what is wrong and why>. Basis: <rule section or plan file>

### Product owner check
- `src/a.ts:42` <personal data or permissions: whose what becomes visible or allowed to whom>. Grade 2 or higher

### Needs confirmation
- <where judgment is needed, and the question>

### Notes
- <suggestions that need not be fixed>

Not checked: <none | what>
```

If there are no findings, keep it short: "Must fix before merge: none".

## 5. Post to the PR

A PR comment is visible to others. Post it only after the user has checked the content and said to post it. Do not approve or request changes; a person does that in the code host's web UI.

- Write the comment to a temporary file and post it with the `Comment on a PR` method in `## Tools`, passing the body from that file. Delete the file afterwards. If the method is missing or still a placeholder, ask the user how to post it and show the file path.
- If you review the same PR again, post a new comment whose first line is "Re-review (at <first 7 chars of the commit>)".
- If you said the grade should go up, do not change the label. Leave it to the author and the tech lead.

## What this skill does not do

- Approve, request changes, merge or change labels.
- Fix code or push on the author's behalf.
- Send review results to a team chat separately. Team notification is handled as the `Team notification` entry in `## Tools` says.
