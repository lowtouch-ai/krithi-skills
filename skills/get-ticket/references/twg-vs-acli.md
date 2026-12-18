# acli vs twg (Teamwork Graph CLI) for the Jira adapter

`providers/jira.py` shells out to `acli`, not Atlassian's newer `twg` CLI. This records why, so a
later session doesn't have to re-research it from scratch.

| | **acli** (Atlassian CLI) | **twg** (Teamwork Graph CLI) |
|---|---|---|
| **Positioning** | Older, human-admin-oriented CLI | Atlassian's newer, agent-first CLI — per its own FAQ, explicitly built to replace acli's role for agentic use ("Atlassian CLI was built for human-driven administration before agentic usage was common") |
| **Future** | "Remains supported for now" but Atlassian plans to deprecate it (community-reported, not a verbatim first-party quote) | The stated direction Atlassian is moving toward |
| **Scope** | Jira/Confluence/Bitbucket, CRUD-focused | Jira + Confluence + Bitbucket + third-party connectors (Slack, Drive, Salesforce...), unified graph |
| **Interaction style** | Deterministic subcommands + flags, JSON output | Both plain-language and deterministic subcommands with JSON output — scriptable, not LLM-only |
| **Read a ticket** | `acli jira workitem view KEY --fields '*all' --json` — one call returns everything (comments, attachments, links, parent) | `twg jira workitem get --detail` — but comments/attachments/links appear to be **separate commands** (`workitem attachment query`, `workitem link query`); parent/epic and custom-field coverage unconfirmed |
| **Create / update / comment** | Full CRUD, confirmed working | Full CRUD exists — but `update --comment` has an **open, unresolved GitHub bug**: reported to hang and grow to 13GB+ memory on at least one issue ([atlassian/twg-cli#25](https://github.com/atlassian/twg-cli/issues/25)) |
| **List valid status transitions before changing one** | **No reliable way** — `acli`'s transition-listing support is unconfirmed/unreliable | **Yes** — `twg jira workitem transitions query` is documented specifically for this. twg's one clear win over acli. |
| **Auth for a script (your own Jira access)** | Token-based, non-interactive: `acli jira auth login --site/--email/--token`, plus a working `auth status` check | **Browser-only OAuth for a normal developer.** The only headless path (`TWG_ADMIN_TOKEN` / `twg admin auth login`) is **org-admin-scoped**, not for personal access. No clean "am I signed in" check either. |
| **Setup for a solo developer** | Sign into your own Jira Cloud site directly | Unconfirmed either way whether org-admin setup is mandatory first — evidence doesn't clearly rule it out or confirm it's self-serve |
| **Install** | Per-platform packages | `curl -fsSL --retry 2 https://teamwork-graph.atlassian.com/cli/install \| bash` (macOS/Linux) or a PowerShell script (Windows) — confirmed |

## Decision

**Stay on `acli` for now.** twg is clearly where Atlassian is headed, and has one real advantage
(transition discovery solves an actual `acli` gap), but two things currently block it for a
script-driven skill:

1. **No usable non-interactive auth for a developer's own Jira access.** `twg login` is browser-only
   OAuth; the only headless path is org-admin-scoped. A skill needs to check "signed in or not" and
   prompt a login without hanging on a browser flow it can't drive — `acli` supports this, twg does
   not (yet).
2. **An open, unresolved stability bug** on `workitem update --comment` (memory growth to 13GB+).

## Revisit when

- twg documents a usable non-interactive/token-based auth path for ordinary developer accounts (not
  just org-admin), and a matching `auth status`-style check.
- The `update --comment` memory bug is fixed.
- Confirm whether `workitem get --detail` can return comments/attachments/parent/epic inline (today
  it looks like separate commands are needed for at least attachments and links), and whether
  org-level TWG setup is actually mandatory or a solo developer can self-serve against their own
  site.

If/when switched, only `providers/jira.py` changes — `get-ticket`'s `TicketProvider` interface,
`create-ticket`, `update-ticket` and everything that calls them stay the same.
