"""Jira Cloud adapter: shells out to Atlassian's official CLI, `acli` (jira-auth-login,
jira-workitem-view/create/edit/comment-create/transition -- see
https://developer.atlassian.com/cloud/acli/reference/commands/). Confirmed live against a real
Jira Cloud sandbox site (December 2026): view, create, edit (title/description/labels), comment
create and transition all work as coded below.

Known gap: acli has no --priority flag on either `create` or `edit` (confirmed against the
official command reference, not just assumed) -- there is currently no way to set a ticket's
priority through this adapter. A requested priority is never silently dropped or falsely claimed
as applied; create()/update() add a "warnings" entry to the returned ticket instead. Closing this
gap means using acli's --generate-json/--from-json JSON-editing workflow, which needs testing
against a real acli version to confirm its exact output shape before relying on it.

acli has no command to attach an external (non-Jira) URL to an issue, so link_pr() falls back to
a formatted comment, same as the GitHub adapter does for anything it can't do natively.

acli also has no reliable, documented way to list an issue's valid transitions -- confirmed live:
`workitem transition list` is not a real subcommand at all (it errors on a missing --status flag,
not on anything about listing). list_transitions() always returns []; set_status() just attempts
the named transition and surfaces acli's own error if the status name is not valid for this issue.

acli's exit code cannot be trusted for failure detection: found live, a rejected transition printed
"✗ Failure: ..." but still exited 0. Every command this adapter runs is checked with _failed(),
which also treats acli's own "✗"-prefixed error/failure messages as a failure regardless of exit
code -- see _failed()'s docstring.
"""
import json, re, shutil, subprocess

from .base import NotFound, NotSignedIn, ProviderError, TicketProvider


def _adf_to_text(node) -> str:
    """Flatten an Atlassian Document Format value to plain text.

    Jira's REST API (what acli's --fields '*all' --json exposes) returns rich-text fields
    (description, comment bodies) as ADF -- a nested doc/paragraph/text JSON tree, never a plain
    string. Found live: without this, the normalized schema's "description"/comment "body" (which
    are documented as plain strings) held the raw ADF object instead.
    """
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(_adf_to_text(n) for n in node)
    if not isinstance(node, dict):
        return ""
    node_type = node.get("type")
    if node_type == "text":
        return node.get("text", "")
    if node_type == "status":
        return (node.get("attrs") or {}).get("text", "")
    if node_type == "mention":
        return (node.get("attrs") or {}).get("text", "")
    if node_type == "hardBreak":
        return "\n"
    inner = _adf_to_text(node.get("content"))
    if node_type in ("paragraph", "heading", "listItem", "codeBlock", "blockquote", "tableRow"):
        return inner + "\n"
    return inner


def _run(args, timeout=30, input_text=None):
    if shutil.which("acli") is None:
        raise ProviderError("acli is not installed")
    try:
        return subprocess.run(["acli", *args], capture_output=True, text=True, timeout=timeout, input=input_text)
    except subprocess.TimeoutExpired:
        raise ProviderError(f"acli {' '.join(args)} timed out after {timeout}s")


def _failed(r) -> bool:
    """acli's own exit code is not reliable: found live, a rejected transition
    ("Failure: KAN-4 can't be transitioned: No allowed transitions found for given status") still
    exited 0. acli's own error/failure messages are consistently prefixed with the "✗" glyph
    (seen on both "✗ Failure:" and "✗ Error:"), so treat that as failure too, on top of a
    non-zero exit code, across every command this adapter runs."""
    combined = (r.stdout or "") + (r.stderr or "")
    return r.returncode != 0 or "✗" in combined


def _error_text(r) -> str:
    return (r.stderr or "").strip() or (r.stdout or "").strip()


class JiraProvider(TicketProvider):
    system = "jira"

    def __init__(self, cfg: dict):
        self.cfg = cfg

    # -- auth -----------------------------------------------------------------
    def check_auth(self) -> bool:
        r = _run(["jira", "auth", "status"])
        return not _failed(r)

    @staticmethod
    def _auth_error(r) -> bool:
        text = ((r.stdout or "") + (r.stderr or "")).lower()
        return "not logged in" in text or "auth" in text and "login" in text

    # -- read -------------------------------------------------------------------
    def get(self, ticket_id: str) -> dict:
        r = _run(["jira", "workitem", "view", ticket_id, "--fields", "*all", "--json"])
        if _failed(r):
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            text = _error_text(r)
            if "not found" in text.lower() or "does not exist" in text.lower():
                raise NotFound(f"Jira issue {ticket_id} was not found")
            raise ProviderError(text or "acli jira workitem view failed")
        try:
            data = json.loads(r.stdout)
        except json.JSONDecodeError as e:
            raise ProviderError(f"acli returned non-JSON output: {e}")
        return self._normalize(data)

    def _normalize(self, data: dict) -> dict:
        fields = data.get("fields", data)  # acli's JSON may nest under "fields" or be flat; handle both
        key = data.get("key") or fields.get("key")

        def field(*names, default=None):
            for name in names:
                if name in fields and fields[name] not in (None, ""):
                    return fields[name]
            return default

        status = field("status")
        status_name = status.get("name") if isinstance(status, dict) else status
        priority = field("priority")
        priority_name = priority.get("name") if isinstance(priority, dict) else priority
        assignee = field("assignee")
        assignee_name = assignee.get("displayName") if isinstance(assignee, dict) else assignee
        issuetype = field("issuetype", "issueType")
        type_name = issuetype.get("name") if isinstance(issuetype, dict) else issuetype
        parent = field("parent", "epic")
        parent_norm = None
        if isinstance(parent, dict):
            parent_norm = {"key": parent.get("key"), "title": (parent.get("fields") or {}).get("summary")}

        comments_raw = field("comment", "comments", default=[])
        if isinstance(comments_raw, dict):
            comments_raw = comments_raw.get("comments", [])
        comments = [
            {
                "author": (c.get("author") or {}).get("displayName"),
                "timestamp": c.get("created"),
                "body": _adf_to_text(c.get("body")).strip(),
            }
            for c in (comments_raw or [])
        ]

        attachments_raw = field("attachment", "attachments", default=[])
        attachments = [{"name": a.get("filename"), "url": a.get("content")} for a in (attachments_raw or [])]

        links_raw = field("issuelinks", default=[])
        links = []
        for l in (links_raw or []):
            other = l.get("outwardIssue") or l.get("inwardIssue") or {}
            relation = (l.get("type") or {}).get("name")
            links.append({"relation": relation, "key": other.get("key"), "title": (other.get("fields") or {}).get("summary")})

        # data["self"] is the internal REST API host (e.g. jira-prod-eu-...prod.atl-paas.net),
        # never the public *.atlassian.net site -- found live: it produced a browse link the user
        # can't actually open. Use the configured site_url instead; fall back to the self-link's
        # host only when no site_url is configured, so there's still something rather than nothing.
        site_url = (self.cfg.get("jira") or {}).get("site_url") or (data.get("self") or "").split("/rest/")[0]
        return {
            "system": "jira",
            "key": key,
            "url": f"{site_url}/browse/{key}" if site_url and key else None,
            "title": field("summary"),
            "description": _adf_to_text(field("description")).strip(),
            # Jira's built-in sub-task type is spelled "Subtask" in team-managed projects but
            # "Sub-task" in classic ones (found live); canonicalize both to our schema's
            # "sub-task" so callers never have to handle the project-template-dependent spelling.
            "type": ("sub-task" if type_name and type_name.lower() == "subtask" else type_name.lower()) if type_name else None,
            "status": status_name.lower().replace(" ", "-") if status_name else None,
            "priority": priority_name.lower() if priority_name else None,
            "assignee": assignee_name,
            "labels": field("labels", default=[]) or [],
            "acceptance_criteria": field("customfield_10010", "acceptance_criteria"),  # project-specific field id; verify per site
            "comments": comments,
            "attachments": attachments,
            "links": links,
            "parent": parent_norm,
        }

    # -- write ----------------------------------------------------------------
    def create(self, fields: dict) -> dict:
        project = fields.get("project") or (self.cfg.get("jira") or {}).get("default_project")
        if not project:
            raise ProviderError("no Jira project given and no default_project configured")
        type_map = {"story": "Story", "task": "Task", "bug": "Bug", "sub-task": "Subtask"}
        requested_type = fields.get("type", "task")
        # Jira's built-in sub-task type is spelled "Subtask" (no hyphen) in team-managed projects
        # -- the modern default, confirmed live against KAN -- but "Sub-task" (hyphenated) in
        # classic/company-managed projects. Try the team-managed spelling first and retry once
        # with the classic spelling only if acli specifically complains about the issue type
        # (never retry on an unrelated failure).
        type_candidates = [type_map.get(requested_type, "Task")]
        if requested_type == "sub-task":
            type_candidates.append("Sub-task")

        r = None
        for type_name in type_candidates:
            args = [
                "jira", "workitem", "create",
                "--project", project,
                "--type", type_name,
                "--summary", fields["title"],
                "--description", fields.get("description") or "",
                "--json",
            ]
            if fields.get("labels"):
                args += ["--label", ",".join(fields["labels"])]
            if fields.get("parent"):
                args += ["--parent", fields["parent"]]
            if fields.get("assignee"):
                args += ["--assignee", fields["assignee"]]
            r = _run(args)
            if not _failed(r) or "valid issue type" not in _error_text(r).lower():
                break

        if _failed(r):
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            raise ProviderError(_error_text(r) or "acli jira workitem create failed")
        created = json.loads(r.stdout)
        key = created.get("key") or created.get("issues", [{}])[0].get("key")
        # acli has no --priority flag on `create` at all (confirmed against the official command
        # reference); a requested priority is silently not applied yet. Flag it rather than pretend
        # it was set -- see update()'s docstring for the same gap and the plan to close it.
        ticket = self.get(key)
        if fields.get("priority") and ticket.get("priority") != fields["priority"]:
            ticket.setdefault("warnings", []).append(
                f"priority '{fields['priority']}' was requested but acli's create command has no way "
                "to set it; the ticket was created with the project's default priority instead"
            )
        return ticket

    def update(self, ticket_id: str, changes: dict) -> dict:
        """Edit changes="title","description","labels" via acli's `jira workitem edit` (not
        "update" -- found live: that subcommand doesn't exist). `edit`'s label flag is --labels
        (plural), unlike `create`'s --label (singular) -- confirmed against the official command
        reference for each. acli has no --priority flag on `edit` either; it would need the
        --generate-json/--from-json JSON-editing workflow, not yet implemented because its exact
        output format hasn't been verified against a real acli version. A requested priority change
        is reported as a warning, not silently dropped or falsely claimed.
        """
        args = ["jira", "workitem", "edit", "--key", ticket_id]
        has_field_change = False
        if "title" in changes:
            args += ["--summary", changes["title"]]
            has_field_change = True
        if "description" in changes:
            args += ["--description", changes["description"]]
            has_field_change = True
        if "labels" in changes:
            args += ["--labels", ",".join(changes["labels"])]
            has_field_change = True
        # acli's `edit` requires at least one real field flag and rejects a bare
        # `edit --key K --yes` call -- found live: a changes dict containing only an unsupported
        # field (e.g. priority alone) must skip the edit call entirely, not attempt a no-op one.
        if has_field_change:
            args += ["--yes"]
            r = _run(args)
            if _failed(r):
                if self._auth_error(r):
                    raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
                raise ProviderError(_error_text(r) or "acli jira workitem edit failed")
        ticket = self.get(ticket_id)
        if "priority" in changes and ticket.get("priority") != changes["priority"]:
            ticket.setdefault("warnings", []).append(
                f"priority '{changes['priority']}' was requested but acli's edit command has no way "
                "to set it; the ticket's priority was not changed"
            )
        return ticket

    def add_comment(self, ticket_id: str, body: str) -> dict:
        r = _run(["jira", "workitem", "comment", "create", "--key", ticket_id, "--body", body])
        if _failed(r):
            raise ProviderError(_error_text(r) or "acli jira workitem comment create failed")
        return {"author": None, "timestamp": None, "body": body}

    def list_transitions(self, ticket_id: str) -> list:
        # Found live: `workitem transition list` is not a real subcommand ("list" is read as a
        # stray argument, and acli then complains the required --status flag is missing) -- not
        # just unconfirmed, confirmed wrong. Always returns [] until a real way to list an issue's
        # valid transitions is found; set_status() doesn't depend on this.
        return []

    def set_status(self, ticket_id: str, status: str) -> dict:
        # get() normalizes Jira's real status name ("To Do", "In Progress") to lower-kebab
        # (to-do, in-progress) for reading, per the documented schema. acli's --status flag needs
        # the real display name back -- confirmed live: "in-progress" was rejected ("No allowed
        # transitions found"), "In Progress" worked. Only convert input that actually looks like
        # our own normalized form, so a caller that already passes a real display name (mixed
        # case, or one acli accepts as-is) isn't mangled.
        display_status = status
        if re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", status):
            display_status = status.replace("-", " ").title()
        r = _run(["jira", "workitem", "transition", "--key", ticket_id, "--status", display_status, "--yes"])
        if _failed(r):
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            raise ProviderError(_error_text(r) or f"acli could not transition {ticket_id} to '{display_status}'")
        return self.get(ticket_id)

    def link_pr(self, ticket_id: str, pr_url: str) -> dict:
        self.add_comment(ticket_id, f"Linked pull request: {pr_url}")
        return self.get(ticket_id)
