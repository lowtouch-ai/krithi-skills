#!/usr/bin/env python3
"""Inventory the repository's Playwright tests, statically, and optionally attach execution results.

For every test it records: a display id (T-001...), a stable key (file::describe > title), file and line, status
(active | skipped | fixme | fail | only | conditional-skip), direct assertion count, navigations (goto), API calls,
locators, steps and tags. This is the evidence the coverage map links to. Nothing is executed.

Supports @playwright/test specs (.ts/.tsx/.js/.jsx/.mjs/.cjs) and pytest-playwright (test_*.py / *_test.py).
Parsing is lexical (comments and strings are masked before brace matching), not a full compiler; the agent still
reads each test it maps.

Execution results (optional, never produced by this script):
  --results <file>  Playwright JSON reporter output (`--reporter=json`) or JUnit XML. Each test gets an `execution`
                    outcome (passed | failed | flaky | skipped | not-run) and the file is dated and compared with HEAD.

Usage: python3 inventory_tests.py [--repo .] [--results report.json] [--out tests.json]
"""
import argparse
import ast
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", ".next", "coverage",
             "playwright-report", "test-results", "site-packages", ".turbo", ".cache"}
JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
SPEC_NAME = re.compile(r"\.(spec|test|e2e)\.[cm]?[jt]sx?$")
CONFIG = re.compile(r"^playwright(-ct)?\.config\.[cm]?[jt]s$")
DECL = re.compile(r"\b(test|it|describe)((?:\.(?:describe|only|skip|fixme|fail|slow|serial|parallel))*)\s*\(\s*(['\"`])((?:\\.|(?!\3)[^\\])*)\3",
                  re.S)
COND_SKIP = re.compile(r"\btest\.(skip|fixme|fail)\s*\(\s*(?!['\"`])")
EXPECT = re.compile(r"\bexpect(?:\.soft|\.poll)?\s*\(")
GOTO = re.compile(r"\.goto\(\s*(['\"`])(.*?)\1")
API = re.compile(r"\b(?:request|apiContext|api)\.(get|post|put|patch|delete|head|fetch)\(\s*(['\"`])(.*?)\2")
ROUTE = re.compile(r"\.(?:route|waitForResponse|waitForRequest)\(\s*(['\"`])(.*?)\1")
LOCATOR = re.compile(r"getBy(Role|Label|Text|Placeholder|TestId|AltText|Title)\(\s*(['\"`])(.*?)\2(?:\s*,\s*\{[^}]*?name:\s*(['\"`/])(.*?)\4)?")
STEP = re.compile(r"\btest\.step\(\s*(['\"`])(.*?)\1")
TAG_OPT = re.compile(r"\btag\s*:\s*(\[[^\]]*\]|['\"][^'\"]+['\"])")


def files(root):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            yield p


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def mask(src):
    """Same-length copy of JS/TS source with comments and string/template contents blanked (newlines kept)."""
    out, i, n = list(src), 0, len(src)

    def blank(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i); j = n if j < 0 else j
            blank(i, j); i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2); j = n if j < 0 else j + 2
            blank(i, j); i = j
        elif c in "'\"`":
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 1
                elif c != "`" and src[j] == "\n":
                    break
                j += 1
            blank(i, min(j + 1, n)); i = j + 1
        else:
            i += 1
    return "".join(out)


def close_paren(masked, open_idx):
    depth = 0
    for k in range(open_idx, len(masked)):
        ch = masked[k]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return k
    return len(masked) - 1


def line_of(src, idx):
    return src.count("\n", 0, idx) + 1


def unique(seq, limit=20):
    seen, out = set(), []
    for s in seq:
        if s not in seen:
            seen.add(s); out.append(s)
    return out[:limit]


def body_facts(body, mbody):
    """Facts from one test body (original text + masked twin)."""
    def live(m):      # match starts outside a comment/string
        return mbody[m.start():m.start() + 2].strip() != ""
    loc = []
    for m in LOCATOR.finditer(body):
        if live(m):
            loc.append(f"{m.group(1).lower()}:{m.group(3)}" + (f" '{m.group(5)}'" if m.group(5) else ""))
    return {
        "assertions": len(EXPECT.findall(mbody)),
        "gotos": unique(m.group(2) for m in GOTO.finditer(body) if live(m)),
        "api_calls": unique(f"{m.group(1).upper()} {m.group(3)}" for m in API.finditer(body) if live(m)),
        "network_waits": unique(m.group(2) for m in ROUTE.finditer(body) if live(m)),
        "locators": unique(loc),
        "steps": unique(m.group(2) for m in STEP.finditer(body) if live(m)),
        "conditional_skip": any(live(m) for m in COND_SKIP.finditer(body)),
    }


def parse_js(path, rel):
    src = read(path)
    msk = mask(src)
    decls = []
    for m in DECL.finditer(src):
        kw, mods = m.group(1), m.group(2) or ""
        if msk[m.start():m.start() + len(kw)] != kw:
            continue                                         # inside a comment or string
        if m.start() > 0 and src[m.start() - 1] in ".$":     # foo.test(...), $test(...)
            continue
        if ".step" in mods or ".use" in mods:
            continue
        is_describe = kw == "describe" or ".describe" in mods
        open_idx = src.index("(", m.end(1) + len(mods))
        end = close_paren(msk, open_idx)
        flags = {f for f in ("only", "skip", "fixme", "fail") if f".{f}" in mods}
        decls.append({"describe": is_describe, "title": m.group(4), "start": m.start(), "end": end, "flags": flags})
    tests = []
    describes = [d for d in decls if d["describe"]]
    for d in decls:
        if d["describe"]:
            continue
        parents = [p for p in describes if p["start"] < d["start"] <= p["end"]]
        chain = [p["title"] for p in sorted(parents, key=lambda p: p["start"])]
        flags = set(d["flags"])
        for p in parents:
            flags |= p["flags"]
        facts = body_facts(src[d["start"]:d["end"] + 1], msk[d["start"]:d["end"] + 1])
        tags = re.findall(r"@[\w-]+", d["title"] + " " + " ".join(chain))
        tm = TAG_OPT.search(src[d["start"]:d["end"] + 1][:400])
        if tm:
            tags += re.findall(r"@[\w-]+", tm.group(1))
        cond = facts.pop("conditional_skip")
        status = ("skipped" if "skip" in flags else "fixme" if "fixme" in flags else "fail" if "fail" in flags
                  else "only" if "only" in flags else "conditional-skip" if cond else "active")
        tests.append({"file": rel, "line": line_of(src, d["start"]), "end_line": line_of(src, d["end"]), "title": d["title"],
                      "describe": chain, "status": status, "tags": unique(tags), **facts})
    return tests


def parse_py(path, rel):
    src = read(path)
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []

    def deco_status(decos):
        names = [ast.unparse(d) if hasattr(ast, "unparse") else "" for d in decos]
        if any(re.search(r"mark\.skip\b|mark\.skip\(", n) for n in names):
            return "skipped"
        if any("mark.skipif" in n for n in names):
            return "conditional-skip"
        if any("mark.xfail" in n for n in names):
            return "fail"
        return "active"

    def visit(nodes, chain, inherited):
        for n in nodes:
            if isinstance(n, ast.ClassDef) and n.name.startswith("Test"):
                visit(n.body, chain + [n.name], deco_status(n.decorator_list) if n.decorator_list else inherited)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                seg = ast.get_source_segment(src, n) or ""
                calls = [c for c in ast.walk(n) if isinstance(c, ast.Call)]
                asserts = sum(isinstance(x, ast.Assert) for x in ast.walk(n))
                expects = sum(1 for c in calls if isinstance(c.func, ast.Name) and c.func.id == "expect")

                def strarg(c):
                    return c.args[0].value if c.args and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str) else None
                attr = lambda c, *names: isinstance(c.func, ast.Attribute) and c.func.attr in names
                status = deco_status(n.decorator_list)
                if status == "active" and inherited != "active":
                    status = inherited
                if status == "active" and re.search(r"\bpytest\.skip\(", seg):
                    status = "conditional-skip"
                loc = [f"{c.func.attr[6:].lower()}:{strarg(c)}" for c in calls if attr(c, *(f"get_by_{k}" for k in
                       ("role", "label", "text", "placeholder", "test_id", "alt_text", "title"))) and strarg(c)]
                out.append({"file": rel, "line": n.lineno, "end_line": getattr(n, "end_lineno", n.lineno), "title": n.name,
                            "describe": chain, "status": status, "tags": [],
                            "assertions": asserts + expects,
                            "gotos": unique(strarg(c) for c in calls if attr(c, "goto") and strarg(c)),
                            "api_calls": unique(f"{c.func.attr.upper()} {strarg(c)}" for c in calls
                                                if attr(c, "get", "post", "put", "patch", "delete", "fetch") and strarg(c)
                                                and isinstance(c.func.value, ast.Name) and "request" in c.func.value.id.lower()),
                            "network_waits": [], "locators": unique(loc),
                            "steps": []})
    visit(tree.body, [], "active")
    return out


def config_info(root, p):
    t = read(p)
    info = {"path": p.relative_to(root).as_posix(), "testDir": None, "testMatch": None, "baseURL": None,
            "projects": re.findall(r"name:\s*['\"]([\w .-]+)['\"]", t)[:12]}
    for key in ("testDir", "baseURL"):
        m = re.search(key + r"\s*:\s*['\"`]([^'\"`]+)['\"`]", t)
        if m:
            info[key] = m.group(1)
    m = re.search(r"testMatch\s*:\s*([^\n,]+)", t)
    if m:
        info["testMatch"] = m.group(1).strip()
    if info["testDir"]:
        info["testDir_resolved"] = (p.parent.relative_to(root) / info["testDir"]).as_posix().replace("/./", "/").lstrip("./") or "."
    return info


def discover(root):
    configs, specs, py = [], [], []
    for p in files(root):
        rel = p.relative_to(root).as_posix()
        if CONFIG.match(p.name):
            configs.append(config_info(root, p))
        elif p.suffix in JS_EXT and not p.name.endswith(".d.ts"):
            specs.append((p, rel))
        elif p.suffix == ".py" and (p.name.startswith("test_") or p.name.endswith("_test.py")):
            py.append((p, rel))
    dirs = [c.get("testDir_resolved") for c in configs if c.get("testDir_resolved")]
    js = []
    for p, rel in specs:
        in_dir = any(rel == d or rel.startswith(d.rstrip("/") + "/") for d in dirs)
        t = read(p) if (SPEC_NAME.search(p.name) or in_dir) else ""
        if not t:
            continue
        if "@playwright/test" in t or (in_dir and SPEC_NAME.search(p.name)) or (SPEC_NAME.search(p.name) and re.search(r"\bpage\.(goto|getBy|locator)\b", t)):
            js.append((p, rel))
    pyw = [(p, rel) for p, rel in py if re.search(r"playwright|\bpage\s*:\s*Page\b|def test_\w+\([^)]*\bpage\b", read(p))]
    return configs, js, pyw


# ---------- execution results ----------

def outcome_from_pw(tests):
    st = [t.get("status") for t in tests]
    if not st:
        return "not-run"
    if "unexpected" in st:
        return "failed"
    if "flaky" in st:
        return "flaky"
    if all(s == "skipped" for s in st):
        return "skipped"
    return "passed"


def load_pw_json(data):
    out, root_dir = [], (data.get("config") or {}).get("rootDir") or ""

    def walk(suite):
        for sp in suite.get("specs", []):
            out.append({"file": sp.get("file") or suite.get("file") or "", "line": sp.get("line"), "title": sp.get("title"),
                        "outcome": outcome_from_pw(sp.get("tests", []))})
        for s in suite.get("suites", []):
            walk(s)
    for s in data.get("suites", []):
        walk(s)
    started = (data.get("stats") or {}).get("startTime")
    return out, started, root_dir


def load_junit(path):
    """JUnit XML from the repository is untrusted: refuse DTDs and entities (billion-laughs, XXE) before parsing."""
    raw = read(Path(path))
    if re.search(r"<!(DOCTYPE|ENTITY)", raw, re.I):
        raise ValueError(f"{path}: DOCTYPE/ENTITY declarations are not accepted in a results file")
    out, started = [], None
    tree = ET.ElementTree(ET.fromstring(raw))
    for ts in tree.iter("testsuite"):
        started = started or ts.get("timestamp")
    for tc in tree.iter("testcase"):
        tag = {c.tag for c in tc}
        outcome = "failed" if tag & {"failure", "error"} else "skipped" if "skipped" in tag else "passed"
        out.append({"file": tc.get("file") or (tc.get("classname") or "").replace(".", "/"), "line": int(tc.get("line")) if tc.get("line") else None,
                    "title": tc.get("name"), "outcome": outcome})
    return out, started, ""


def attach_results(root, tests, path):
    p = Path(path)
    raw = read(p)
    try:
        entries, started, root_dir = load_pw_json(json.loads(raw))
        fmt = "playwright-json"
    except ValueError:
        entries, started, root_dir = load_junit(p)
        fmt = "junit-xml"
    matched = 0
    for e in entries:
        f = (e["file"] or "").replace("\\", "/")
        cands = [t for t in tests if f and (t["file"].endswith(f) or f.endswith(t["file"]) or Path(t["file"]).stem in f)]
        hit = [t for t in cands if e["line"] and t["line"] == e["line"]] or \
              [t for t in cands if e["title"] in (t["title"], " > ".join(t["describe"] + [t["title"]]))] or \
              [t for t in tests if e["title"] == t["title"] and not f]
        if len(hit) == 1:
            prev = hit[0].get("execution")
            order = ["failed", "flaky", "passed", "skipped", "not-run"]     # several projects: worst outcome wins
            if prev is None or order.index(e["outcome"]) < order.index(prev):
                hit[0]["execution"] = e["outcome"]
            matched += 1
    for t in tests:
        t.setdefault("execution", "not-run")
    head_time = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%cI"], capture_output=True, text=True).stdout.strip()
    mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    ran_at = started or mtime
    def when(v):                      # JUnit timestamps carry no zone: read them as UTC
        d = datetime.fromisoformat(v.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    stale = None
    try:
        stale = when(ran_at) < when(head_time)
    except ValueError:
        pass
    return {"file": str(p), "format": fmt, "ran_at": ran_at, "ran_at_source": "report startTime" if started else "file modification time",
            "head_commit_time": head_time or None, "older_than_head": stale, "entries": len(entries), "matched": matched,
            "unmatched": len(entries) - matched}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--results", help="Playwright JSON reporter output or JUnit XML from a previous run")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = Path(a.repo).resolve()
    configs, js, py = discover(root)
    tests = []
    for p, rel in js:
        tests += parse_js(p, rel)
    for p, rel in py:
        tests += parse_py(p, rel)
    tests.sort(key=lambda t: (t["file"], t["line"]))
    for i, t in enumerate(tests, 1):
        t["id"] = f"T-{i:03d}"
        t["key"] = f"{t['file']}::{' > '.join(t['describe'] + [t['title']])}"
    execution = attach_results(root, tests, a.results) if a.results else None
    by_status = {}
    for t in tests:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    out = {
        "repo": str(root),
        "commit": subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runner": "node" if js else "python" if py else "none",
        "configs": configs,
        "spec_files": sorted({t["file"] for t in tests}),
        "summary": {"tests": len(tests), "by_status": by_status,
                    "without_direct_assertions": sum(1 for t in tests if t["assertions"] == 0)},
        "execution_source": execution,
        "tests": tests,
    }
    text = json.dumps(out, indent=2)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"{len(tests)} test(s) in {len(out['spec_files'])} file(s) -> {a.out}" +
              (f"; execution: {execution['matched']}/{execution['entries']} matched from {execution['format']}" if execution else ""))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
