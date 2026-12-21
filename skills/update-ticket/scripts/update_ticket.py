#!/usr/bin/env python3
"""Show a before/after diff for a ticket edit, a new comment, a status change or a linked PR, and
only on --commit apply it. All adapter logic comes from get-ticket (see _base.py).

Usage:
  python3 update_ticket.py <ref> --set title="New title" --set priority=high [--preview|--commit]
  python3 update_ticket.py <ref> --comment "text" [--preview|--commit]
  python3 update_ticket.py <ref> --status "in-progress" [--preview|--commit]
  python3 update_ticket.py <ref> --link-pr https://github.com/org/repo/pull/42 [--preview|--commit]

Any combination of --set/--comment/--status/--link-pr may be given in one call; each is applied in
that order under --commit. --preview (the default) only prints the before/after diff.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _base import load_get_ticket


def parse_sets(pairs) -> dict:
    changes = {}
    for p in pairs or []:
        if "=" not in p:
            sys.exit(f"--set expects key=value, got: {p}")
        k, v = p.split("=", 1)
        if k == "labels":
            v = [x.strip() for x in v.split(",") if x.strip()]
        changes[k] = v
    return changes


def diff(before: dict, changes: dict) -> dict:
    out = {}
    for k, new in changes.items():
        old = before.get(k)
        if old != new:
            out[k] = {"before": old, "after": new}
    return out


def apply_changes(provider, native_id, before: dict, changes: dict, comment: str, status: str, link_pr: str) -> dict:
    """Apply the requested writes and return the ticket's final state. Collects warnings from
    every write call (e.g. a Jira priority change acli can't apply) and always finishes with one
    fresh get() so the result reflects every change together -- an earlier version re-fetched only
    when link_pr was absent, silently discarding whatever warnings update()/set_status() had
    attached whenever only a field edit, comment or status change was requested.
    """
    warnings = []
    if changes:
        result = provider.update(native_id, changes)
        warnings += result.get("warnings") or []
    if comment:
        provider.add_comment(native_id, comment)
    if status and status != before.get("status"):
        result = provider.set_status(native_id, status)
        warnings += result.get("warnings") or []
    if link_pr:
        result = provider.link_pr(native_id, link_pr)
        warnings += result.get("warnings") or []
    after = provider.get(native_id)
    if warnings:
        after["warnings"] = warnings
    return after


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("--system", choices=["jira", "github"])
    ap.add_argument("--repo")
    ap.add_argument("--set", action="append", help="field=value, repeatable")
    ap.add_argument("--comment")
    ap.add_argument("--status")
    ap.add_argument("--link-pr", dest="link_pr")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", default=True)
    mode.add_argument("--commit", action="store_true")
    args = ap.parse_args()

    config_mod, get_ticket_mod = load_get_ticket()
    cfg = config_mod.load()
    system, native_id = get_ticket_mod.resolve(args.ref, cfg, args.system, args.repo)
    if not system:
        print(json.dumps({"error": "ambiguous reference", "message": "pass --system and, for GitHub, --repo"}))
        sys.exit(2)

    provider = get_ticket_mod.provider_for(system, cfg)
    try:
        before = provider.get(native_id)
    except Exception as e:
        print(json.dumps({"error": "provider_error", "message": str(e)}))
        sys.exit(5)

    changes = parse_sets(args.set)
    preview = {
        "key": before["key"],
        "field_changes": diff(before, changes),
        "comment_to_add": args.comment,
        "status_change": None,
        "pr_link_to_add": args.link_pr,
    }
    if args.status and args.status != before.get("status"):
        preview["status_change"] = {"before": before.get("status"), "after": args.status}

    if not args.commit:
        print(json.dumps({"will_update": True, "preview": preview}, indent=2))
        return

    try:
        after = apply_changes(provider, native_id, before, changes, args.comment, args.status, args.link_pr)
    except Exception as e:
        print(json.dumps({"error": "provider_error", "message": str(e)}))
        sys.exit(5)

    print(json.dumps({"before": before, "after": after}, indent=2))


if __name__ == "__main__":
    main()
