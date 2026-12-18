# Security policy

`apply.sh`, the hooks in `team/hooks/` and the check scripts in `team/skills/` run on the machine of everyone who
installs this kit. A flaw in them can reach every repo that uses it, so please report one privately first.

## Reporting a vulnerability

Use GitHub's private report form: <https://github.com/humhon-labs/graded-team-kit/security/advisories/new>
(the **Report a vulnerability** button on the Security tab).

Please do not put the details in a public issue, pull request or discussion. If the form is not available to you,
open an issue that says only that you have a security report, and a maintainer will contact you.

A useful report says:

- which file and which version (commit) you looked at
- what an attacker needs: write access to the repo, a pull request from a fork, a file the AI reads, nothing at all
- the steps to reproduce it, and what happens
- what you think the impact is

There is no guaranteed response time. A maintainer replies after reading the report, agrees with you on when the
details can be made public, and credits you in the fix unless you ask not to be named.

## What counts

Report these privately:

- A way to make `apply.sh`, a hook or a check script run a command, or write, overwrite or delete files, that the
  person running it did not ask for. Input that can carry it includes a plan file, `.team/config.yml`,
  `.team/risk-areas.yml`, a file in `contracts/`, `.mcp.json`, `.claude/settings.json`, a PR body, a branch name
  and a commit message.
- A way to get something approved for every teammate without a person reading it, such as an MCP server or a
  permission in the shared `.claude/settings.json`.
- A secret or a token that the kit prints, stores or sends somewhere.
- A way for someone without write access (for example through a pull request from a fork) to make the checks report
  a lower grade than the rules give.

## What does not count

- **The AI not following a rule.** The rules and skills are instructions to an AI agent, not a security boundary. The
  hooks run after the AI has acted and only report what they find, and labels alone do not block a merge:
  enforcement comes from your code host (required reviews, branch protection), as `team/INTERFACE.md` §5 says. A wrong grade caused by an ordinary bug is
  a normal issue.
- **Claude Code itself or the model.** Report those to Anthropic.
- **A repo that installed the kit.** Its own code and settings belong to its owners.

Not sure which it is? Report it privately. A report that turns out to be an ordinary bug is moved to a public issue.

## Supported versions

Fixes land on `main`. There are no maintained older versions. A repo that installed the kit gets a fix by pulling
this repository and running `apply.sh` again, which copies the hooks and skills again from the source.
