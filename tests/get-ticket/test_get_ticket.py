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

if problems:
    print(f"FAILED ({len(problems)}):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
