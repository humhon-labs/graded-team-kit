---
name: verify
description: Starts the changed behavior for real, checks it the way a user would, and records each check with expected result, actual result and outcome in a table (runtime verification). For the web it drives the browser directly with Playwright MCP; whatever cannot be started here (mobile app screens, real devices, external integrations) becomes a checklist for a human. Use for "run runtime verification", "start it and check", "verify", step 6 of the task skill, and when write-pr asks for runtime verification results.
---

<!--
Source: graded-team-kit/team/skills/verify/SKILL.md. Copied into repos by apply.sh as .claude/skills/verify/SKILL.md. Do not edit the copy; change the source and re-run apply.sh.
Based on: team rules §7 (runtime verification).
-->

# Runtime verification

After the tests pass, **actually start** the changed behavior and check it. The goal is not to write "works as expected" but to record **what you saw**. The results go straight into the plan file and the PR's "Verification evidence".

## 1. Decide what to check

- Take the checks from the acceptance criteria and test plan in the plan file (`<plan_dir>/<ISSUE-KEY>.md`) and from the issue's steps to reproduce. For each check, write the **expected result as a number or visible text** (team rules §7). Example: "Order list shows 8 orders, 0 failed payments".
- For each success path, add at least one failure path (empty value, no permission, server error, zero results).
- Add one adjacent screen as a regression check. Areas where the repo `CLAUDE.md` says runtime verification must not be skipped (e.g. UI timing after save) must always be included.
- If there are more than 10 checks, ask the user whether to cut them down.

## 2. Start the app

- Start it as the **runtime verification row** in the repo `CLAUDE.md` `## Verification` says (command, URL, which backend, how to log in).
- **A missing row does not mean it cannot be started.** If nothing is written, do not jump to §4. Instead:
  1. Look for how the repo is started: `README`, run profiles (e.g. `application-*.yml`, `.env.*`), `docker-compose`, `package.json` scripts, repo skills.
  2. Ask everything you found in one go: command, profile, which DB or cache and ports to connect to (including tunnels), server URL, and how to log in (see auth preparation below). Mark guessed values as guesses.
  3. Start it as the user decides. Only if the user says not to start it, or no way can be found, go to §4 and record the reason as "no way to run".
  4. When done, suggest recording the method you settled on as the runtime verification row in the repo `CLAUDE.md` `## Verification` (do not edit it in this task, team rules §3).
- Do this only locally or in dev. **Never change data in stage or prod** (team rules §4). If shared data must be created or deleted, ask first.
- Start servers in the background and stop them when done. If the port clashes with a server already running (another worktree), use a different port.
- **Prepare authentication once, before starting.** If any check needs a login, tell the user all of the following together before starting the server. Do not ask piece by piece during the checks.
  - If the repo `CLAUDE.md` describes how to log in (account, where to put a token), follow it.
  - For screen checks, first suggest that the user logs in themselves inside the Playwright window. Claude never receives passwords.
  - If an API must be called directly, ask the user to put the token in **an environment variable or a file that git does not track**, and take only its name. Do not use tokens pasted into the chat (team rules §9).
  - Tell the user the token must be issued by **the same environment as the server you started**. Example: for a local server, a token obtained by logging in locally. A token from the dev web app may not work on a local server.
  - If the repo `CLAUDE.md` had no method and you settled on one now, suggest to the repo owner that it be written into `CLAUDE.md` (do not edit it in this task, team rules §3).
- Never leave password or token values in commands, files or output (team rules §9).
- If you need to look up data (a database, an observability tool, a production API), ask the user what you will look at and why before looking (team rules §9).

## 3. Check

**Web screens**: with Playwright MCP (`playwright` in the repo `.mcp.json`), type and click in the order a user would.

- For each check, look at the screen state (snapshot or screenshot), console errors, and failed network requests (4xx, 5xx) together. Record any new console error, even if it seems unrelated to the check.
- **Comparing with the design** (when the UI changed and a design file is linked): put a screenshot of the implemented screen next to the design's screenshot from the design tool MCP, and compare the computed styles (color, font, weight) with the "Chosen value" in the plan file's `## UI elements`. Record each difference as a row in the results table. Do not fix values from screenshot differences; read the correct values from the design variables. If no design tool MCP is connected, ask the user.
- Keep screenshots in a temporary folder outside the working folder and do not commit them. If the PR needs them, ask the user to attach them.
- Playwright MCP creates `.playwright-mcp/` (snapshots, console logs) in the folder where the session started. apply.sh adds it to `.gitignore`, so you need not delete it. If it is not in `.gitignore`, delete it when done.
- If the Playwright server is missing or not approved, do not skip ahead. Ask the user to enable `playwright` in `/mcp` and wait. If the repo `.claude/settings.json` has no `enabledMcpjsonServers`, suggest re-running apply.sh. If the user decides not to enable it, go to §4.

**API and backend**: send requests to the server started in §2 with `curl` or the repo's own method (an integration test command), and record the status code and the key fields of the response. Do not paste whole raw responses or personal data.

**Mobile app screens, real devices, background behavior, external integrations**: no automation tool is set up for these. Go to §4.

## 4. Checks for a human

Write the checks that could not be run so a human can follow them right away, and give them to the user.

```
| Check | Where (local, dev, device model) | Steps | Expected |
```

When the user reports the results, fill them into the §5 table as "Verified by: <name>, where". If they could not be checked, record "needs device verification" and the reason. Either way, this never blocks the PR.

## 5. Record the results

Put a `## Runtime verification` section at the end of the plan file (rewrite it if it exists) and write the table below. write-pr moves this section into the PR's "Verification evidence".
In the list above the table, also record the test RED confirmation and the type check, test, lint and build results (including comparison with pre-existing failures). Do not create other sections such as `## Verification log`.

```markdown
## Runtime verification
- Environment: local `pnpm dev` + dev backend, 2026-11-17
- Repo checks: 20 new tests confirmed RED, then passing. 10 tsc errors and 8 test failures are the same on the base branch (pre-existing). Build passes
| Check | Expected | Actual | Result | Verified by |
| --- | --- | --- | --- | --- |
| Drawer closes after save | Save success toast, drawer closes | Toast "Saved", drawer closed | pass | Claude (Playwright) |
| Save fails | Drawer stays open with error text | 500 response shows "Please try again later", no console error | pass | Claude (Playwright) |
| Push notification in background (app) | Notification arrives | - | needs device verification | - |
```

- Under "Actual", write what you saw. Do not write only "OK" or "no problem".
- If any check failed, do not fix it yet; report it to the user first. When called from the task skill, go back to step 5 (implementation), fix it, then run this skill again.

## What this skill does not do

- Change stage or prod data, or use production accounts
- Replace test code. Runtime verification only complements tests; anything an automated test can catch should be made into a test (team rules §7)
