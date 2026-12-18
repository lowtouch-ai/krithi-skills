#!/usr/bin/env python3
"""Check this machine for the ticket-system CLIs (acli for Jira, gh for GitHub) and whether each is
signed in. Read-only: never installs or logs in, never prompts. Prints JSON so the calling skill can
show one combined list and ask the user once, following video-editor's check_env.py pattern.

Usage:
  python3 auth_check.py --need jira|github|all

Exit code is always 0; check the "ok" field.
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from providers.github import GitHubProvider
from providers.jira import JiraProvider
import config as config_mod


def check_jira(cfg) -> dict:
    item = {"id": "acli", "what": "Atlassian CLI (acli)", "why": "reads and writes Jira Cloud tickets"}
    if shutil.which("acli") is None:
        item.update(installed=False, signed_in=False, who="user",
                    note="No official one-line install command is confirmed for every OS yet; "
                         "see https://developer.atlassian.com/cloud/acli/guides/install-acli/ and run "
                         "the installer for this machine, then re-run this check.")
        return item
    item["installed"] = True
    try:
        item["signed_in"] = JiraProvider(cfg).check_auth()
    except Exception as e:
        item["signed_in"] = False
        item["error"] = str(e)
    if not item["signed_in"]:
        item.update(who="user", note="Run `acli jira auth login --web` (or `--site <site> --email <email> --token -` "
                                      "for a non-interactive login) to sign in, then re-run this check.")
    return item


def check_github(cfg) -> dict:
    item = {"id": "gh", "what": "GitHub CLI (gh)", "why": "reads and writes GitHub Issues"}
    if shutil.which("gh") is None:
        item.update(installed=False, signed_in=False, who="skill",
                    note="Install with the system package manager, e.g. `brew install gh`, "
                         "`sudo apt install gh` or `winget install GitHub.cli`.")
        return item
    item["installed"] = True
    try:
        item["signed_in"] = GitHubProvider(cfg).check_auth()
    except Exception as e:
        item["signed_in"] = False
        item["error"] = str(e)
    if not item["signed_in"]:
        item.update(who="user", note="Run `gh auth login` to sign in, then re-run this check.")
    return item


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--need", choices=["jira", "github", "all"], default="all")
    args = ap.parse_args()
    cfg = config_mod.load()

    checks = []
    if args.need in ("jira", "all"):
        checks.append(check_jira(cfg))
    if args.need in ("github", "all"):
        checks.append(check_github(cfg))

    install_plan = [c for c in checks if not (c.get("installed") and c.get("signed_in"))]
    print(json.dumps({"ok": not install_plan, "checks": checks, "install_plan": install_plan}, indent=2))


if __name__ == "__main__":
    main()
