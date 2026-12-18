# Next session prompt: ticket skills (get-ticket / create-ticket / update-ticket)

Paste this whole file as your first message to continue the work.

## Context

I (Midhun, midhunj@ecloudcontrol.com) asked for three new krithi-skills skills so the other skills
can read and write tickets in Jira Cloud and GitHub Issues (ServiceNow planned for later):
`get-ticket` (fetch a ticket by key/number/URL), `create-ticket` (file a new story/task/bug/
sub-task), `update-ticket` (edit fields, comment, change status, link a PR). All three were built,
unit-tested and wired into `plan-builder`/`prepare-pr`/`review-pr`/`validate-pr` in the prior
session (2026-12-17), then committed and opened as a PR. See
[full plan](~/.claude/plans/lovely-giggling-flask.md) for the original design reasoning if you need
it, and the repo's `README.md` / each skill's `SKILL.md` for the current, authoritative behavior.

**Repo:** `/home/user/ai-ml-project/Skill` (`lowtouch-ai/krithi-skills`)
**Branch:** `Midhun/skills/ticket-skills` (single commit `d89ce51`)
**PR:** https://github.com/lowtouch-ai/krithi-skills/pull/37 (`Midhun/skills/ticket-skills` → `main`, **open, not yet merged**)
**Status:** `main` has not moved since the branch was cut — the branch is fully in sync with `main`, nothing to merge either way.

## What's done (verified)

- `skills/get-ticket/`: `TicketProvider` interface (`scripts/providers/base.py`), `JiraProvider`
  (shells out to `acli`), `GitHubProvider` (shells out to `gh`), config file
  `~/.krithi/tickets.json` (no secrets — each CLI keeps its own signed-in session), reference
  detection, and an install/sign-in check (`scripts/auth_check.py`, same pattern as `video-editor`'s
  `check_env.py`).
- `skills/create-ticket/` and `skills/update-ticket/`: thin skills that reuse `get-ticket`'s adapters
  unchanged via a sibling-lookup shim (same pattern `feature-estimate` uses for
  `migration-estimate`); both default to `--preview` and only write with `--commit` after a yes.
- Wired into `plan-builder` (auto-fetch), `prepare-pr`/`review-pr`/`validate-pr` (link PR, post
  comment, file follow-up tickets) — each degrades to "say so and fall back" when the ticket skills
  aren't installed/signed in.
- Tests: `tests/get-ticket/test_get_ticket.py`, `tests/create-ticket/test_create_ticket.py`,
  `tests/update-ticket/test_update_ticket.py` — all pass, fixture-based, no live CLI calls.
- One live check: `get_ticket.py` against a real public GitHub issue (`octocat/Hello-World#1`,
  read-only) confirmed the GitHub adapter works end to end.
- README updated: new sections for all three skills, table rows, cross-references in the four wired
  skills' descriptions.

## What's open — pick up here

1. **Live Jira Cloud sandbox test — not yet run.** No `acli`/Jira access in the previous session's
   environment. Before trusting this in production:
   - Verify `providers/jira.py`'s `workitem update` flags (summary/description/priority/labels) are
     correct against a real `acli` version — they're best-effort from Atlassian's docs.
   - Verify whether `acli jira workitem transition list --key <K> --json` reliably lists an issue's
     valid transitions, or whether `list_transitions()` should just stay a no-op and `set_status()`
     keep surfacing `acli`'s own error on an invalid transition name (current fallback behavior).
   - Confirm the `acceptance_criteria` custom field id (`customfield_10010` is a placeholder in
     `_normalize()`) against whatever field a real sandbox project actually uses.
   - Needs: a sandbox Jira Cloud site + project, and `acli` installed and signed in
     (`acli jira auth login --web` or `--site/--email/--token` for non-interactive).
2. **Live GitHub write test — not yet run.** Only a read was done, against a public repo (not one of
   ours). Need a **designated test GitHub repo** to run `create-ticket --commit` and
   `update-ticket --commit` (comment, status change, label edits, PR link) against safely. Ask me
   for the repo name if I haven't given it yet.
3. **GitHub Projects v2 status sync not implemented.** `status` beyond open/closed currently only
   adds/removes a label; a repo that drives status from a Projects v2 board needs its board field
   updated separately (`gh project item-edit` / GraphQL) — noted as a follow-up in
   `skills/get-ticket/references/github-mapping.md`.
4. **GitHub sub-issues are not wired up.** `create-ticket --parent` for GitHub is a label + a body
   mention today, not a true parent/child relationship.
5. **ServiceNow adapter not built** — by design, deferred. See
   `skills/get-ticket/references/servicenow-notes.md` for how to add it behind the same
   `TicketProvider` interface when it's time.
6. **PR #37 review/merge** — still open, no reviewer feedback yet. Check if it needs updates before
   merging, or just merge it if approved.
7. **Re-evaluated `twg` (Teamwork Graph CLI) vs `acli` for the Jira adapter — decided to stay on
   `acli` for now.** Full comparison and the "revisit when" conditions are written up in
   `skills/get-ticket/references/twg-vs-acli.md`. Short version: twg is Atlassian's stated future
   direction and has one real edge (reliable transition discovery), but has no usable non-interactive
   auth for a normal developer's own Jira access and an open stability bug on `update --comment`
   (memory growth to 13GB+) — both block it for a script-driven skill today.

## First things to do when you resume

1. Run `git -C /home/user/ai-ml-project/Skill status` and `gh pr view 37` to confirm nothing changed
   since this was written.
2. Ask me (if not already told): which GitHub repo to use for the live write test, and whether I've
   gotten `acli` access to a sandbox Jira site yet.
3. Once sandbox access exists, run the live tests from items 1–2 above, fix whatever `acli`'s real
   flags turn out to be, and update `references/schema.md`'s "Verify before relying on this in
   production" note to reflect what was actually confirmed.
