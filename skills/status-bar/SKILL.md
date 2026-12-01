---
name: status-bar
description: Install a permanent status bar that always shows, in order, the repo name, git branch, pull request number (or none), model, and context usage. Use when asked to set up, install, enable, fix or remove the status bar or status line in Codex (or Claude Code).
---

# Status bar

Shows, in the footer of every session, in this order: **repo · branch · PR number · model · context**.

`<skill-dir>` is the folder containing this file (usually `~/.codex/skills/status-bar`). Python 3.8+.

**Pick the host first:** if you are running inside Claude Code, use the Claude Code section (`--host claude`). If you are running inside Codex, use the Codex section. Never run the default command from Claude Code, because it would edit the Codex config instead.

## Codex

Codex's `tui.status_line` takes built-in items. The installer sets:

```toml
[tui]
status_line = ["project-name", "git-branch", "pull-request-number", "model", "context-used"]
```

1. Run `python3 <skill-dir>/scripts/install.py` (`python` on Windows). It backs up `~/.codex/config.toml` (or `$CODEX_HOME/config.toml`) to `.bak` and changes only the `status_line` key under `[tui]`.
2. Tell the developer to restart Codex. `/statusline` also shows and edits the same setting.
3. Remove with `python3 <skill-dir>/scripts/install.py --uninstall`.

If an item name is rejected by the installed Codex version, check the `/statusline` picker for the current name and edit the `ITEMS` list in `scripts/install.py`. `project-name` may show the folder rather than `owner/repo`, and `context-used` is a percent of the model's window.

## Claude Code

`python3 <skill-dir>/scripts/install.py --host claude` sets `statusLine` in `~/.claude/settings.json` to `scripts/statusbar.py`, which prints `owner/repo · branch · #123 or no-pr · Model · ctx 42K (42%)` (percent of a 100k budget, uncapped). Restart the session afterwards. Remove with `--host claude --uninstall`. Use `--host both` for both. Do not edit any other settings key.
