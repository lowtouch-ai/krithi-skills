#!/usr/bin/env python3
"""Smoke test for get-ticket's pure-Python parts: reference detection, label mapping and
normalization. Does not shell out to acli/gh; feeds canned Jira/GitHub JSON (tests/fixtures/) into
the adapters' own _normalize() so it runs anywhere without a sandbox tracker or network access.
Run: python3 tests/get-ticket/test_get_ticket.py
"""
import json, sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "skills/get-ticket/scripts"))
import config as config_mod
from providers.github import GitHubProvider
from providers.jira import JiraProvider

problems = []


def expect(cond, msg):
    if not cond:
        problems.append(msg)


DEFAULT_CFG = {"jira": {"default_project": "ABC"}, "github": {"default_repo": "acme/widgets"},
               "label_mapping": config_mod.DEFAULT_LABEL_MAPPING}

# -- reference detection --------------------------------------------------------------------
expect(config_mod.detect("ABC-123", DEFAULT_CFG) == ("jira", "ABC-123"), "plain Jira key")
expect(config_mod.detect("https://acme.atlassian.net/browse/ABC-9", DEFAULT_CFG) == ("jira", "ABC-9"),
       "Jira browse URL")
expect(config_mod.detect("#42", DEFAULT_CFG) == ("github", {"owner": "acme", "repo": "widgets", "number": 42}),
       "bare #number uses default_repo")
expect(config_mod.detect("acme/other#7", DEFAULT_CFG) == ("github", {"owner": "acme", "repo": "other", "number": 7}),
       "owner/repo#number")
expect(config_mod.detect("https://github.com/acme/widgets/issues/5", DEFAULT_CFG) ==
       ("github", {"owner": "acme", "repo": "widgets", "number": 5}), "github issue URL")
expect(config_mod.detect("9", DEFAULT_CFG) == ("github", {"owner": "acme", "repo": "widgets", "number": 9}),
       "bare number resolves against default_repo (Jira refs always carry a project prefix)")
expect(config_mod.detect("9", {"jira": {}, "github": {}, "label_mapping": {}}) == (None, None),
       "bare number with no default repo configured is ambiguous")

# -- GitHub normalization -------------------------------------------------------------------
gh_fixture = json.loads((root / "tests/fixtures/github_issue.json").read_text())
gh = GitHubProvider(DEFAULT_CFG)._normalize("acme/widgets", gh_fixture)
expect(gh["system"] == "github" and gh["key"] == "acme/widgets#42", "github key/system")
expect(gh["type"] == "bug", "github type read back from type:bug label")
expect(gh["priority"] == "high", "github priority read back from priority:high label")
expect(gh["status"] == "open", "github open state")
expect(gh["assignee"] == "octocat", "github assignee")
expect(gh["acceptance_criteria"] == "Total includes every line item, discounts included.",
       "github acceptance criteria parsed from body heading")
expect(len(gh["comments"]) == 1 and gh["comments"][0]["author"] == "octocat", "github comments")

# -- Jira normalization ---------------------------------------------------------------------
jira_fixture = json.loads((root / "tests/fixtures/jira_issue.json").read_text())
jira = JiraProvider({"jira": {}})._normalize(jira_fixture)
expect(jira["system"] == "jira" and jira["key"] == "ABC-123", "jira key/system")
expect(jira["type"] == "bug", "jira type")
expect(jira["status"] == "in-progress", "jira status lower-kebab")
expect(jira["priority"] == "high", "jira priority")
expect(jira["assignee"] == "Jane Doe", "jira assignee")
expect(jira["parent"] == {"key": "ABC-100", "title": "Billing epic"}, "jira parent/epic")
expect(jira["description"] == "Discounts are dropped from the total.", "jira description converted from ADF to plain text")
expect(len(jira["comments"]) == 1 and jira["comments"][0]["body"] == "Reproduced on staging.",
       "jira comment body converted from ADF to plain text")
expect(len(jira["attachments"]) == 1 and jira["attachments"][0]["name"] == "screenshot.png", "jira attachments")
expect(jira["url"] == "https://acme.atlassian.net/browse/ABC-123",
       "jira url falls back to the self-link's host when no site_url is configured")

jira_with_site = JiraProvider({"jira": {"site_url": "https://real-site.atlassian.net"}})._normalize(jira_fixture)
expect(jira_with_site["url"] == "https://real-site.atlassian.net/browse/ABC-123",
       "jira url prefers the configured site_url over the internal REST API host in data['self']")
expect(len(jira["links"]) == 1 and jira["links"][0]["key"] == "ABC-100", "jira links")
expect(jira["url"] == "https://acme.atlassian.net/browse/ABC-123", "jira browse url built from self")

# -- JiraProvider.update() with only an unsupported field (priority) must skip acli's `edit`
# entirely -- found live: a bare `edit --key K --yes` call with no real field flag is rejected by
# acli, and must not be attempted when nothing else in `changes` is actually editable.
import providers.jira as jira_mod


class _FakeViewResult:
    returncode = 0
    stderr = ""

    def __init__(self, data):
        self.stdout = json.dumps(data)


_edit_calls = []


def _fake_run(args, **kw):
    if "edit" in args:
        _edit_calls.append(args)
        raise AssertionError("acli jira workitem edit must not be called for a priority-only change")
    return _FakeViewResult({"key": "KAN-4", "fields": {"summary": "X", "priority": {"name": "Medium"}}})


_orig_run = jira_mod._run
jira_mod._run = _fake_run
try:
    priority_only_result = jira_mod.JiraProvider({"jira": {}}).update("KAN-4", {"priority": "low"})
finally:
    jira_mod._run = _orig_run

expect(_edit_calls == [], "no acli edit call attempted for a priority-only (unsupported) change")
expect(priority_only_result.get("warnings") ==
       ["priority 'low' was requested but acli's edit command has no way to set it; the ticket's priority was not changed"],
       "priority-only update() still reports a warning")

# -- acli's exit code is not reliable: a rejected transition printed a "✗ Failure: ..." message
# but exited 0 -- found live. _failed() must catch this regardless of which stream it's on.
class _R:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


expect(jira_mod._failed(_R(0, stderr="✗ Failure: KAN-4 can't be transitioned: No allowed transitions found for given status")) is True,
       "_failed treats a '✗ Failure' message on stderr as a failure even with exit code 0")
expect(jira_mod._failed(_R(0, stdout="✗ Failure: can't be transitioned")) is True,
       "_failed also catches the '✗' marker on stdout")
expect(jira_mod._failed(_R(0, stdout='{"key": "KAN-5"}')) is False,
       "_failed does not misfire on a clean successful JSON response")
expect(jira_mod._failed(_R(1, stderr="some other error")) is True,
       "_failed still catches an ordinary non-zero exit with no '✗' marker")

# -- set_status() must convert our normalized lower-kebab status back to Jira's real display
# name before calling acli -- found live: "in-progress" was rejected, "In Progress" worked.
_status_calls = []


class _StatusViewResult:
    returncode = 0
    stdout = '{"key": "KAN-4", "fields": {"summary": "X"}}'
    stderr = ""


def _fake_run_status(args, **kw):
    _status_calls.append(args)
    return _StatusViewResult()


_orig_run2 = jira_mod._run
jira_mod._run = _fake_run_status
try:
    jira_mod.JiraProvider({"jira": {}}).set_status("KAN-4", "in-progress")
finally:
    jira_mod._run = _orig_run2

status_idx = _status_calls[0].index("--status") + 1
expect(_status_calls[0][status_idx] == "In Progress",
       "set_status converts normalized 'in-progress' to acli's expected 'In Progress'")

# -- create() must retry a sub-task with the classic "Sub-task" spelling when the team-managed
# "Subtask" spelling is rejected, and _normalize() must canonicalize either spelling back to our
# schema's "sub-task" -- found live: KAN (team-managed) only accepts "Subtask", not "Sub-task".
class _FailSubtask:
    returncode = 1
    stdout = ""
    stderr = "✗ Error: Please provide valid issue type . Allowed issue types for project are : Epic, Sub-task, Task"


class _CreateOk:
    returncode = 0
    stderr = ""
    stdout = json.dumps({"key": "KAN-6"})


class _ViewSubtask:
    returncode = 0
    stderr = ""
    stdout = json.dumps({"key": "KAN-6", "fields": {"summary": "X", "issuetype": {"name": "Sub-task"}}})


_type_calls = []


def _fake_run_subtask(args, **kw):
    if "--type" in args:
        type_sent = args[args.index("--type") + 1]
        _type_calls.append(type_sent)
        return _FailSubtask() if type_sent == "Subtask" else _CreateOk()
    return _ViewSubtask()


_orig_run3 = jira_mod._run
jira_mod._run = _fake_run_subtask
try:
    subtask_result = jira_mod.JiraProvider({"jira": {"default_project": "ABC"}}).create(
        {"title": "X", "type": "sub-task", "project": "ABC", "parent": "ABC-1"})
finally:
    jira_mod._run = _orig_run3

expect(_type_calls == ["Subtask", "Sub-task"],
       "create() tries the team-managed 'Subtask' spelling first, retries with 'Sub-task' on a matching error")
expect(subtask_result.get("type") == "sub-task",
       "_normalize() canonicalizes the classic 'Sub-task' spelling back to the schema's 'sub-task'")

if problems:
    print(f"FAILED ({len(problems)}):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
