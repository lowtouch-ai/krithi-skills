#!/usr/bin/env python3
"""Fetch one ticket by key, number or URL and print its normalized JSON (references/schema.md).

Usage:
  python3 get_ticket.py <ref> [--system jira|github] [--repo owner/repo]

<ref> can be a Jira key (ABC-123), a Jira browse URL, a GitHub #123 / owner/repo#123 / issue URL,
or a bare number (resolved against the configured default project/repo). --system/--repo override
detection when <ref> is ambiguous.

Exit codes: 0 ok, 2 ambiguous reference or usage error, 3 not signed in, 4 not found, 5 other
provider error.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as config_mod
from providers.base import NotFound, NotSignedIn, ProviderError
from providers.github import GitHubProvider
from providers.jira import JiraProvider


def provider_for(system: str, cfg: dict):
    if system == "jira":
        return JiraProvider(cfg)
    if system == "github":
        return GitHubProvider(cfg)
    raise ProviderError(f"no adapter for system '{system}' yet (ServiceNow is planned; see references/servicenow-notes.md)")


def resolve(ref: str, cfg: dict, system_override: str = None, repo_override: str = None):
    if system_override == "github" and repo_override:
        owner, repo = repo_override.split("/", 1)
        number = int(ref.lstrip("#").rsplit("#", 1)[-1]) if not ref.isdigit() else int(ref)
        return "github", {"owner": owner, "repo": repo, "number": number}
    if system_override:
        system, native_id = config_mod.detect(ref, cfg)
        if system != system_override:
            # force Jira key form or GitHub bare number under the override
            if system_override == "jira":
                return "jira", ref
        return system, native_id
    return config_mod.detect(ref, cfg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("--system", choices=["jira", "github"])
    ap.add_argument("--repo", help="owner/repo, for a bare GitHub issue number")
    args = ap.parse_args()

    cfg = config_mod.load()
    system, native_id = resolve(args.ref, cfg, args.system, args.repo)
    if not system:
        print(json.dumps({
            "error": "ambiguous reference",
            "message": f"Could not tell which ticket system '{args.ref}' belongs to, and no default "
                       "project/repo is configured in ~/.krithi/tickets.json. Pass --system and, for "
                       "GitHub, --repo.",
        }))
        sys.exit(2)

    try:
        provider = provider_for(system, cfg)
        ticket = provider.get(native_id)
    except NotSignedIn as e:
        print(json.dumps({"error": "not_signed_in", "system": system, "message": str(e)}))
        sys.exit(3)
    except NotFound as e:
        print(json.dumps({"error": "not_found", "system": system, "message": str(e)}))
        sys.exit(4)
    except ProviderError as e:
        print(json.dumps({"error": "provider_error", "system": system, "message": str(e)}))
        sys.exit(5)

    print(json.dumps(ticket, indent=2))


if __name__ == "__main__":
    main()
