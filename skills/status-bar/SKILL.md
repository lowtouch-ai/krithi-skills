---
name: status-bar
description: Install a permanent status bar that always shows, in order, the repo name, git branch, pull request number (or none), model, and context usage. Use when asked to set up, install, enable, fix or remove the status bar or status line in Codex (or Claude Code).
---

# Status bar

Shows, in the footer of every session, in this order: **repo · branch · PR number · model · context**.

`<skill-dir>` is the folder containing this file (usually `~/.codex/skills/status-bar`). Python 3.8+.

**Pick the host first:** if you are running inside Claude Code, use the Claude Code section (`--host claude`). If you are running inside Codex, use the Codex section. Never run the default command from Claude Code, because it would edit the Codex config instead.

## Autonomous mode (Krithi headless runs)

Active when the request contains `autonomous`, or the environment has `KRITHI_AUTONOMOUS=1`. In this mode **nothing is asked of a human**: every question or approval point in this skill is answered by the rule below, the answer is recorded in the output under "Automated decisions", and the run continues. Krithi's own gates (G1 plan approval, G2 review policy) are the real approvals; the host workflow performs them, not this skill.

- Already non-interactive. Nothing changes.

**Blocker protocol.** The only permitted stop is a blocker: a requirement or input that is missing, contradictory or unreadable such that the work cannot be done or judged without guessing, or a missing capability (no repository access, no credentials, tooling that cannot be installed unattended). Do not guess past a blocker. Stop, make no further changes, and print as the **last line** of the output one JSON object:

`KRITHI_BLOCKER {"blocker": true, "step": "<step>", "question": "<the single question that unblocks>", "needs": "requirements|plan|access"}`

Everything else (naming, scope, branch, wording, ordering, optional settings) is decided by the rules here and never raised as a question. Autonomous mode never relaxes the hard rules: no secrets, no force-push, no history rewriting, no discarding of existing work, no pushing to a default or protected branch.

## Codex

Codex has no plain script hook, but it has an experimental **Custom status line**: a small local MCP server that Codex polls for the footer. `scripts/codex_provider.py` is that server. It shows `repo · branch · #PR or no-pr · model · ctx 84K (42%)`, where the percent is tokens ÷ 200,000 and is **not capped** (300K shows `150%`; green, yellow from 80%, red from 100%). The repo is the project folder name. The PR number is looked up in the background and appears a few seconds after the first render.

1. Run `python3 <skill-dir>/scripts/install.py` (`python` on Windows) in the same environment Codex runs in. It backs up `~/.codex/config.toml` (or `$CODEX_HOME/config.toml`) to `.bak`, sets `tui_extensions_statusline = true` under `[features]`, and runs `codex mcp add status-bar -- python3 -u <skill-dir>/scripts/codex_provider.py`. If `codex` is not on PATH it prints that command for the developer to run.
2. Tell the developer to restart Codex, then open `/statusline`, choose **Choose a status line provider** (not the option to create a custom one) and select **Status bar**. This one-time pick is done in the Codex UI and cannot be scripted. If the provider is missing, enable **Custom status line** in `/experimental` and restart.
3. If the footer shows an error or **Status line timed out** (Codex gives each read 1 second and stops polling after a slower one): run `python3 <skill-dir>/scripts/diagnose.py` from a repo folder in the same environment Codex runs in. It is read-only; it times the provider against the 1-second limit and checks the feature flag, the `codex mcp` registration (and which file Codex runs), and `gh`. Fix what it marks FAIL or WARN, tell the developer to restart Codex and re-select the provider in `/statusline` (a timeout stops polling and Codex does not recover on its own), and to press F2 for the warning text. If it still times out, offer `--mode builtin`.
4. Remove with `python3 <skill-dir>/scripts/install.py --uninstall`.

Fallback without the experiment: `--mode builtin` sets `tui.status_line = ["project-name", "git-branch", "pull-request-number", "model", "context-used"]`. Context is then a percent of the model's own window, not of 200k.

## Claude Code

`python3 <skill-dir>/scripts/install.py --host claude` sets `statusLine` in `~/.claude/settings.json` to `scripts/statusbar.py`, which prints `owner/repo · branch · #123 or no-pr · Model · ctx 84K (42%)` (percent of a 200k budget, uncapped). Restart the session afterwards. Remove with `--host claude --uninstall`. Use `--host both` for both. Do not edit any other settings key.
