<!--
Source: graded-team-kit/areas/backend.md. Copied into repos by apply.sh as .claude/rules/area-backend.md. Do not edit the copy; change the source and re-run apply.sh.
Changing this file is grade 2. Owner: the backend area lead.

Starter area rules. Keep only what repeats in two or more of your repos; replace with your own.

Without paths: frontmatter the copy is loaded at the start of every session.
If backend and frontend live in one repo, add this frontmatter at the very top of the copy so it loads only for backend paths:
  ---
  paths:
    - "backend/**"
  ---

Keep only what repeated in two or more backend repos, whatever the language. Language-specific rules stay in the repo.
-->

# Backend area rules

## Deploy

- Merge is not deploy: confirm the deploy actually ran and the running version changed, per the repo `CLAUDE.md` `## Merge and deploy`, before you write "deployed". A deploy trigger can fail silently and leave nothing running. Which branch goes to which environment, and how a deploy starts, are in that section.
- Before creating a PR into a branch that goes to prod (for example `main`), confirm with the user. In many repos, merging into that branch is the prod deploy.

## Runtime values

- The source of truth for production config differs by repo: a deployment repo, a config file in the repo, a secrets manager, a settings table in the DB. Check the repo `CLAUDE.md` `## Source of truth for runtime values`. Do not conclude how production behaves from code defaults or a local `.env`.

## Incident causes

- A 5xx response body does not contain the cause. The caller wraps it, or the server replaces it with a generic message. Find the cause in server-side records (container logs, traces, alerts); where to look is in the repo `CLAUDE.md` `## Where incident causes show up`.
- Do not expose stack traces or internal details in responses. Throw the exception and let the top-level handler build the response.

## Logs

- The number of log lines must not grow with the size of the request. Do not log at INFO inside loops. One large request can otherwise push everything else out of the retained logs.
- Log a failure as one line with a fixed, searchable event name (for example `[REQUEST_FAILED]`, `billing.request.failed`). Monitors and search queries depend on these strings, so do not rename them.
- Add the identifiers needed to trace one case (request ID, organization or customer ID, domain ID) as structured keys.

## DB

- Change the schema only through the path the repo defines (migration directory, shared model package). Do not define a separate model inside the app. Some repos share a DB with other services.
- Never edit a migration that has already been applied; add a new one.
- Humans apply prod DDL and run prod DB queries (team rules §4). The agent writes the query and presents it.
- When writing a query for prod, avoid aggregations and full scans over large collections and tables, and do not run queries in parallel. A read-only analytics query can take production database nodes down.

## API compatibility

- Do not change an existing API's URL, response wrapper, error codes or the meaning of its status codes. Frontends and apps depend on that shape. Example: if a frontend treats 401 as "session expired", do not pass an upstream service's 401 straight through; translate it (for example to 502), or the user gets logged out.
- If it has to change, check whether it is a contract in `contracts/` and follow team rules §3.
