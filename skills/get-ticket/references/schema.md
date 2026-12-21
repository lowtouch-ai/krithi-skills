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

Jira's adapter uses `warnings` for a different reason: `acli` has no `--priority` flag on either
`create` or `edit` (confirmed against the official command reference, not assumed), so a requested
priority is never applied. `JiraProvider.create()`/`update()` add a warning explaining this instead
of silently dropping the request or falsely claiming the priority was set. This was re-confirmed via
`acli`'s own `--generate-json` output (see "Verified live" below) -- not just the `--help` text --
so this is a settled limitation of this `acli` version, not an unimplemented feature.

## Verified live (December 2026) against a real Jira Cloud sandbox site

`get()` (including ADF-to-plain-text conversion for description/comments, and the browse `url`
built from the configured `site_url`), `create()`, `update()` (title/description/labels via acli's
`workitem edit` -- note the subcommand is `edit`, not `update`, and its label flag is `--labels`,
plural, unlike `create`'s singular `--label`), `add_comment()` and `set_status()`/`link_pr()`'s
underlying `transition` and `comment create` commands all work as coded, confirmed against a real
site and real tickets.

**Confirmed, and no longer uncertain:** `workitem transition list` is **not** a real subcommand
(it errors on a missing `--status` flag, not on anything about listing) -- `list_transitions()`
always returns `[]` now, rather than best-effort trying a command that doesn't exist.

**A systemic finding that affects every write call:** `acli`'s exit code cannot be trusted for
failure detection. A rejected transition printed `✗ Failure: KAN-4 can't be transitioned: No
allowed transitions found for given status` but still exited `0`. Every `acli` call in `jira.py`
is now checked with `_failed()`, which also treats `acli`'s own `✗`-prefixed error/failure text as
a failure regardless of exit code -- not just `set_status()`, since the same silent-success risk
applies to `create`, `edit` and `comment create` too.

**Confirmed and fixed:** `acli jira workitem transition --status` needs Jira's real display name
("In Progress", title case, with a space), not our normalized lower-kebab form (`in-progress`) --
passing the lower-kebab form directly was rejected. `set_status()` now converts input that looks
like our own normalized form back to title-case-with-spaces before calling `acli` (a caller that
already passes a real display name is left untouched). This is a lossy inverse of `_normalize()`'s
`.lower()` -- an acronym-style status like Jira's own "QA Review" would come back as "Qa Review",
not restored perfectly -- but it's confirmed correct for the common case (`to-do` -> `To Do`,
`in-progress` -> `In Progress`).

**Confirmed and fixed:** `link_pr()` (via `add_comment()`) works on Jira, same as GitHub. Jira's
built-in sub-task type is spelled **"Subtask"** (no hyphen) in team-managed projects -- the modern
default, confirmed against `KAN` -- but **"Sub-task"** (hyphenated) in classic/company-managed
projects. `create()` tries the team-managed spelling first and retries once with the classic
spelling only on a matching "valid issue type" error (never on an unrelated failure); `_normalize()`
canonicalizes either real spelling back to the schema's `sub-task` on read, so callers never see
the project-template-dependent difference.

**Still not verified live:** the `acceptance_criteria` custom field id (`customfield_10010` is a
per-project guess --
confirmed on the test site to simply not match, reading back `null`, which is the expected
degraded behavior, not a bug).

**Confirmed closed, not just assumed: Jira priority cannot be set via `acli`'s JSON workflow
either.** `acli jira workitem create --generate-json`'s template has no `priority` field at all --
only `additionalAttributes` (generic custom fields), `assignee`, `description` (ADF), `labels`,
`parentIssueId`, `projectKey`, `reporter`, `summary`, `type`. And `--generate-json` is mutually
exclusive with `--key` on `edit` (`acli` rejects the combination outright), so there is no way to
generate a pre-filled edit template for one existing ticket either. Priority might theoretically be
reachable through `additionalAttributes` as a site-specific `customfield_XXXXX`, but that has the
same problem as `acceptance_criteria`'s custom-field-ID guess above -- not a stable field ID across
Jira sites, so not something this skill can rely on. **This stays a documented limitation, not an
open implementation gap** -- see "Partial failures" above for how it's surfaced.
