"""Non-secret settings for the ticket skills: ~/.krithi/tickets.json ($KRITHI_HOME override, same
convention as every other krithi-skills skill). Holds the Jira site URL, default Jira project,
default GitHub repo and the GitHub label mapping. Never holds tokens -- acli and gh each keep
their own signed-in session; this file only tells the adapters which site/repo/labels to use.
"""
import json, os, re
from pathlib import Path

DEFAULT_LABEL_MAPPING = {
    "type": {"story": "type:story", "task": "type:task", "bug": "type:bug", "sub-task": "type:subtask"},
    "priority": {"high": "priority:high", "medium": "priority:medium", "low": "priority:low"},
    "status": {"open": "open", "in-progress": "status:in-progress", "closed": "closed"},
}

JIRA_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-[0-9]+\b")
JIRA_URL = re.compile(r"https?://[^/\s]+\.atlassian\.net/browse/([A-Z][A-Z0-9]+-[0-9]+)", re.I)
GITHUB_URL = re.compile(r"https?://github\.com/([^/\s]+)/([^/\s]+)/issues/([0-9]+)", re.I)
GITHUB_OWNER_REPO_HASH = re.compile(r"\b([\w.-]+)/([\w.-]+)#([0-9]+)\b")
GITHUB_HASH = re.compile(r"(?<!\w)#([0-9]+)\b")


def krithi_home() -> Path:
    return Path(os.environ.get("KRITHI_HOME") or Path.home() / ".krithi")


def config_path() -> Path:
    return krithi_home() / "tickets.json"


def load(base: Path = None) -> dict:
    path = (base or config_path())
    if not path.is_file():
        return {"jira": {}, "github": {}, "servicenow": {}, "label_mapping": DEFAULT_LABEL_MAPPING}
    cfg = json.loads(path.read_text())
    cfg.setdefault("jira", {})
    cfg.setdefault("github", {})
    cfg.setdefault("servicenow", {})
    cfg.setdefault("label_mapping", DEFAULT_LABEL_MAPPING)
    return cfg


def save(cfg: dict, base: Path = None) -> Path:
    path = (base or config_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2) + "\n")
    return path


def detect(ref: str, cfg: dict = None):
    """Work out which system a ticket reference belongs to.

    Returns (system, native_id) where native_id is what the adapter's get() expects: a Jira key
    ("ABC-123") or a dict {"owner", "repo", "number"} for GitHub. Returns (None, None) when the
    reference is ambiguous (a bare number, or an unqualified word) and no config default applies --
    the caller must then ask the user which system and project/repo to use.
    """
    ref = ref.strip()
    cfg = cfg if cfg is not None else load()

    m = JIRA_URL.search(ref)
    if m:
        return "jira", m.group(1)
    m = JIRA_KEY.fullmatch(ref) or JIRA_KEY.search(ref)
    if m:
        return "jira", m.group(0)

    m = GITHUB_URL.search(ref)
    if m:
        return "github", {"owner": m.group(1), "repo": m.group(2), "number": int(m.group(3))}
    m = GITHUB_OWNER_REPO_HASH.search(ref)
    if m:
        return "github", {"owner": m.group(1), "repo": m.group(2), "number": int(m.group(3))}
    m = GITHUB_HASH.search(ref)
    if m:
        default_repo = (cfg.get("github") or {}).get("default_repo")
        if default_repo and "/" in default_repo:
            owner, repo = default_repo.split("/", 1)
            return "github", {"owner": owner, "repo": repo, "number": int(m.group(1))}
        return None, None

    # A bare number has no system marker of its own: Jira references are always "PROJECT-123", so a
    # bare number can only mean a GitHub issue number, resolved against the configured default repo.
    if ref.isdigit():
        default_repo = (cfg.get("github") or {}).get("default_repo")
        if default_repo and "/" in default_repo:
            owner, repo = default_repo.split("/", 1)
            return "github", {"owner": owner, "repo": repo, "number": int(ref)}
        return None, None
    return None, None
