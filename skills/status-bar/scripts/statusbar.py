#!/usr/bin/env python3
"""Render the status bar: repo · branch · PR · model · ctx.

Reads the host's status-line JSON on stdin (Claude Code contract) and prints one
ANSI-coloured line. Never raises: a broken bar must not break the session.
Python 3.8+, git; `gh` is optional (PR number).
"""
import json, os, subprocess, sys, tempfile, time

BUDGET = 100_000          # context percentage is relative to this, uncapped
PR_TTL = 60               # seconds to cache the PR lookup per repo+branch

C = lambda n, s: f"\x1b[{n}m{s}\x1b[0m"
SEP = C(2, " · ")


def run(args, cwd, timeout=3):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def repo_name(cwd):
    url = run(["git", "config", "--get", "remote.origin.url"], cwd)
    if url:
        tail = url.rstrip("/").removesuffix(".git").replace(":", "/").split("/")
        if len(tail) >= 2:
            return "/".join(tail[-2:])
    top = run(["git", "rev-parse", "--show-toplevel"], cwd)
    return os.path.basename(top or cwd)


def branch_name(cwd):
    b = run(["git", "branch", "--show-current"], cwd)
    return b or run(["git", "rev-parse", "--short", "HEAD"], cwd) or "-"


def pr_number(cwd, repo, branch):
    key = "".join(c if c.isalnum() else "_" for c in f"{repo}__{branch}")
    path = os.path.join(tempfile.gettempdir(), f"statusbar-pr-{key}")
    try:
        if time.time() - os.path.getmtime(path) < PR_TTL:
            return open(path).read().strip()
    except OSError:
        pass
    n = run(["gh", "pr", "view", "--json", "number", "--jq", ".number"], cwd, timeout=4)
    val = f"#{n}" if n.isdigit() else ""
    try:
        open(path, "w").write(val)
    except OSError:
        pass
    return val


def context_tokens(data):
    cw = data.get("context_window") or {}
    cu = cw.get("current_usage")
    if isinstance(cu, dict):
        return sum(int(cu.get(k) or 0) for k in
                   ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    # Fallback: last assistant usage in the transcript.
    tp = data.get("transcript_path")
    if tp and os.path.exists(tp):
        try:
            with open(tp, "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 400_000))
                lines = f.read().decode("utf-8", "ignore").splitlines()
            for line in reversed(lines):
                try:
                    u = (json.loads(line).get("message") or {}).get("usage")
                except ValueError:
                    continue
                if u:
                    return sum(int(u.get(k) or 0) for k in
                               ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        except OSError:
            pass
    return 0


def fmt_tokens(n):
    return f"{n/1000:.0f}K" if n < 1_000_000 else f"{n/1_000_000:.1f}M"


def render(data):
    cwd = (data.get("workspace") or {}).get("current_dir") or data.get("cwd") or os.getcwd()
    repo, branch = repo_name(cwd), branch_name(cwd)
    pr = pr_number(cwd, repo, branch)
    model = (data.get("model") or {}).get("display_name") or "unknown-model"
    toks = context_tokens(data)
    pct = round(toks * 100 / BUDGET)                      # 150k -> 150%
    col = 31 if pct >= 100 else 33 if pct >= 80 else 32   # red / yellow / green
    parts = [
        C("1;34", repo),
        C("1;35", branch),
        C("1;36", pr) if pr else C(2, "no-pr"),
        C("35", model),
        C(col, f"ctx {fmt_tokens(toks)} ({pct}%)"),
    ]
    return SEP.join(parts)


if __name__ == "__main__":
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else "{}"
        data = json.loads(raw or "{}")
    except ValueError:
        data = {}
    try:
        print(render(data))
    except Exception as e:  # never break the host
        print(f"status-bar: {e}")
