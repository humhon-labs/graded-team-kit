<!--
Source: graded-team-kit/areas/frontend.md. Copied into repos by apply.sh as .claude/rules/area-frontend.md. Do not edit the copy; change the source and re-run apply.sh.
Changing this file is grade 2. Owner: the frontend area lead.

Starter area rules. Keep only what repeats in two or more of your repos; replace with your own.

Without paths: frontmatter the copy is loaded at the start of every session.
If backend and frontend live in one repo, add this frontmatter at the very top of the copy so it loads only for frontend paths:
  ---
  paths:
    - "frontend/**"
  ---

Keep only what repeated in two or more frontend repos, whatever the framework.
-->

# Frontend area rules

## Handling authentication failures

- Only 401 (and any codes the repo defines) logs the user out. Do not log the user out on network errors or transient request failures; doing so causes forced logouts right after sign-in.
- List every place that interprets 401 as "session expired" (interceptors, middleware; a server-rendered app can have one on the server and one on the client) in the repo `CLAUDE.md`, and review any change to that interpretation together with the backend. Backends may translate an upstream 401 into another code for exactly this reason (backend area rules).

## Environment variables

- Never put secrets in environment variables that end up in the browser bundle (`NEXT_PUBLIC_*`, `VITE_*`). Calls that need a secret go through the server (an API route or a proxy).

## Switching accounts and screen context

- On logout, login and account switch, clear the previous account's cache, global store and in-flight requests. A request from the previous account must never go out with the next account's token, and the previous account's data must never be shown.
- Test that global store state resets when the screen context changes. Otherwise an error state from the previous context can stay on screen.

## Reading designs

- If there is a design file (for example in Figma), read values from its variables and design context through the design tool's MCP (for Figma: `get_variable_defs`, `get_design_context`) and map them to the repo's tokens. Use screenshots only to see the layout. Never pick colors, fonts, weights, spacing or text from a screenshot; that is how implementations drift from the design.
- Use the exact text from the design or the spec. For text and states the design does not cover (empty list, error, loading), treat what you write as a temporary decision and ask product or design to confirm it (an issue comment or the owner).
