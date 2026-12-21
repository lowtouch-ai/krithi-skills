---
name: update-ticket
description: Edit a Jira or GitHub ticket's fields, add a comment, change its status, or link a pull request to it. Detects the system from the reference the same way get-ticket does, falling back to the repo's configured default or asking. Always fetches the ticket's current state first and shows a before/after diff for every change (field edits, the status move, the PR link) and waits for a yes before writing anything; a new comment is shown as the text to add. Reuses get-ticket's installed adapters and sign-in state; needs get-ticket installed. Use when asked to update, edit, comment on, transition, close, reopen or link a PR to a ticket, issue, story, task or bug.
---

# Update ticket

Fetches the ticket's current state, computes what would change, shows a before/after diff, and
only on a yes applies it. All Jira/GitHub adapter code lives in `get-ticket`; this skill only
computes and renders the diff.

**fetch current → compute diff → ⏸ approve → apply**

## Hard rules

1. **Never write before a yes.** `scripts/update_ticket.py` defaults to `--preview`; `--commit`
   only runs after the user has seen the diff and said yes.
2. **The diff is against the real current ticket**, fetched fresh each time, never against a stale
   copy the caller might be holding.
3. **No tokens, anywhere**; sign-in is handled by `get-ticket`'s `auth_check.py`.
4. **If `get-ticket` isn't installed or isn't signed in**, say so plainly and stop.

## Workflow

`<skill-dir>` is the folder containing this file.

### 0. Check the machine
Same as `create-ticket` step 0: reuse `get-ticket`'s `auth_check.py` via `scripts/_base.py`.

### 1. Resolve and preview
```bash
python3 <skill-dir>/scripts/update_ticket.py <ref> [--system jira|github] [--repo O/R] \
  [--set field=value ...] [--comment "text"] [--status name] [--link-pr URL]
```
Combine whichever of `--set`/`--comment`/`--status`/`--link-pr` the user asked for in one call. Show
the printed preview as a readable before/after (`references/update-rules.md` explains what each
looks like) and ask, and wait:
> Apply this change?

### 2. Apply
Only after a yes, re-run the same command with `--commit`. Report what changed, print the new
ticket state, and surface any provider error as-is (for example an invalid Jira status transition)
without retrying with a guessed alternative.

**If the result has a `warnings` field, the change only partially applied** (for example, GitHub
couldn't attach a label the account lacks permission for, or a priority change on Jira, which `acli`
has no way to set at all -- see `skills/get-ticket/references/schema.md`). Report this plainly:
what actually changed, what didn't, and why. Never call it a clean success when `warnings` is
present.

## Files

- `scripts/_base.py` - locates `get-ticket` and imports its adapters/config.
- `scripts/update_ticket.py` - fetches, diffs, previews, and (with `--commit`) applies the change.
- `references/update-rules.md` - what each kind of change looks like and status/PR-link specifics.
