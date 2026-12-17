# Adding ServiceNow later

The three ticket skills were built behind a provider interface (`scripts/providers/base.py`)
specifically so ServiceNow is "just an adapter", not a redesign. To add it:

1. Write `scripts/providers/servicenow.py` with a `ServiceNowProvider(TicketProvider)` implementing
   `get`, `create`, `update`, `add_comment`, `list_transitions`, `set_status`, `link_pr` -- same
   contract as `jira.py`/`github.py`, returning the same normalized schema (`schema.md`).
   ServiceNow's REST Table API (`/api/now/table/incident` etc.) is the natural fit; there is no
   equivalent of `acli`/`gh` to shell out to, so this adapter will likely call the REST API directly
   with `requests` or `urllib` (check whether the repo's stdlib-only convention needs an exception
   here, the way `video-editor` has its own `requirements.txt`) and an auth mechanism the user signs
   into out of band (OAuth or a scoped API credential stored by ServiceNow's own CLI/session, never
   by this skill).
2. Add a `"servicenow"` branch to `config.detect()` (e.g. a ticket number format or an instance URL
   pattern like `https://<instance>.service-now.com/...`) and a `servicenow` key to
   `~/.krithi/tickets.json` (instance URL, default assignment group -- no secrets).
3. Register it in `get_ticket.py`'s `provider_for()` and in `auth_check.py`'s check list.
4. Add the field mapping it needs (ServiceNow has native priority/urgency/impact fields, so it needs
   less label-mapping than GitHub does) to `references/` as its own doc, parallel to
   `github-mapping.md`.

Nothing in `create-ticket` or `update-ticket` needs to change: they only call the `TicketProvider`
interface, never a system-specific one.
