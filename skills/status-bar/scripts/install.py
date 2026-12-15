#!/usr/bin/env python3
"""Make the status bar permanent.

Usage: install.py [--host codex|claude|both] [--mode provider|builtin]
                  [--uninstall] [--config PATH]

codex, --mode provider (default): enables the experimental "Custom status line"
        feature in ~/.codex/config.toml and registers scripts/codex_provider.py
        as an MCP server named `status-bar`, giving
        repo · branch · PR · model · ctx 84K (42%)   (percent of 200k, uncapped).
        Afterwards, pick it once in Codex: /statusline -> Choose a status line provider.
codex, --mode builtin: only sets tui.status_line to Codex's built-in items
        (context is then a percent of the model's own window).
claude: sets `statusLine` in ~/.claude/settings.json to scripts/statusbar.py.
Each edited file is backed up to .bak; only the keys named above are touched.
"""
import argparse, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PY = "python" if os.name == "nt" else "python3"
ITEMS = ["project-name", "git-branch", "pull-request-number", "model", "context-used"]
BUILTIN = "status_line = [" + ", ".join(f'"{i}"' for i in ITEMS) + "]"
FEATURE = "tui_extensions_statusline = true"


def backup(p):
    if os.path.exists(p):
        shutil.copy2(p, p + ".bak")


def set_toml_key(text, section, key, line):
    """Set `line` for `key` inside [section] (line=None removes it). Other text untouched."""
    kre = re.compile(r"^" + re.escape(key) + r"\s*=.*$\n?", re.M)
    m = re.search(r"^\[" + re.escape(section) + r"\]\s*$", text, re.M)
    if not m:
        if line is None:
            return text
        return text.rstrip("\n") + ("\n\n" if text.strip() else "") + f"[{section}]\n{line}\n"
    head, tail = text[:m.end()], text[m.end():]
    nxt = re.search(r"^\[", tail, re.M)
    body, rest = (tail[:nxt.start()], tail[nxt.start():]) if nxt else (tail, "")
    body = kre.sub("", body)
    if line is None:
        return head + body + rest
    return head + "\n" + line + "\n" + body.lstrip("\n") + rest


def codex(config, mode, uninstall):
    text = open(config).read() if os.path.exists(config) else ""
    backup(config)
    if mode == "builtin":
        text = set_toml_key(text, "tui", "status_line", None if uninstall else BUILTIN)
    else:
        text = set_toml_key(text, "features", "tui_extensions_statusline", None if uninstall else FEATURE)
    os.makedirs(os.path.dirname(config) or ".", exist_ok=True)
    open(config, "w").write(text)
    print(("Removed" if uninstall else "Set") + f" the {mode} status line settings in {config}")
    if mode != "provider":
        return
    provider = os.path.join(HERE, "codex_provider.py")
    cmd = ["codex", "mcp", "remove" if uninstall else "add", "status-bar"]
    if not uninstall:
        cmd += ["--", PY, "-u", provider]
    shown = " ".join(cmd)
    if shutil.which("codex"):
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(("OK: " if r.returncode == 0 else "FAILED: ") + shown)
        if r.returncode != 0:
            print((r.stderr or r.stdout).strip())
            print("Run that command yourself in the same environment Codex runs in.")
    else:
        print("`codex` is not on PATH here. Run this where Codex runs:\n  " + shown)
    if not uninstall:
        print("Next: restart Codex, then /statusline -> Choose a status line provider "
              "(not the custom option) -> 'Status bar'. "
              "(If the feature does not apply, enable 'Custom status line' in /experimental.)")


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
        cfg["statusLine"] = {"type": "command",
                             "command": f'{PY} "{os.path.join(HERE, "statusbar.py")}"', "padding": 0}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    json.dump(cfg, open(path, "w"), indent=2)
    print(("Removed" if uninstall else "Installed") + f" statusLine in {path}")


ap = argparse.ArgumentParser()
ap.add_argument("--host", choices=["codex", "claude", "both"], default="codex")
ap.add_argument("--mode", choices=["provider", "builtin"], default="provider")
ap.add_argument("--uninstall", action="store_true")
ap.add_argument("--config", help="override the target file (single host only)")
a = ap.parse_args()
if a.host in ("codex", "both"):
    home = os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex"))
    codex(a.config or os.path.join(home, "config.toml"), a.mode, a.uninstall)
if a.host in ("claude", "both"):
    claude(a.config or os.path.expanduser("~/.claude/settings.json"), a.uninstall)
