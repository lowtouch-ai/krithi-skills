#!/usr/bin/env python3
"""Build and, only after the caller confirms, create a ticket (story/task/bug/sub-task for Jira;
an issue with mapped labels, or a sub-task-labeled issue, for GitHub). All adapter logic comes from
get-ticket (see _base.py); this script only shapes the input fields and prints a preview.

Usage:
  python3 create_ticket.py --system jira --project ABC --type bug --title "..." --description "..." \\
      [--priority high] [--label a --label b] [--parent ABC-100] [--assignee user] [--preview|--commit]
  python3 create_ticket.py --system github --repo owner/repo --type bug --title "..." --description "..." \\
      [--priority high] [--label a] [--assignee login] [--preview|--commit]

--preview (the default) only prints the ticket as it would be created, with create: false.
--commit actually creates it and prints the normalized created ticket.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _base import load_get_ticket


def build_fields(args) -> dict:
    fields = {
        "title": args.title,
        "description": args.description or "",
        "type": args.type,
        "priority": args.priority,
        "labels": list(args.label or []),
        "assignee": args.assignee,
        "acceptance_criteria": args.acceptance_criteria,
    }
    if args.system == "jira":
        fields["project"] = args.project
        if args.parent:
            fields["parent"] = args.parent
    else:
        fields["repo"] = args.repo
        if args.parent:
            fields["description"] += f"\n\nParent: {args.parent}"
    return fields


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", choices=["jira", "github"], required=True)
    ap.add_argument("--project", help="Jira project key")
    ap.add_argument("--repo", help="GitHub owner/repo")
    ap.add_argument("--type", choices=["story", "task", "bug", "sub-task"], required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--description")
    ap.add_argument("--priority", choices=["high", "medium", "low"])
    ap.add_argument("--label", action="append")
    ap.add_argument("--parent", help="Parent/epic key (Jira) or parent issue ref (GitHub)")
    ap.add_argument("--assignee")
    ap.add_argument("--acceptance-criteria", dest="acceptance_criteria")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", default=True)
    mode.add_argument("--commit", action="store_true")
    args = ap.parse_args()

    config_mod, get_ticket_mod = load_get_ticket()
    cfg = config_mod.load()
    fields = build_fields(args)

    if not args.commit:
        print(json.dumps({"will_create": True, "system": args.system, "fields": fields}, indent=2))
        return

    provider = get_ticket_mod.provider_for(args.system, cfg)
    try:
        created = provider.create(fields)
    except Exception as e:
        print(json.dumps({"error": "provider_error", "message": str(e)}))
        sys.exit(5)
    print(json.dumps(created, indent=2))


if __name__ == "__main__":
    main()
