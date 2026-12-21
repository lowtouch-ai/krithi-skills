# Normalized ticket schema

Every provider's `get()`, `create()` and `update()` return exactly this shape, whatever system the
ticket came from. `get-ticket`, `create-ticket`, `update-ticket` and anything that calls them
(`plan-builder`, `prepare-pr`, `review-pr`, `validate-pr`) only ever read/write this shape, never a
system-specific one.

| Field | Type | Notes |
|---|---|---|
| `system` | string | `"jira"` \| `"github"` \| (later) `"servicenow"` |
| `key` | string | Jira key (`ABC-123`) or `owner/repo#123` for GitHub |
| `number` | int or null | GitHub issue number; null for Jira |
| `url` | string | Browser URL to the ticket |
| `title` | string | |
| `description` | string | Full body/description text |
| `type` | string or null | `story` \| `task` \| `bug` \| `sub-task`; GitHub derives this from a mapped label (`references/github-mapping.md`) and is `null` if no matching label is present |
| `status` | string or null | Jira: the workflow status name, lower-kebab (`in-progress`). GitHub: `open` or `closed` |
| `priority` | string or null | `high` \| `medium` \| `low`; GitHub derives this from a mapped label, `null` if absent |
| `assignee` | string or null | Display name (Jira) or login (GitHub) |
| `labels` | list[string] | Raw label/tag names as the system stores them |
| `acceptance_criteria` | string or null | Jira: a custom field (its ID is project-specific -- verify against the sandbox project, see `jira.py`'s docstring). GitHub: text under an `## Acceptance Criteria` heading in the body, if present |
| `comments` | list[{author, timestamp, body}] | |
| `attachments` | list[{name, url}] | |
| `links` | list[{relation, key, title}] | Other linked issues/tickets |
| `parent` | {key, title} or null | The parent issue or epic |
| `warnings` | list[string] or absent | Only present when `create()`/`update()` partially succeeded: the ticket shown is the real, current state, but something about the request didn't fully apply (see "Partial failures" below). Absent on a clean success -- never an empty list. |

## Partial failures: when `create()`/`update()` return a ticket with `warnings`

`gh issue create --label X` is not fully atomic. GitHub Issues validates that a label *exists*
before creating anything (so a nonexistent label correctly blocks creation entirely, confirmed in
testing), but *applying* an existing label to the new issue is a separate step that can fail on its
own -- for example, an account that can file issues on a public repo but lacks permission to attach
labels. When that happens, `gh` still creates the issue, then reports the whole command as failed.

Rather than either hiding that orphaned ticket or pretending the request fully succeeded,
`GitHubProvider.create()` recovers the real issue number from `gh`'s output, fetches its true
current state, and returns it with a `warnings` list containing `gh`'s own error text. The caller
(`create-ticket`, or whatever's using `get-ticket` directly) must show `warnings` to the user when
present -- a created ticket missing its intended type/priority label is not the same as success.

## Verify before relying on this in production

Two things in `providers/jira.py` are best-effort because Atlassian's `acli` docs did not confirm
them at the time this was written (December 2026): the `workitem update` command's exact flags, and
whether `workitem transition list` reliably lists an issue's valid transitions. Both are flagged
inline in `jira.py`. Confirm both against a real sandbox Jira Cloud project before depending on
`update-ticket`'s field edits or `update-ticket`'s "change status" option in production, and adjust
the flags there if acli's current version differs.
