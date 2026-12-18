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
from update_ticket import diff, parse_sets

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
