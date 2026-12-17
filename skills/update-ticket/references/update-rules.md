# What update-ticket can change, and how it's shown

`update_ticket.py` always fetches the current ticket first, so the diff it shows is computed
against the real current state, not against what the caller assumes it to be.

| Action | Flag | Shown as |
|---|---|---|
| Edit a field | `--set field=value` (repeatable; `--set labels=a,b` for a list) | `field_changes`: `{field: {before, after}}`, only for fields that actually differ |
| Add a comment | `--comment "text"` | `comment_to_add` (no before/after - a comment is additive) |
| Change status | `--status <name>` | `status_change: {before, after}`, omitted if the ticket is already in that status |
| Link a PR | `--link-pr <url>` | `pr_link_to_add` |

All four can be combined in one call; under `--commit` they apply in the order: field edits, then
comment, then status change, then PR link.

**Status names.** For Jira, pass the workflow status exactly as `get-ticket` reports it (lower,
hyphenated, e.g. `in-progress`); `set_status` asks `acli` to transition to that name and surfaces
acli's own error if it isn't a valid transition for the ticket's current state (Atlassian's CLI does
not reliably expose a list of valid transitions to check against first - see
`skills/get-ticket/scripts/providers/jira.py`'s docstring). For GitHub, `open`/`closed` map to the
issue's native state; anything else in the configured `status` label mapping only adds/removes a
label (see `skills/get-ticket/references/github-mapping.md`).

**Linking a PR.** Jira has no "web link" command in `acli`, so `link_pr` posts a formatted comment
("Linked pull request: <url>"). GitHub does the same via `gh issue comment`, since issues don't have
a first-class "linked PR" slot distinct from a comment either (GitHub's UI auto-links a PR that
mentions "Fixes #123" in its description instead - that's a convention for the PR author to use, not
something this skill sets).
