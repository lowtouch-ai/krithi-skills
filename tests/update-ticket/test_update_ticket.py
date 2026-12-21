#!/usr/bin/env python3
"""Smoke test for update-ticket's pure-Python diff logic (parse_sets/diff) and the sibling-lookup
shim, without shelling out to acli/gh (fetching a real "before" ticket needs a live, signed-in CLI,
which update_ticket.py's --preview does on purpose -- see references/update-rules.md -- so this test
exercises the diff functions directly instead of running the script end to end).
Run: python3 tests/update-ticket/test_update_ticket.py
"""
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "skills/update-ticket/scripts"))
from update_ticket import apply_changes, diff, parse_sets

problems = []


def expect(cond, msg):
    if not cond:
        problems.append(msg)


before = {"key": "ABC-123", "title": "Old title", "priority": "low", "status": "open", "labels": ["billing"]}

changes = parse_sets(["title=New title", "priority=high", "labels=a,b,c"])
expect(changes == {"title": "New title", "priority": "high", "labels": ["a", "b", "c"]},
       "parse_sets splits key=value pairs and comma-lists for labels")

d = diff(before, changes)
expect(set(d.keys()) == {"title", "priority", "labels"}, "diff reports every changed field")
expect(d["title"] == {"before": "Old title", "after": "New title"}, "diff before/after shape")

unchanged = diff(before, {"title": "Old title"})
expect(unchanged == {}, "diff omits fields that did not actually change")

# apply_changes must surface a warning from update()/set_status() even when no --link-pr is
# given -- a prior version's final "else: after = provider.get(...)" branch silently discarded it
# (found live: a Jira priority change's warning never reached the printed output)
class FakeProvider:
    def __init__(self):
        self.calls = []

    def update(self, native_id, changes):
        self.calls.append(("update", changes))
        return {"key": "KAN-4", "priority": "medium", "warnings": ["priority 'high' was requested but could not be set"]}

    def add_comment(self, native_id, body):
        self.calls.append(("comment", body))
        return {"author": None, "timestamp": None, "body": body}

    def set_status(self, native_id, status):
        self.calls.append(("status", status))
        return {"key": "KAN-4", "status": status}

    def link_pr(self, native_id, url):
        self.calls.append(("link_pr", url))
        return {"key": "KAN-4"}

    def get(self, native_id):
        return {"key": "KAN-4", "priority": "medium", "status": "to-do"}


fake = FakeProvider()
result = apply_changes(fake, "KAN-4", before={"status": "to-do"}, changes={"priority": "high"},
                        comment="a comment", status=None, link_pr=None)
expect(result.get("warnings") == ["priority 'high' was requested but could not be set"],
       "apply_changes surfaces update()'s warnings even when no --link-pr is given")
expect(("comment", "a comment") in fake.calls, "apply_changes still posts the comment")
expect(result["status"] == "to-do", "apply_changes returns the freshly-fetched final state")

# the sibling-lookup shim must find get-ticket in this repository layout
sys.path.insert(0, str(root / "skills/update-ticket/scripts"))
from _base import get_ticket_scripts
expect((get_ticket_scripts() / "get_ticket.py").is_file(), "sibling lookup finds get-ticket's scripts")

if problems:
    print(f"FAILED ({len(problems)}):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
