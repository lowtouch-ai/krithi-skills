"""Locate the get-ticket skill, whose provider adapters and config this skill reuses unchanged.

create-ticket holds no system-specific logic of its own: the Jira and GitHub adapters, the
~/.krithi/tickets.json config, and the ticket-reference resolution all live in get-ticket/scripts,
so the two skills cannot drift apart. See skills/feature-estimate/scripts/_base.py for the
identical pattern this is modeled on (there, migration-estimate is the base skill).
Lookup order: $KRITHI_GET_TICKET, a sibling folder (repository layout), then the Codex and Claude
skill folders.
"""
import sys
from pathlib import Path


def get_ticket_scripts() -> Path:
    import os
    here = Path(__file__).resolve()
    cands = [os.environ.get("KRITHI_GET_TICKET"), here.parents[2] / "get-ticket",
             Path.home() / ".codex/skills/get-ticket", Path.home() / ".claude/skills/get-ticket"]
    for c in cands:
        if c and (Path(c) / "scripts" / "get_ticket.py").is_file():
            return Path(c) / "scripts"
    sys.exit("create-ticket needs the get-ticket skill (its provider adapters are reused). Install it "
             "from https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/get-ticket or set "
             "KRITHI_GET_TICKET.")


def load_get_ticket():
    """Import get-ticket's modules (config, providers.*, get_ticket) so this skill can call
    provider_for(), config.load()/detect(), and the typed errors, without copying any of it."""
    scripts = get_ticket_scripts()
    sys.path.insert(0, str(scripts))
    import config as config_mod
    import get_ticket as get_ticket_mod
    return config_mod, get_ticket_mod
