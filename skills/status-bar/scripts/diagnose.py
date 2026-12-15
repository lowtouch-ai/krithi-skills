#!/usr/bin/env python3
"""Check why the Codex status bar is slow, missing or showing "Status line timed out".

Usage: diagnose.py [--cwd DIR] [--provider FILE]

Starts the provider the way Codex does and times it against Codex's 1-second
limit per read, then checks the config, the MCP registration, python and gh.
Read-only: it changes nothing. Run it in the same environment Codex runs in.
"""
import argparse, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
LIMIT = 1.0
URI = "ui://status-bar/footer"

ap = argparse.ArgumentParser()
ap.add_argument("--cwd", default=os.getcwd())
ap.add_argument("--provider", default=os.path.join(HERE, "codex_provider.py"))
a = ap.parse_args()
problems = []


def say(tag, msg):
    print(f"[{tag}] {msg}")


def verdict(sec):
    return "OK" if sec < 0.5 else "SLOW" if sec <= LIMIT else "FAIL"


# 1. Time the provider like Codex does: start it, then read the footer three times.
state = {"thread": {"workspace": {"cwd": a.cwd}, "model": {"display_name": "Model"},
                    "usage": {"context": {"used_tokens": 84000}}}}


def rpc(proc, i, method, params=None):
    msg = {"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}}
    t = time.time()
    proc.stdin.write(json.dumps(msg) + "\n"); proc.stdin.flush()
    line = proc.stdout.readline()
    return time.time() - t, json.loads(line) if line else None


print(f"python: {sys.executable} ({sys.version.split()[0]})")
if "WindowsApps" in sys.executable:
    say("WARN", "This python is the Microsoft Store alias, which starts slowly. "
                "Install python.org Python, or register the provider with its full path.")
    problems.append("slow python")
t0 = time.time()
try:
    proc = subprocess.Popen([sys.executable, "-u", a.provider], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
except OSError as e:
    sys.exit(f"[FAIL] cannot start the provider: {e}")
start, r = rpc(proc, 1, "initialize")
startup = time.time() - t0
say(verdict(startup), f"provider start + first reply: {startup:.2f}s (python startup is included)")
if verdict(startup) != "OK":
    problems.append("slow start")
for n in range(2, 5):
    dt, r = rpc(proc, n, "resources/read",
                {"uri": URI, "_meta": {"com.openai/codex-statusline-state": state}})
    ok = bool(r and "result" in r)
    say(verdict(dt) if ok else "FAIL", f"footer read {n-1}: {dt:.2f}s (Codex allows {LIMIT:.0f}s)"
        + ("" if ok else f" error: {r}"))
    if not ok or verdict(dt) != "OK":
        problems.append("slow read")
if r and "result" in r:
    items = json.loads(r["result"]["contents"][0]["text"])["children"]
    print("footer: " + " ".join(c["children"][0] for c in items))
proc.kill()

# 2. Config and registration.
home = os.environ.get("CODEX_HOME", os.path.expanduser("~/.codex"))
cfg = os.path.join(home, "config.toml")
text = open(cfg, encoding="utf-8").read() if os.path.exists(cfg) else ""
if "tui_extensions_statusline" in text and "true" in text.split("tui_extensions_statusline", 1)[1][:20]:
    say("OK", f"feature tui_extensions_statusline is on in {cfg}")
else:
    say("FAIL", f"feature not enabled in {cfg}. Run install.py, or turn on 'Custom status line' in /experimental.")
    problems.append("feature off")
if shutil.which("codex"):
    r = subprocess.run(["codex", "mcp", "list"], capture_output=True, text=True, timeout=15)
    rows = [l for l in (r.stdout or "").splitlines() if "status-bar" in l]
    if rows:
        say("OK", "registered with Codex: " + rows[0].strip())
        if os.path.normcase(os.path.abspath(a.provider)) not in os.path.normcase(" ".join(rows)):
            say("WARN", "Codex runs a different copy than the one tested above. Update the file in the path shown.")
    else:
        say("FAIL", "status-bar is not registered. Run install.py, or: codex mcp add status-bar -- python3 -u " + a.provider)
        problems.append("not registered")
else:
    say("INFO", "`codex` is not on PATH here, so registration was not checked (run `codex mcp list` yourself).")

# 3. PR number (optional).
if shutil.which("gh"):
    ok = subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
    say("OK" if ok else "WARN", "gh is logged in" if ok else "gh is not logged in: the bar will always show no-pr")
else:
    say("INFO", "gh is not installed: the bar will always show no-pr")

print()
if problems:
    print("Result: problems found (" + ", ".join(sorted(set(problems))) + ").")
    print("Fix what is marked FAIL/WARN, restart Codex, then /statusline -> Choose a status line provider -> Status bar.")
    print("If it still times out, press F2 in Codex and read the warning, or run: install.py --mode builtin")
else:
    print("Result: the provider answers well within Codex's limit.")
    print("If Codex still says 'Status line timed out', restart Codex and re-select Status bar in /statusline.")
