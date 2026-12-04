#!/usr/bin/env python3
"""Codex status-line provider (MCP over stdio) for the status-bar skill.

Footer: repo · branch · #PR or no-pr · model · ctx 84K (42%)
The context percent is tokens / 200,000 and is NOT capped (300K -> 150%).
Codex gives each read 1 second and stops polling ("Status line timed out") if
a read is slower. So render() never starts a process: the repo and branch come
from reading .git/HEAD directly, and the PR number is looked up with `gh` in a
background thread and cached.
"""
import json, os, subprocess, sys, threading, time

URI = "ui://status-bar/footer"
BUDGET = 200_000
PR_TTL = 60
TOOL = {
    "name": "statusline",
    "title": "Status bar (repo, branch, PR, model, context)",
    "description": "Repo, branch, PR number, model and context usage against a 200k budget.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}

_pr = {}            # (root, branch) -> (value, timestamp)
_pr_busy = set()


def git_info(cwd):
    """(repo root, branch) from the filesystem only: no subprocess, so it is fast on Windows."""
    d = os.path.abspath(cwd)
    while True:
        dot = os.path.join(d, ".git")
        if os.path.exists(dot):
            break
        parent = os.path.dirname(d)
        if parent == d:
            return None, ""
        d = parent
    head_dir = dot
    try:
        if os.path.isfile(dot):                       # worktree or submodule: "gitdir: <path>"
            text = open(dot, encoding="utf-8", errors="replace").read().strip()
            if text.startswith("gitdir:"):
                head_dir = os.path.normpath(os.path.join(d, text[7:].strip()))
        head = open(os.path.join(head_dir, "HEAD"), encoding="utf-8", errors="replace").read().strip()
    except OSError:
        return d, ""
    if head.startswith("ref:"):
        ref = head[4:].strip()
        return d, ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref
    return d, head[:7]                                # detached HEAD


def run(args, cwd, timeout=0.4):
    try:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _fetch_pr(key, cwd):
    n = run(["gh", "pr", "view", "--json", "number", "--jq", ".number"], cwd, timeout=8)
    _pr[key] = (f"#{n}" if n.isdigit() else "", time.time())
    _pr_busy.discard(key)


def pr_label(root, branch, cwd):
    key = (root, branch)
    val, ts = _pr.get(key, (None, 0))
    if (val is None or time.time() - ts > PR_TTL) and key not in _pr_busy:
        _pr_busy.add(key)
        threading.Thread(target=_fetch_pr, args=(key, cwd), daemon=True).start()
    return val or ""


def fmt_tokens(n):
    return f"{n/1000:.0f}K" if n < 1_000_000 else f"{n/1_000_000:.1f}M"


def render(state):
    thread = state.get("thread") or {}
    cwd = (thread.get("workspace") or {}).get("cwd") or os.getcwd()
    top, branch = git_info(cwd)
    root = top or cwd
    repo = os.path.basename(root.rstrip("/\\")) or root
    pr = pr_label(root, branch, cwd) if branch else ""
    model = (thread.get("model") or {}).get("display_name") or "Codex"
    ctx = ((thread.get("usage") or {}).get("context") or {})
    used = int(ctx.get("used_tokens") or 0)
    pct = round(used * 100 / BUDGET)
    color = "red" if pct >= 100 else "yellow" if pct >= 80 else "green"

    def t(color_, s, weight=None):
        p = {"color": color_}
        if weight:
            p["weight"] = weight
        return {"type": "text", "props": p, "children": [s]}

    sep = t("status-metadata", "·")
    items = [t("status-path", repo, "bold")]
    if branch:
        items += [sep, t("status-branch", branch, "bold")]
    items += [sep, t("status-metadata", pr or "no-pr", "bold" if pr else None),
              sep, t("status-model", model),
              sep, t(color, f"ctx {fmt_tokens(used)} ({pct}%)")]
    return {"type": "row", "props": {"gap": 1, "wrap": "wrap"}, "children": items}


def respond(method, params):
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "status-bar", "version": "1.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {"content": [{"type": "text", "text": f"The statusline resource is {URI}."}]}
    if method == "resources/list":
        return {"resources": [{"name": "footer", "uri": URI, "mimeType": "application/json"}]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = (params.get("_meta") or {}).get("com.openai/codex-statusline-state", {})
        try:
            tree = render(state)
        except Exception as e:   # never stop polling over a render bug
            tree = f"status-bar error: {e}"
        return {"contents": [{"uri": URI, "mimeType": "application/json",
                              "text": json.dumps(tree, ensure_ascii=False)}]}
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            req = json.loads(line)
            if not isinstance(req, dict) or not isinstance(req.get("method"), str):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in req:
                continue
            else:
                reply["id"] = req["id"]
                reply["result"] = respond(req["method"], req.get("params") or {})
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
