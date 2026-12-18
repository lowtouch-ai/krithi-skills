# GitHub Issues field mapping

GitHub Issues has no built-in type or priority field, and "status" is only open/closed (plus,
optionally, a Projects v2 board's own status field). The ticket skills bridge this with labels,
configured once in `~/.krithi/tickets.json`'s `label_mapping` (`config.DEFAULT_LABEL_MAPPING` is
the seed value; edit the file to change it for a repo):

```json
"label_mapping": {
  "type":     { "story": "type:story", "task": "type:task", "bug": "type:bug", "sub-task": "type:subtask" },
  "priority": { "high": "priority:high", "medium": "priority:medium", "low": "priority:low" },
  "status":   { "open": "open", "in-progress": "status:in-progress", "closed": "closed" }
}
```

- **Reading** (`GitHubProvider._normalize`): `type` and `priority` are read back by reverse-looking-up
  whichever of the issue's labels appears as a value in the mapping. If an issue carries no matching
  label, the field is `null` -- never guessed from the title or body.
- **Writing** (`create`/`update`): `create-ticket` maps the requested `type`/`priority` to a label and
  adds it alongside any labels the user asked for directly. `update-ticket` does the same when asked
  to change type or priority.
- **Status**: `open`/`closed` always maps to GitHub's native issue state (`gh issue close`/`reopen`).
  Mapping `status` to something finer (e.g. `status:in-progress`) only adds/removes a label; it does
  **not** move a Projects v2 board item today. A repo that drives status from a Projects v2 board
  needs its board's status field updated separately (`gh project item-edit` / the GraphQL API) --
  not yet implemented here; track it alongside the ServiceNow adapter as a follow-up (see
  `servicenow-notes.md`'s "future adapters" note).
- **Sub-tasks**: a Jira `sub-task` created against a parent maps, for GitHub, to an issue carrying
  the `type:subtask` label; true GitHub "sub-issues" (the parent/child relationship some `gh`
  versions expose) are not wired up yet -- `create-ticket`'s `--parent` for GitHub is first
  implemented as "add a labeled issue and mention the parent in the body", documented in
  `skills/create-ticket/references/field-requirements.md`.

Labels that don't exist yet in a repo are not created automatically; `gh issue create --label X`
fails if `X` isn't a label in that repo. `create-ticket` surfaces that error rather than silently
dropping the label, since silently dropping it would misrepresent the ticket's type/priority.
