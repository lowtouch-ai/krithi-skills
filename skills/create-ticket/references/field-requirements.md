# Field requirements per ticket type

| Type | Required | Optional |
|---|---|---|
| `story` | `title` | `description`, `priority`, `labels`, `acceptance_criteria`, `assignee` |
| `task` | `title` | same as story |
| `bug` | `title`, `description` (what's broken and how to reproduce) | `priority`, `labels`, `acceptance_criteria`, `assignee` |
| `sub-task` | `title`, `parent` | same as story, plus `parent` is required (a Jira key or, for GitHub, the parent issue's reference) |

Jira also always needs `project` (falls back to `~/.krithi/tickets.json`'s `jira.default_project`);
GitHub always needs `repo` (falls back to `github.default_repo`).

## Jira specifics

`priority` cannot be set on Jira: `acli` has no `--priority` flag on either `create` or `edit`
(confirmed against its official command reference), and its `--generate-json`/`--from-json`
JSON-editing workflow doesn't help either — the `create --generate-json` template has no `priority`
field, and `--generate-json` can't even be combined with `--key` on `edit`. This is a settled
limitation of this `acli` version, not an unimplemented feature. If `priority` is requested, the
ticket is still created/updated for everything else, and the result carries a `warnings` entry
saying priority wasn't applied — show that to the user; don't claim it was set. See
`skills/get-ticket/references/schema.md`'s "Verified live" section for the full state of what works.

## GitHub specifics

- `type` and `priority` become labels via `~/.krithi/tickets.json`'s `label_mapping` (see
  `skills/get-ticket/references/github-mapping.md`). If the mapped label doesn't exist in the repo
  yet, `gh issue create` fails and the skill reports that error rather than creating the issue
  without its type/priority label.
- `sub-task`'s `--parent` is not a true GitHub sub-issue relationship yet; it is recorded as a line
  in the new issue's body ("Parent: <ref>") and the `type:subtask` label. See
  `skills/get-ticket/references/github-mapping.md` for the plan to wire up real sub-issues later.
- Acceptance criteria are written into the body under an `## Acceptance Criteria` heading, the same
  heading `get-ticket` looks for when reading a GitHub issue back.
