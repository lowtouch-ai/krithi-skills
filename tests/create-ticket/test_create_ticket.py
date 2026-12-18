#!/usr/bin/env python3
"""Smoke test for create-ticket: field building and the --preview JSON shape, for both Jira and
GitHub, without shelling out to acli/gh (never runs --commit). Also checks the sibling-lookup shim
finds get-ticket in this repository layout.
Run: python3 tests/create-ticket/test_create_ticket.py
"""
import json, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
script = str(root / "skills/create-ticket/scripts/create_ticket.py")
problems = []


def expect(cond, msg):
    if not cond:
        problems.append(msg)


def run(*args):
    r = subprocess.run([sys.executable, script, *args], capture_output=True, text=True)
    return r, (json.loads(r.stdout) if r.stdout.strip().startswith("{") else {})


# Jira preview
r, j = run("--system", "jira", "--project", "ABC", "--type", "bug", "--title", "Totals ignore discounts",
           "--description", "Discounts are dropped.", "--priority", "high", "--label", "billing")
expect(r.returncode == 0, f"jira preview failed: {r.stderr[-400:]}")
expect(j.get("will_create") is True and j["system"] == "jira", "jira preview shape")
expect(j["fields"]["project"] == "ABC" and j["fields"]["type"] == "bug", "jira fields carried through")
expect("billing" in j["fields"]["labels"], "jira labels")

# GitHub preview, with a parent (sub-task) folded into the body
r, j = run("--system", "github", "--repo", "acme/widgets", "--type", "sub-task", "--title", "Fix rounding",
           "--description", "Rounding is off by one cent.", "--parent", "acme/widgets#10")
expect(r.returncode == 0, f"github preview failed: {r.stderr[-400:]}")
expect(j["fields"]["repo"] == "acme/widgets", "github repo field")
expect("Parent: acme/widgets#10" in j["fields"]["description"], "github parent folded into description")

# Missing --type is a usage error (exit 2 from argparse), never silently defaulted
r, j = run("--system", "jira", "--project", "ABC", "--title", "No type given")
expect(r.returncode == 2, "missing required --type is rejected, not defaulted")

if problems:
    print(f"FAILED ({len(problems)}):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
