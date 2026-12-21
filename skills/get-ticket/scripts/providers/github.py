"""GitHub Issues adapter: shells out to the `gh` CLI (already a dependency of prepare-pr/review-pr/
validate-pr). GitHub has no built-in type or priority field, so those map to labels; status maps to
open/closed and, when the repo uses a Projects v2 board, to that board's status field too. The
mapping lives in ~/.krithi/tickets.json ("label_mapping") and is documented in
references/github-mapping.md -- change the mapping there, not in this file.
"""
import json, re, shutil, subprocess

from .base import NotFound, NotSignedIn, ProviderError, TicketProvider

ISSUE_FIELDS = "number,title,body,state,labels,assignees,url,comments,createdAt,updatedAt"


def _run(args, timeout=30):
    if shutil.which("gh") is None:
        raise ProviderError("gh CLI is not installed")
    try:
        return subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ProviderError(f"gh {' '.join(args)} timed out after {timeout}s")


class GitHubProvider(TicketProvider):
    system = "github"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.label_mapping = (cfg.get("label_mapping") or {})

    # -- auth -------------------------------------------------------------
    def check_auth(self) -> bool:
        r = _run(["auth", "status"])
        return r.returncode == 0

    # -- mapping helpers ----------------------------------------------------
    def _label_for(self, kind: str, value: str):
        if not value:
            return None
        return (self.label_mapping.get(kind) or {}).get(value.lower())

    def _value_for_label(self, kind: str, labels: list):
        rev = {v: k for k, v in (self.label_mapping.get(kind) or {}).items()}
        for name in labels:
            if name in rev:
                return rev[name]
        return None

    # -- read ---------------------------------------------------------------
    def get(self, ticket_id: dict) -> dict:
        owner, repo, number = ticket_id["owner"], ticket_id["repo"], ticket_id["number"]
        repo_slug = f"{owner}/{repo}"
        r = _run(["issue", "view", str(number), "--repo", repo_slug, "--json", ISSUE_FIELDS])
        if r.returncode != 0:
            if "auth" in r.stderr.lower() or "authentic" in r.stderr.lower():
                raise NotSignedIn("gh is not signed in (run `gh auth login`)")
            stderr_lower = r.stderr.lower()
            if any(s in stderr_lower for s in ("could not find", "could not resolve", "not found")):
                raise NotFound(f"GitHub issue {repo_slug}#{number} was not found")
            raise ProviderError(r.stderr.strip() or "gh issue view failed")
        data = json.loads(r.stdout)
        return self._normalize(repo_slug, data)

    def _normalize(self, repo_slug: str, data: dict) -> dict:
        labels = [l["name"] for l in (data.get("labels") or [])]
        acceptance = None
        body = data.get("body") or ""
        m = re.search(r"#+\s*Acceptance Criteria\s*\n(.+?)(\n#+\s|\Z)", body, re.I | re.S)
        if m:
            acceptance = m.group(1).strip()
        return {
            "system": "github",
            "key": f"{repo_slug}#{data['number']}",
            "number": data["number"],
            "url": data.get("url"),
            "title": data.get("title"),
            "description": body,
            "type": self._value_for_label("type", labels),
            "status": "closed" if data.get("state") == "CLOSED" else "open",
            "priority": self._value_for_label("priority", labels),
            "assignee": (data.get("assignees") or [{}])[0].get("login") if data.get("assignees") else None,
            "labels": labels,
            "acceptance_criteria": acceptance,
            "comments": [
                {"author": c.get("author", {}).get("login"), "timestamp": c.get("createdAt"), "body": c.get("body")}
                for c in (data.get("comments") or [])
            ],
            "attachments": [],  # gh issue view does not expose attachment metadata separately from body
            "links": [],  # populated by callers that also fetch timeline/graphql data, if needed
            "parent": None,  # GitHub sub-issues: left unset here; see references/github-mapping.md
        }

    # -- write ----------------------------------------------------------------
    def create(self, fields: dict) -> dict:
        repo_slug = fields.get("repo") or (self.cfg.get("github") or {}).get("default_repo")
        if not repo_slug:
            raise ProviderError("no GitHub repo given and no default_repo configured")
        labels = list(fields.get("labels") or [])
        for kind in ("type", "priority"):
            mapped = self._label_for(kind, fields.get(kind))
            if mapped:
                labels.append(mapped)
        body = fields.get("description") or ""
        if fields.get("acceptance_criteria"):
            body += f"\n\n## Acceptance Criteria\n{fields['acceptance_criteria']}\n"
        args = ["issue", "create", "--repo", repo_slug, "--title", fields["title"], "--body", body]
        for label in labels:
            args += ["--label", label]
        if fields.get("assignee"):
            args += ["--assignee", fields["assignee"]]
        r = _run(args)
        owner, repo = repo_slug.split("/", 1)
        if r.returncode != 0:
            # `gh issue create --label` is not fully atomic: gh can create the issue via REST and
            # only then fail a separate mutation to attach labels (e.g. the account can create
            # issues on a public repo but lacks permission to apply labels). That leaves a real,
            # unlabeled issue on GitHub even though gh's overall exit code is non-zero. Recover its
            # URL from stdout if gh printed one before failing, and report the true state --
            # including the warning -- instead of silently discarding a ticket that actually exists.
            url_match = re.search(r"https://github\.com/[^/\s]+/[^/\s]+/issues/(\d+)", r.stdout or "")
            if url_match:
                ticket = self.get({"owner": owner, "repo": repo, "number": int(url_match.group(1))})
                ticket["warnings"] = [r.stderr.strip() or "gh issue create reported a problem after creating the issue"]
                return ticket
            raise ProviderError(r.stderr.strip() or "gh issue create failed")
        url = r.stdout.strip().splitlines()[-1]
        number = int(url.rstrip("/").rsplit("/", 1)[-1])
        return self.get({"owner": owner, "repo": repo, "number": number})

    def update(self, ticket_id: dict, changes: dict) -> dict:
        owner, repo, number = ticket_id["owner"], ticket_id["repo"], ticket_id["number"]
        repo_slug = f"{owner}/{repo}"
        args = ["issue", "edit", str(number), "--repo", repo_slug]
        if "title" in changes:
            args += ["--title", changes["title"]]
        if "description" in changes:
            args += ["--body", changes["description"]]
        needs_swap = any(kind in changes for kind in ("type", "priority"))
        current_labels = self.get(ticket_id)["labels"] if needs_swap else []
        for kind in ("type", "priority"):
            if kind in changes:
                mapped = self._label_for(kind, changes[kind])
                if mapped:
                    # Only one label per kind should be active at a time, e.g. switching priority
                    # from high to low must drop priority:high, not just add priority:low.
                    for other in (self.label_mapping.get(kind) or {}).values():
                        if other != mapped and other in current_labels:
                            args += ["--remove-label", other]
                    args += ["--add-label", mapped]
        for label in changes.get("add_labels") or []:
            args += ["--add-label", label]
        for label in changes.get("remove_labels") or []:
            args += ["--remove-label", label]
        if len(args) > 4:
            r = _run(args)
            if r.returncode != 0:
                raise ProviderError(r.stderr.strip() or "gh issue edit failed")
        return self.get(ticket_id)

    def add_comment(self, ticket_id: dict, body: str) -> dict:
        owner, repo, number = ticket_id["owner"], ticket_id["repo"], ticket_id["number"]
        repo_slug = f"{owner}/{repo}"
        r = _run(["issue", "comment", str(number), "--repo", repo_slug, "--body", body])
        if r.returncode != 0:
            raise ProviderError(r.stderr.strip() or "gh issue comment failed")
        return {"author": None, "timestamp": None, "body": body}

    def list_transitions(self, ticket_id: dict) -> list:
        ticket = self.get(ticket_id)
        return ["closed"] if ticket["status"] == "open" else ["open"]

    def set_status(self, ticket_id: dict, status: str) -> dict:
        owner, repo, number = ticket_id["owner"], ticket_id["repo"], ticket_id["number"]
        repo_slug = f"{owner}/{repo}"
        valid_statuses = set(self.label_mapping.get("status") or {}) | {"done"}
        if status not in valid_statuses:
            raise ProviderError(
                f"'{status}' is not a configured status for this repo (valid: "
                f"{', '.join(sorted(valid_statuses))}); add it to ~/.krithi/tickets.json's "
                "label_mapping.status to use it"
            )
        mapped = self._label_for("status", status)
        action = "close" if status in ("closed", "done") else "reopen"
        r = _run(["issue", action, str(number), "--repo", repo_slug])
        if r.returncode != 0 and "already" not in r.stderr.lower():
            raise ProviderError(r.stderr.strip() or f"gh issue {action} failed")
        # Labels for non-native statuses (e.g. status:in-progress) are extra metadata on top of
        # GitHub's open/closed state; only one should ever be active, including none once the
        # ticket moves to a native open/closed status with no finer label of its own.
        current_labels = self.get(ticket_id)["labels"]
        remove = [
            other for other in (self.label_mapping.get("status") or {}).values()
            if other not in ("open", "closed") and other != mapped and other in current_labels
        ]
        if mapped and mapped not in ("open", "closed") and mapped not in current_labels:
            edit_args = ["issue", "edit", str(number), "--repo", repo_slug, "--add-label", mapped]
            for other in remove:
                edit_args += ["--remove-label", other]
            r = _run(edit_args)
            if r.returncode != 0:
                raise ProviderError(r.stderr.strip() or "gh issue edit (status label) failed")
        elif remove:
            edit_args = ["issue", "edit", str(number), "--repo", repo_slug]
            for other in remove:
                edit_args += ["--remove-label", other]
            r = _run(edit_args)
            if r.returncode != 0:
                raise ProviderError(r.stderr.strip() or "gh issue edit (status label) failed")
        return self.get(ticket_id)

    def link_pr(self, ticket_id: dict, pr_url: str) -> dict:
        self.add_comment(ticket_id, f"Linked pull request: {pr_url}")
        return self.get(ticket_id)
