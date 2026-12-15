#!/usr/bin/env python3
"""Deterministic file operations for frontend-design's Step 0 (the FRONTEND.md standard).

This script does not decide anything the skill should ask the user about; it only performs the
parts of Step 0 that must be exact: checking whether a standard file already exists, and writing
one safely once the agent has what it needs (a link, pasted references, or an approved scan
summary). The asking and the judgement stay in SKILL.md.

Usage:
  frontend_standard.py check --root <repo>
      Prints JSON: {"exists": bool, "file": "FRONTEND.md"|"frontend-design.md"|null,
                    "path": <abs path>|null, "is_link_pointer": bool, "link": <url>|null}
      `frontend-design.md` is only reported when `FRONTEND.md` is absent (FRONTEND.md wins if both
      exist). `is_link_pointer` is true when the file's first non-blank line is "Source: <url>" or
      a bare URL, meaning the file is a pointer to a central standard, not the standard itself.

  frontend_standard.py write --root <repo> --source {link,references,scan}
                        (--link <url> | --content-file <path>) [--approved] [--force]
      Writes the standard file (FRONTEND.md, unless `frontend-design.md` already exists and
      FRONTEND.md does not, in which case it updates that one).
      - --source link: writes a pointer file naming --link. The link is re-read each run; its
        content is never copied in. (The decision: store the link, don't snapshot it, so every app
        sharing the standard stays aligned with the one central source.)
      - --source references: writes the content of --content-file verbatim (what the user handed
        over directly: screenshots described, pasted instructions, documents).
      - --source scan: requires --approved (the agent must have shown the user a summary and gotten
        a yes first). Refuses without it, so a scanned, partly-inferred standard can never be saved
        silently.
      Refuses to overwrite an existing file unless --force is given, so a second run cannot clobber
      a standard someone already recorded or edited by hand.
      Prints JSON: {"written": true, "path": <abs path>, "source": ...}.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

CANDIDATES = ["FRONTEND.md", "frontend-design.md"]
LINK_LINE_RE = re.compile(r"^\s*(?:Source:\s*)?(https?://\S+)\s*$", re.IGNORECASE)


def find_existing(root):
    for name in CANDIDATES:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            return name, path
    return None, None


def detect_link(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("---") or line.startswith("<!--"):
                continue
            m = LINK_LINE_RE.match(line)
            return (True, m.group(1)) if m else (False, None)
    return False, None


def cmd_check(args):
    name, path = find_existing(args.root)
    if not path:
        print(json.dumps({"exists": False, "file": None, "path": None, "is_link_pointer": False, "link": None}))
        return 0
    is_link, link = detect_link(path)
    print(json.dumps({"exists": True, "file": name, "path": os.path.abspath(path), "is_link_pointer": is_link, "link": link}))
    return 0


def cmd_write(args):
    if args.source == "scan" and not args.approved:
        print(json.dumps({"written": False, "error": "scan-derived content requires --approved (show the user a summary and get a yes first)"}))
        return 2

    name, existing_path = find_existing(args.root)
    target_name = name or "FRONTEND.md"
    target_path = os.path.join(args.root, target_name)

    if existing_path and not args.force:
        print(json.dumps({"written": False, "error": f"{target_name} already exists; pass --force to replace it", "path": os.path.abspath(existing_path)}))
        return 2

    recorded = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if args.source == "link":
        if not args.link:
            print(json.dumps({"written": False, "error": "--source link requires --link <url>"}))
            return 2
        body = (
            f"<!-- source: link, recorded: {recorded} -->\n"
            f"Source: {args.link}\n\n"
            "This file points to the project's UX/branding standard rather than holding it "
            "directly. Read the link above each time, instead of relying on a stale copy here.\n"
        )
    else:
        if not args.content_file:
            print(json.dumps({"written": False, "error": f"--source {args.source} requires --content-file <path>"}))
            return 2
        with open(args.content_file, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read()
        header = f"<!-- source: {args.source}, recorded: {recorded} -->\n"
        body = header + content if not content.startswith("<!-- source:") else content

    os.makedirs(args.root, exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as fh:
        fh.write(body)

    print(json.dumps({"written": True, "path": os.path.abspath(target_path), "source": args.source}))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("check")
    pc.add_argument("--root", required=True)
    pc.set_defaults(func=cmd_check)

    pw = sub.add_parser("write")
    pw.add_argument("--root", required=True)
    pw.add_argument("--source", required=True, choices=["link", "references", "scan"])
    pw.add_argument("--link")
    pw.add_argument("--content-file")
    pw.add_argument("--approved", action="store_true")
    pw.add_argument("--force", action="store_true")
    pw.set_defaults(func=cmd_write)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
