"""Jira Cloud adapter: shells out to Atlassian's official CLI, `acli` (jira-auth-login,
jira-workitem-view/create/update/comment/transition -- see
https://developer.atlassian.com/cloud/acli/reference/commands/).

acli has no command to attach an external (non-Jira) URL to an issue, so link_pr() falls back to
a formatted comment, same as the GitHub adapter does for anything it can't do natively.

acli also has no reliable, documented way to list an issue's valid transitions, so
list_transitions() best-effort tries `workitem transition list`; when that fails it returns an
empty list and set_status() just attempts the named transition and surfaces acli's own error if
the status name is not valid for this issue. Verify both of these against a real sandbox project
before relying on them (see references/schema.md's "verify before ship" note).
"""
import json, shutil, subprocess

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


class JiraProvider(TicketProvider):
    system = "jira"

    def __init__(self, cfg: dict):
        self.cfg = cfg

    # -- auth -----------------------------------------------------------------
    def check_auth(self) -> bool:
        r = _run(["jira", "auth", "status"])
        return r.returncode == 0

    @staticmethod
    def _auth_error(r) -> bool:
        text = (r.stderr or "").lower()
        return "not logged in" in text or "auth" in text and "login" in text

    # -- read -------------------------------------------------------------------
    def get(self, ticket_id: str) -> dict:
        r = _run(["jira", "workitem", "view", ticket_id, "--fields", "*all", "--json"])
        if r.returncode != 0:
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            if "not found" in (r.stderr or "").lower() or "does not exist" in (r.stderr or "").lower():
                raise NotFound(f"Jira issue {ticket_id} was not found")
            raise ProviderError(r.stderr.strip() or "acli jira workitem view failed")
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
            "type": type_name.lower() if type_name else None,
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
        type_map = {"story": "Story", "task": "Task", "bug": "Bug", "sub-task": "Sub-task"}
        args = [
            "jira", "workitem", "create",
            "--project", project,
            "--type", type_map.get(fields.get("type", "task"), "Task"),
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
        if r.returncode != 0:
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            raise ProviderError(r.stderr.strip() or "acli jira workitem create failed")
        created = json.loads(r.stdout)
        key = created.get("key") or created.get("issues", [{}])[0].get("key")
        ticket = self.get(key)
        if fields.get("priority"):
            try:
                self.update(key, {"priority": fields["priority"]})
                ticket = self.get(key)
            except ProviderError:
                pass  # priority at create time is unconfirmed in acli; best-effort via a follow-up update
        return ticket

    def update(self, ticket_id: str, changes: dict) -> dict:
        args = ["jira", "workitem", "update", "--key", ticket_id]
        if "title" in changes:
            args += ["--summary", changes["title"]]
        if "description" in changes:
            args += ["--description", changes["description"]]
        if "priority" in changes:
            args += ["--priority", changes["priority"]]
        if "labels" in changes:
            args += ["--label", ",".join(changes["labels"])]
        if len(args) > 4:
            r = _run(args)
            if r.returncode != 0:
                if self._auth_error(r):
                    raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
                raise ProviderError(r.stderr.strip() or "acli jira workitem update failed")
        return self.get(ticket_id)

    def add_comment(self, ticket_id: str, body: str) -> dict:
        r = _run(["jira", "workitem", "comment", "create", "--key", ticket_id, "--body", body])
        if r.returncode != 0:
            raise ProviderError(r.stderr.strip() or "acli jira workitem comment create failed")
        return {"author": None, "timestamp": None, "body": body}

    def list_transitions(self, ticket_id: str) -> list:
        r = _run(["jira", "workitem", "transition", "list", "--key", ticket_id, "--json"])
        if r.returncode != 0:
            return []  # acli's transition-listing support is unconfirmed; see module docstring
        try:
            data = json.loads(r.stdout)
        except json.JSONDecodeError:
            return []
        if isinstance(data, list):
            return [t.get("name") or t.get("to", {}).get("name") for t in data]
        return []

    def set_status(self, ticket_id: str, status: str) -> dict:
        r = _run(["jira", "workitem", "transition", "--key", ticket_id, "--status", status, "--yes"])
        if r.returncode != 0:
            if self._auth_error(r):
                raise NotSignedIn("acli is not signed in (run `acli jira auth login`)")
            raise ProviderError(r.stderr.strip() or f"acli could not transition {ticket_id} to '{status}'")
        return self.get(ticket_id)

    def link_pr(self, ticket_id: str, pr_url: str) -> dict:
        self.add_comment(ticket_id, f"Linked pull request: {pr_url}")
        return self.get(ticket_id)
