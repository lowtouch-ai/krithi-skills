#!/usr/bin/env python3
"""Make the status bar permanent.

Usage: install.py [--host codex|claude|both] [--uninstall] [--config PATH]

codex  (default): sets `status_line` under [tui] in ~/.codex/config.toml using
        Codex's built-in items (repo, branch, PR number, model, context).
claude: sets `statusLine` in ~/.claude/settings.json to scripts/statusbar.py.
Backs up each file to .bak and touches only the status-line key.
"""
import argparse, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ITEMS = ["project-name", "git-branch", "pull-request-number", "model", "context-used"]
LINE = "status_line = [" + ", ".join(f'"{i}"' for i in ITEMS) + "]"


def backup(p):
    if os.path.exists(p):
        shutil.copy2(p, p + ".bak")


def codex(path, uninstall):
    text = open(path).read() if os.path.exists(path) else ""
    backup(path)
    key = re.compile(r"^status_line\s*=.*$\n?", re.M)
    m = re.search(r"^\[tui\]\s*$", text, re.M)
    if uninstall:
        if m:
            head, tail = text[:m.end()], text[m.end():]
            nxt = re.search(r"^\[", tail, re.M)
            body, rest = (tail[:nxt.start()], tail[nxt.start():]) if nxt else (tail, "")
            text = head + key.sub("", body) + rest
    elif m:
        head, tail = text[:m.end()], text[m.end():]
        nxt = re.search(r"^\[", tail, re.M)
        body, rest = (tail[:nxt.start()], tail[nxt.start():]) if nxt else (tail, "")
        body = key.sub("", body)
        text = head + "\n" + LINE + "\n" + body.lstrip("\n") + rest
    else:
        text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + "[tui]\n" + LINE + "\n"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)
    print(("Removed" if uninstall else "Installed") + f" status_line in {path}")


def claude(path, uninstall):
    cfg = {}
    if os.path.exists(path):
        try:
            cfg = json.load(open(path))
        except ValueError:
            sys.exit(f"{path} is not valid JSON; fix it first. Nothing changed.")
        backup(path)
    if uninstall:
        cfg.pop("statusLine", None)
    else:
        py = "python" if os.name == "nt" else "python3"
        cfg["statusLine"] = {"type": "command",
                             "command": f'{py} "{os.path.join(HERE, "statusbar.py")}"', "padding": 0}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(cfg, open(path, "w"), indent=2)
    print(("Removed" if uninstall else "Installed") + f" statusLine in {path}")


ap = argparse.ArgumentParser()
ap.add_argument("--host", choices=["codex", "claude", "both"], default="codex")
ap.add_argument("--uninstall", action="store_true")
ap.add_argument("--config", help="override the target file (single host only)")
a = ap.parse_args()
if a.host in ("codex", "both"):
    codex(a.config or os.path.join(os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex")), "config.toml"), a.uninstall)
if a.host in ("claude", "both"):
    claude(a.config or os.path.expanduser("~/.claude/settings.json"), a.uninstall)
