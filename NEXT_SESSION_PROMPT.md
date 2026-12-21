# Next session prompt: ticket skills (get-ticket / create-ticket / update-ticket)

Paste this whole file as your first message to continue the work.

## Context

I (Midhun, midhunj@ecloudcontrol.com) asked for three krithi-skills skills so the other skills can
read and write tickets in Jira Cloud and GitHub Issues (ServiceNow planned for later): `get-ticket`
(fetch a ticket by key/number/URL), `create-ticket` (file a new story/task/bug/sub-task),
`update-ticket` (edit fields, comment, change status, link a PR). All three were built in the
2026-12-17 session, then **live-tested extensively** across two further sessions (2026-12-18 to
2026-12-21) against a real GitHub sandbox repo and a real Jira Cloud sandbox site — this is by far
the most load-bearing part of this work, since live testing found 14 real bugs that neither the
design review nor the fixture-based unit tests caught. See
[the original plan](~/.claude/plans/lovely-giggling-flask.md) for design reasoning, and each skill's
`SKILL.md` plus `skills/get-ticket/references/schema.md` for current, authoritative behavior.

**Repo:** `/home/user/ai-ml-project/Skill` (`lowtouch-ai/krithi-skills`)
**Status: everything is merged into `main`.** PRs #37 through #49 (get-ticket/create-ticket/
update-ticket plus 14 live-testing bug-fix PRs) are all merged. There is no outstanding branch or
PR for this work as of this writing.

## Test infrastructure still in place (reuse it, don't rebuild it)

- **GitHub sandbox repo**: `Midhun-AI-ML/ticket-skills-sandbox` (private, `krithi-ai-dev` added as a
  collaborator with `write` permission — already accepted). Has test issues #1–#7 from prior
  sessions; safe to keep using or to clean up.
- **Jira sandbox site**: `https://ecloudcontrol-team-y4mm2nv7.atlassian.net`, project key `KAN`
  (a team-managed/service-management-style project — issue types are `Epic, Subtask, Task,
  Incident, Service Request`; no `Story`/`Bug` in this scheme, that's a project-template choice,
  not a bug). Has test tickets KAN-1 through KAN-7. `acli` is signed in via API token (not `--web`,
  since that needs an SSH port-forward on a headless box — see git history for the exact steps if
  it needs redoing on a new machine).
- **Remote test machine**: a separate box (`kriti_codex_dev@server-g`) running Codex, used for all
  the actual live testing via pasted terminal output. `~/.krithi/tickets.json` there has both
  `github.default_repo` and `jira.site_url`/`jira.default_project` set to the sandbox values above.
- **Install method that actually works**: `$skill-installer`'s own `install-skill-from-github.py
  --method download` was found unreliable (doesn't always pull fresh content — possibly caches the
  download). The method that reliably works every time:
  ```bash
  rm -rf /tmp/krithi-skills ~/.codex/skills/<name>
  git clone https://github.com/lowtouch-ai/krithi-skills.git /tmp/krithi-skills
  cp -r /tmp/krithi-skills/skills/<name> ~/.codex/skills/<name>
  ```
  **Always verify with `grep` for a known string from the latest fix before trusting a reinstall** —
  multiple times this session, "I reinstalled" turned out not to have actually happened or not to
  have picked up the latest commit, and re-testing against stale code wasted real effort.

## What's confirmed working (live, both systems)

- `get-ticket`: full read path — title, description, type, status, priority, assignee, labels,
  acceptance criteria (where configured), comments, attachments, links, parent/epic — on both
  GitHub and Jira.
- `create-ticket`: story/task/bug/sub-task (GitHub: issue + mapped labels) on both systems,
  including Jira's issue-type-scheme validation and GitHub's label-must-exist validation, both
  surfaced as clear errors rather than silently dropped.
- `update-ticket`: field edits, comments, status transitions, PR linking (falls back to a comment
  on both systems, since neither has a native "link an external URL" primitive) — all confirmed.
- Partial-failure handling: both adapters can return a ticket with a `warnings` field when a
  request only partially applied (e.g. GitHub label-permission denial after the issue is already
  created; Jira priority, which `acli` has no way to set at all) — this is now correctly surfaced
  all the way through `update-ticket`'s and `create-ticket`'s output, never hidden or falsely
  claimed as full success.

## 14 real bugs found and fixed this round — all merged, all documented

Full detail is in each PR's description (#39–#49) and in `skills/get-ticket/references/schema.md`'s
"Verified live" sections. Short list, GitHub (6): `link_pr` returned the wrong object; priority/type
label swap left duplicate labels; status label swap left stale labels on close/reopen; `gh`'s real
"not found" error text wasn't recognized; an invalid/unconfigured status name was silently accepted;
a partially-failed `create` (issue made, label-apply denied) was reported as total failure, hiding
a real orphaned ticket. Jira (8): wrong browse `url` (internal REST host instead of the public site);
rich-text fields (description, comments) came back as raw ADF JSON instead of plain text; wrong
subcommand (`update` vs the real `edit`) and wrong labels flag (`--label` vs `--labels`); a
priority-only change still attempted a now-op `edit` call that `acli` rejects; `update-ticket`
silently discarded `warnings` whenever `--link-pr` wasn't given; **`acli`'s exit code is not
reliable** — a rejected transition printed `✗ Failure: ...` but exited 0 (fixed with a `_failed()`
helper that also checks for the `✗` marker, applied to every write call); `set_status()` sent our
normalized lower-kebab status (`in-progress`) instead of Jira's real display name (`"In Progress"`);
sub-task's issue-type spelling differs between team-managed (`Subtask`) and classic (`Sub-task`)
Jira projects (fixed with a try-then-retry-with-alternate-spelling approach, plus read-side
canonicalization).

## What's still open

1. **Jira priority cannot be set at all — now confirmed closed, not just suspected.** `acli` has no
   `--priority` flag on either `create` or `edit` (confirmed against the official command reference).
   On 2026-12-21, the `--generate-json`/`--from-json` path was checked for real on `server-g`:
   `acli jira workitem create --generate-json`'s template has no `priority` field at all (only
   `additionalAttributes`, `assignee`, `description`, `labels`, `parentIssueId`, `projectKey`,
   `reporter`, `summary`, `type`), and `--generate-json` can't even be combined with `--key` on
   `edit` (acli rejects the combination outright). There is no remaining supported path to set Jira
   priority with this `acli` version — don't re-investigate this without a new `acli` release that
   adds the field. See `skills/get-ticket/references/schema.md`'s "Verified live" section for the
   full detail.
2. **`acceptance_criteria`'s custom field ID is a per-project guess** (`customfield_10010`). Confirmed
   on `KAN` to simply not match (reads back `null`, which is correct degraded behavior, not a bug) —
   there's no universal field ID across Jira sites; it would need to be made configurable per
   project if this needs to actually work.
3. **GitHub Projects v2 status sync not implemented** — `status` beyond open/closed only adds/removes
   a label; a repo driving status from a Projects v2 board needs its board field updated separately.
4. **GitHub sub-issues are not wired up** — `create-ticket --parent` for GitHub is a label + a body
   mention, not a true parent/child relationship.
5. **Not yet tested live:** `NotSignedIn` error path on either system (would mean actually signing
   out mid-session, not done to avoid disrupting the working setup), and `acli`/`gh` CLI timeout
   handling (the `subprocess.TimeoutExpired` catch added early on has never actually been exercised
   against a real hang).
6. **ServiceNow adapter not built** — by design, deferred. See
   `skills/get-ticket/references/servicenow-notes.md` for how to add it behind the same
   `TicketProvider` interface.
7. **`twg` (Teamwork Graph CLI) vs `acli`** — researched and decided to stay on `acli` for now; full
   comparison in `skills/get-ticket/references/twg-vs-acli.md`. Revisit once `twg` documents a
   non-interactive auth path for ordinary developer accounts (today only org-admin-scoped headless
   auth exists) and its `update --comment` memory-leak bug (atlassian/twg-cli#25) is fixed.
8. **`docs/ticket-skills-test-cases.md`** (a detailed test-case table, 44+ cases) was written but
   never merged — it only exists on the closed, abandoned PR #38's branch
   (`Midhun/skills/ticket-skills-test-cases`). Worth resurrecting and updating with everything
   learned in this round if a durable test-case reference is still wanted.

## First things to do when you resume

1. `git -C /home/user/ai-ml-project/Skill fetch origin main && git log origin/main -5 --oneline` to
   confirm nothing's changed since this was written (and that your local git remote actually fetches
   `main` — a stale `remote.origin.fetch` refspec caused real confusion earlier this round; if
   `git branch -r` doesn't show a healthy `origin/main` tracking ref, check
   `git config --get-all remote.origin.fetch`).
2. If continuing live testing: the sandbox repo/site and `server-g` test machine are still set up
   (see above) — just reinstall with the verified `git clone`+`cp -r` method and re-verify with
   `grep` before trusting any "it's reinstalled" claim.
3. If tackling an open item above, each one lists exactly what's needed to close it.
