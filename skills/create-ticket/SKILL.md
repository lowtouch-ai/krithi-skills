---
name: create-ticket
description: Create a story, task, bug or sub-task in Jira Cloud, or (in GitHub) an issue carrying the matching type/priority labels or a sub-task-labeled issue, from a title, description, priority, labels, acceptance criteria and parent/epic. Detects the system the same way get-ticket does (a Jira project or key means Jira; an owner/repo means GitHub) and falls back to the repo's configured default from ~/.krithi/tickets.json, or asks. Before creating anything it shows the user the full ticket exactly as it will be written and waits for a yes. Reuses get-ticket's installed adapters and sign-in state; needs get-ticket installed. Use when asked to create, file, open or log a ticket, issue, story, task, bug or sub-task.
---

# Create ticket

Builds a ticket from the given fields, shows the full ticket for approval, and only on a yes calls
the matching provider's `create()`. All Jira/GitHub adapter code lives in `get-ticket`
(`scripts/_base.py` locates it); this skill only shapes fields and renders the preview.

**gather fields → show full ticket → ⏸ approve → create**

## Hard rules

1. **Never create anything before a yes.** `scripts/create_ticket.py` defaults to `--preview`;
   `--commit` is only ever run after the user has seen the exact ticket and said yes.
2. **No tokens, anywhere** (same rule as `get-ticket`): this skill never asks for or stores a
   credential; sign-in is handled by `get-ticket`'s `auth_check.py`.
3. **Facts come from what the user gave**, never invented. If a required field is missing
   (`references/field-requirements.md`), ask for it rather than guessing a placeholder.
4. **If `get-ticket` isn't installed or isn't signed in**, say so plainly and stop; do not attempt a
   workaround.

## Workflow

`<skill-dir>` is the folder containing this file.

### 0. Check the machine
Run `get-ticket`'s `auth_check.py` for whichever system this ticket targets (see `get-ticket`'s
SKILL.md step 0); it is the same check, reused via `scripts/_base.py`. If it isn't installed, tell
the user to install `get-ticket` first (`$skill-installer install .../skills/get-ticket`) and stop.

### 1. Gather the fields
Ask only for what's missing, per type (`references/field-requirements.md`): title; description;
type (story/task/bug/sub-task); priority; labels; acceptance criteria; assignee; parent/epic (for a
sub-task); and the target project (Jira) or repo (GitHub) if no default is configured.

### 2. Preview
```bash
python3 <skill-dir>/scripts/create_ticket.py --system <jira|github> [--project P|--repo O/R] \
  --type <type> --title "..." --description "..." [--priority high] [--label a --label b] \
  [--parent KEY] [--assignee who] [--acceptance-criteria "..."]
```
Show the user the full ticket exactly as this prints it (every field, the project/repo it will be
created in, any label that will be added for type/priority). Ask, and wait:
> Create this ticket?

### 3. Create
Only after a yes, re-run the same command with `--commit`. Report the new ticket's key/number and
URL. If `gh`/`acli` returns an error (for example a label that doesn't exist in the repo), show it
as-is and ask the user how to proceed; never silently drop a field to make creation succeed.

**If the result has a `warnings` field, the ticket was created but not fully as asked** (for
example, GitHub created the issue but couldn't attach a label the account lacks permission for --
see `skills/get-ticket/references/schema.md`'s "Partial failures"). Report this plainly as a partial
success, not a clean one: the key/URL, which fields actually applied (from the ticket data itself,
not just what was requested), and the warning text. Never call it done without mentioning this.

## Files

- `scripts/_base.py` - locates `get-ticket` and imports its adapters/config.
- `scripts/create_ticket.py` - builds fields, previews, and (with `--commit`) creates the ticket.
- `references/field-requirements.md` - required/optional fields per type, GitHub specifics.
