#!/usr/bin/env python3
"""Validate a coverage map against the evidence, compute the coverage metrics, and render the report tables.

Inputs
  --map        coverage-map.json written by the agent (schema: references/coverage-method.md §6)
  --inventory  test-inventory.json from inventory_tests.py (with execution results attached, if any)
  --repo       repository root, to check that every cited file:line exists

Every number in the report comes from here, never from the agent's own arithmetic. A scenario is covered only when
at least one linked test is active (not skipped/fixme/fail/conditional-skip), linked as `verifies`, and asserts the
outcome (a direct expect/assert, or `assertion_evidence` naming the helper that asserts). Execution results are
reported separately and never change static coverage.

Commands
  check   validate only; exit 2 on errors
  report  validate, then write metrics JSON and the Markdown tables for --level high|detailed

Usage:
  python3 coverage.py check  --map M --inventory I --repo .
  python3 coverage.py report --map M --inventory I --repo . --level high|detailed --out tables.md --metrics metrics.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

TYPES = ("positive", "negative", "edge")
PRIORITIES = ("High", "Medium", "Low")
COUNTING = {"active", "only"}                    # test statuses that can provide coverage
REF = re.compile(r"^(?P<file>[^#:]+?)(?::(?P<line>\d+)(?:-(?P<end>\d+))?)?$")


def pct(num, den):
    return None if den == 0 else round(100.0 * num / den, 1)


def fmt_pct(v):
    return "n/a" if v is None else f"{v:.1f}%"


def classify_use_case(scenarios):
    """Overall status of one use case from its scenarios' static coverage.

    scenarios: list of {"type": "positive"|"negative"|"edge", "covered": bool}.
               Every use case has at least one positive scenario (check() enforces it).
    Returns "Full", "Partial" or "None".

    This rule decides what "fully covered" means in every report, so it is a QA policy choice:
      - strict:     Full only when every identified scenario is covered
      - risk-based: Full when every positive and every negative scenario is covered (edge gaps leave it Full but are
                    still listed as gaps)
    and whether a use case with only negative/edge tests (main flow untested) counts as Partial or None.
    """
    # Strict policy (references/coverage-method.md §4): Full needs every identified scenario covered, edge cases
    # included; any coverage short of that is Partial, even when the untested part is the main success path.
    covered = [s["covered"] for s in scenarios]
    if covered and all(covered):
        return "Full"
    return "Partial" if any(covered) else "None"


def parse_ref(ref):
    m = REF.match(str(ref).strip())
    if not m:
        return None, None, None
    return m.group("file"), int(m.group("line")) if m.group("line") else None, int(m.group("end")) if m.group("end") else None


class Checker:
    def __init__(self, repo):
        self.repo = Path(repo).resolve()
        self.errors, self.warnings = [], []
        self._lines = {}

    def lines(self, f):
        if f not in self._lines:
            p = (self.repo / f)
            try:
                self._lines[f] = p.read_text(encoding="utf-8", errors="replace").count("\n") + 1 if p.is_file() else None
            except OSError:
                self._lines[f] = None
        return self._lines[f]

    def ref(self, ref, where):
        """A file:line citation must point at an existing file and a line inside it."""
        f, line, end = parse_ref(ref)
        if not f:
            self.errors.append(f"{where}: citation `{ref}` is not `path` or `path:line`")
            return False
        n = self.lines(f)
        if n is None:
            self.errors.append(f"{where}: cited file `{f}` does not exist")
            return False
        if line and (line < 1 or line > n or (end and end > n)):
            self.errors.append(f"{where}: `{ref}` is outside `{f}` ({n} lines)")
            return False
        return True


def resolve_tests(inv):
    by = {}
    for t in inv["tests"]:
        by[t["id"]] = t
        by[t["key"]] = t
        by[f"{t['file']}:{t['line']}"] = t
    return by


def evaluate(cmap, inv, repo):
    ck = Checker(repo)
    tests = resolve_tests(inv)
    areas = {a["id"]: a for a in cmap.get("areas", [])}
    if len(areas) != len(cmap.get("areas", [])):
        ck.errors.append("areas: duplicate area id")
    seen_uc, seen_sc = set(), set()
    linked = {}                                   # test id -> [scenario ids]
    ucs = []
    for uc in cmap.get("use_cases", []):
        uid = uc.get("id", "?")
        w = f"use case {uid}"
        if uid in seen_uc:
            ck.errors.append(f"{w}: duplicate id")
        seen_uc.add(uid)
        if uc.get("area") not in areas:
            ck.errors.append(f"{w}: area `{uc.get('area')}` is not declared in `areas`")
        if uc.get("priority") not in PRIORITIES:
            ck.errors.append(f"{w}: priority must be one of {PRIORITIES}")
        src = uc.get("source") or {}
        if not src.get("ref"):
            ck.errors.append(f"{w}: needs `source.ref` (the README line that documents it)")
        else:
            ck.ref(src["ref"], f"{w} source")
        for r in uc.get("implementation", []):
            ck.ref(r, f"{w} implementation")
        if not uc.get("implementation"):
            ck.warnings.append(f"{w}: no `implementation` citation; the use case may be documented but not implemented")
        scs = uc.get("scenarios", [])
        if not any(s.get("type") == "positive" for s in scs):
            ck.errors.append(f"{w}: needs at least one positive (main success) scenario")
        out_sc = []
        for s in scs:
            sid = s.get("id", "?")
            ws = f"scenario {sid}"
            if sid in seen_sc:
                ck.errors.append(f"{ws}: duplicate id")
            seen_sc.add(sid)
            if s.get("type") not in TYPES:
                ck.errors.append(f"{ws}: type must be one of {TYPES}")
            ev = s.get("evidence", [])
            if s.get("type") in ("negative", "edge"):
                if not ev:
                    ck.errors.append(f"{ws}: a {s.get('type')} scenario must cite the code that handles it (`evidence`: [\"file:line\"]); "
                                     "scenarios without implementation evidence are not counted")
            for r in ev:
                ck.ref(r, ws)
            counting, other = [], []
            for link in s.get("tests", []):
                tref = link.get("test") if isinstance(link, dict) else link
                link = link if isinstance(link, dict) else {"test": tref}
                t = tests.get(tref)
                if not t:
                    ck.errors.append(f"{ws}: test `{tref}` is not in the inventory")
                    continue
                linked.setdefault(t["id"], []).append(sid)
                reason = None
                kind = link.get("kind", "verifies")
                if kind not in ("verifies", "incidental"):
                    ck.errors.append(f"{ws}: link kind must be `verifies` or `incidental`, got `{kind}`")
                if t["status"] not in COUNTING:
                    reason = f"test is {t['status']}"
                elif kind != "verifies":
                    reason = "exercises the flow but does not assert this outcome"
                elif t["assertions"] == 0 and not link.get("assertion_evidence"):
                    reason = "no direct assertion and no `assertion_evidence` for a helper that asserts"
                    ck.warnings.append(f"{ws}: {t['id']} has no direct assertion; add `assertion_evidence` (file:line of the "
                                       "helper's expect) or it does not count")
                if link.get("assertion_evidence"):
                    ck.ref(link["assertion_evidence"], f"{ws} assertion_evidence")
                entry = {"id": t["id"], "file": t["file"], "line": t["line"], "title": t["title"], "status": t["status"],
                         "execution": t.get("execution", "not-run"), "why": link.get("why", "")}
                (other if reason else counting).append({**entry, **({"not_counted": reason} if reason else {})})
            ex = [c["execution"] for c in counting]
            execution = ("passed" if "passed" in ex else "flaky" if "flaky" in ex else "failed" if "failed" in ex
                         else "skipped" if "skipped" in ex else "not-run")
            out_sc.append({"id": sid, "type": s.get("type"), "title": s.get("title", ""), "evidence": ev,
                           "covered": bool(counting), "tests": counting, "not_counted": other,
                           "execution": execution if counting else None})
        ucs.append({"id": uid, "area": uc.get("area"), "title": uc.get("title", ""), "priority": uc.get("priority"),
                    "source": src.get("ref"), "implementation": uc.get("implementation", []), "scenarios": out_sc})
    for u in cmap.get("undocumented", []):
        for r in u.get("evidence", []):
            ck.ref(r, f"undocumented `{u.get('title', '?')}`")
    if not ucs:
        ck.errors.append("use_cases: the map has no use cases")
    return ck, areas, ucs, linked


def priority_of(uc, sc):
    """P1/P2/P3 for an uncovered scenario: business priority first, then main flow before error paths before edges."""
    p, t = uc["priority"], sc["type"]
    if (p == "High" and t in ("positive", "negative")) or (p == "Medium" and t == "positive"):
        return "P1"
    if p == "High" or (p == "Medium" and t == "negative") or (p == "Low" and t == "positive"):
        return "P2"
    return "P3"


def metrics(cmap, inv, areas, ucs, linked):
    for uc in ucs:
        uc["status"] = classify_use_case([{"type": s["type"], "covered": s["covered"]} for s in uc["scenarios"]])
    all_sc = [(uc, s) for uc in ucs for s in uc["scenarios"]]
    has_exec = bool(inv.get("execution_source"))

    def block(pairs, uc_list):
        n = len(pairs)
        cov = sum(1 for _, s in pairs if s["covered"])
        b = {"use_cases": len(uc_list),
             "full": sum(u["status"] == "Full" for u in uc_list),
             "partial": sum(u["status"] == "Partial" for u in uc_list),
             "none": sum(u["status"] == "None" for u in uc_list),
             "scenarios": n, "covered": cov, "coverage_pct": pct(cov, n),
             "use_case_full_pct": pct(sum(u["status"] == "Full" for u in uc_list), len(uc_list))}
        if has_exec:
            passing = sum(1 for _, s in pairs if s["covered"] and s["execution"] == "passed")
            b.update({"covered_passing": passing, "executed_passing_pct": pct(passing, n),
                      "covered_failing": sum(1 for _, s in pairs if s["covered"] and s["execution"] in ("failed", "flaky")),
                      "covered_not_executed": sum(1 for _, s in pairs if s["covered"] and s["execution"] in ("not-run", "skipped"))})
        return b

    m = {"commit": inv.get("commit"), "readme": cmap.get("readme", {}), "overall": block(all_sc, ucs),
         "by_area": {}, "by_type": {}, "by_priority": {}, "execution_source": inv.get("execution_source")}
    for aid, a in areas.items():
        u = [x for x in ucs if x["area"] == aid]
        m["by_area"][aid] = {"name": a.get("name", aid), **block([(x, s) for x in u for s in x["scenarios"]], u)}
    for t in TYPES:
        pairs = [(u, s) for u, s in all_sc if s["type"] == t]
        m["by_type"][t] = {"scenarios": len(pairs), "covered": sum(s["covered"] for _, s in pairs),
                           "coverage_pct": pct(sum(s["covered"] for _, s in pairs), len(pairs))}
    for p in PRIORITIES:
        u = [x for x in ucs if x["priority"] == p]
        m["by_priority"][p] = block([(x, s) for x in u for s in x["scenarios"]], u)
    rank = {"P1": 0, "P2": 1, "P3": 2}
    gaps = [{"priority": priority_of(u, s), "use_case": u["id"], "use_case_title": u["title"], "area": u["area"],
             "scenario": s["id"], "type": s["type"], "title": s["title"], "evidence": s["evidence"],
             "partial_tests": [c["id"] + f" ({c['not_counted']})" for c in s["not_counted"]]}
            for u, s in all_sc if not s["covered"]]
    gaps.sort(key=lambda g: (rank[g["priority"]], PRIORITIES.index(next(u["priority"] for u in ucs if u["id"] == g["use_case"])),
                             TYPES.index(g["type"]), g["scenario"]))
    m["gaps"] = gaps
    m["unmapped_tests"] = [{"id": t["id"], "file": t["file"], "line": t["line"], "title": t["title"], "status": t["status"]}
                           for t in inv["tests"] if t["id"] not in linked and t["status"] in COUNTING]
    m["inactive_tests"] = [{"id": t["id"], "file": t["file"], "line": t["line"], "title": t["title"], "status": t["status"]}
                           for t in inv["tests"] if t["status"] not in COUNTING]
    m["undocumented"] = cmap.get("undocumented", [])
    m["inventory"] = inv.get("summary", {})
    m["use_cases"] = ucs
    return m


# ---------- rendering ----------

def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def tref(t):
    return f"{t['id']} `{t['file']}:{t['line']}`"


def render(m, level):
    o, ex = m["overall"], m["execution_source"]
    md = ["## Coverage summary", ""]
    rows = [["Functional coverage (scenarios covered by an asserting, active test)", fmt_pct(o["coverage_pct"]), f"{o['covered']} / {o['scenarios']} scenarios"],
            ["Use cases fully covered", fmt_pct(o["use_case_full_pct"]), f"{o['full']} / {o['use_cases']}"],
            ["Use cases partially covered", "", f"{o['partial']} / {o['use_cases']}"],
            ["Use cases not covered", "", f"{o['none']} / {o['use_cases']}"]]
    if ex:
        rows.append(["Executed and passing (from test results)", fmt_pct(o["executed_passing_pct"]), f"{o['covered_passing']} / {o['scenarios']} scenarios"])
    else:
        rows.append(["Executed and passing", "not measured", "no test results supplied: coverage above is static (documented) only"])
    md += [table(["Metric", "Value", "Basis"], rows), ""]
    inv = m["inventory"]
    md += [f"Test inventory: {inv.get('tests', 0)} Playwright test(s) ("
           f"{', '.join(f'{n} {k}' for k, n in sorted(inv.get('by_status', {}).items(), key=lambda kv: -kv[1])) or 'none'}); "
           f"{len(m['unmapped_tests'])} active test(s) not mapped to any documented use case. Commit `{(m['commit'] or 'unknown')[:12]}`.", ""]
    if ex:
        md += [f"Execution results: `{ex['file']}` ({ex['format']}), run at {ex['ran_at']} ({ex['ran_at_source']}); "
               f"{ex['matched']}/{ex['entries']} results matched to tests" +
               ("; **older than the HEAD commit, so they may not reflect the current code**" if ex.get("older_than_head") else "") + ".", ""]

    md += ["## Coverage by functional area", ""]
    hdr = ["Area", "Use cases", "Full", "Partial", "None", "Scenarios covered", "Coverage"] + (["Executed & passing"] if ex else [])
    rows = []
    for aid, a in sorted(m["by_area"].items(), key=lambda kv: (kv[1]["coverage_pct"] if kv[1]["coverage_pct"] is not None else 101)):
        rows.append([f"{a['name']} ({aid})", a["use_cases"], a["full"], a["partial"], a["none"], f"{a['covered']} / {a['scenarios']}",
                     fmt_pct(a["coverage_pct"])] + ([fmt_pct(a.get("executed_passing_pct"))] if ex else []))
    md += [table(hdr, rows), "", "## Coverage by scenario type", ""]
    md += [table(["Type", "Scenarios", "Covered", "Coverage"],
                 [[t, v["scenarios"], v["covered"], fmt_pct(v["coverage_pct"])] for t, v in m["by_type"].items()]), ""]
    md += ["## Coverage by use case priority", ""]
    md += [table(["Priority", "Use cases", "Full", "Partial", "None", "Coverage"],
                 [[p, v["use_cases"], v["full"], v["partial"], v["none"], fmt_pct(v["coverage_pct"])] for p, v in m["by_priority"].items() if v["use_cases"]]), ""]
    weak = [(aid, a) for aid, a in m["by_area"].items() if a["partial"] or a["none"]]
    md += ["## Areas with missing or partial coverage", ""]
    if weak:
        for aid, a in weak:
            names = [f"{u['id']} {u['title']} ({u['status']})" for u in m["use_cases"] if u["area"] == aid and u["status"] != "Full"]
            md.append(f"- **{a['name']}** ({fmt_pct(a['coverage_pct'])}): " + "; ".join(names))
    else:
        md.append("None: every use case is fully covered.")
    md.append("")

    gaps = m["gaps"]
    if level == "high":
        md += ["## Top coverage gaps", ""]
        md += [table(["Priority", "Use case", "Missing scenario", "Type"],
                     [[g["priority"], f"{g['use_case']} {g['use_case_title']}", f"{g['scenario']} {g['title']}", g["type"]] for g in gaps[:10]])
               if gaps else "No gaps.", ""]
        if len(gaps) > 10:
            md += [f"{len(gaps) - 10} more gap(s) in the detailed report.", ""]
        return "\n".join(md)

    # ----- detailed -----
    md += ["## Use case coverage", "",
           "*Tests* lists every Playwright test that counts for the use case; tests linked to it that do not count "
           "(inactive, incidental or without an assertion) follow under *not counted*. The RTM shows which scenario each covers.", ""]

    def uc_tests(u):
        counted, other = {}, {}
        for s in u["scenarios"]:
            for t in s["tests"]:
                counted[t["id"]] = t
            for t in s["not_counted"]:
                other[t["id"]] = t
        short = lambda t: f"{t['id']} `{Path(t['file']).name}:{t['line']}`"
        cell_ = "<br>".join(short(counted[k]) for k in sorted(counted)) or "—"
        rest = [short(other[k]) for k in sorted(other) if k not in counted]
        return cell_ + (f"<br>*not counted:* {', '.join(rest)}" if rest else "")
    rows = []
    for u in m["use_cases"]:
        by = {t: [s for s in u["scenarios"] if s["type"] == t] for t in TYPES}
        rows.append([u["id"], u["title"], m["by_area"][u["area"]]["name"], u["priority"], u["status"]] +
                    [f"{sum(s['covered'] for s in by[t])}/{len(by[t])}" if by[t] else "-" for t in TYPES] +
                    [uc_tests(u), u["source"]])
    md += [table(["ID", "Use case", "Area", "Priority", "Status", "Positive", "Negative", "Edge", "Tests", "Documented at"], rows), ""]

    md += ["## Requirements traceability matrix", "",
           "Use case → scenario → test case. *Static* is the documented coverage from the test code; *Last run* is the result "
           "from the supplied test results, or `not run` when none were supplied.", ""]
    rows = []
    for u in m["use_cases"]:
        for s in u["scenarios"]:
            tests = "<br>".join(tref(t) for t in s["tests"]) or "—"
            notc = "<br>".join(f"{tref(t)}: not counted, {t['not_counted']}" for t in s["not_counted"])
            rows.append([u["id"], f"{s['id']} ({s['type']})", s["title"], tests + (f"<br>{notc}" if notc else ""),
                         "Covered" if s["covered"] else ("Partial evidence" if s["not_counted"] else "Not covered"),
                         (s["execution"] or "—") if ex else "not run", ", ".join(f"`{e}`" for e in s["evidence"]) or "—"])
    md += [table(["Use case", "Scenario", "Description", "Test case(s)", "Static", "Last run", "Code evidence"], rows), ""]

    md += ["## Prioritized gaps (tests to add)", ""]
    md += [table(["#", "Priority", "Use case", "Scenario to test", "Type", "Code to exercise", "Existing partial tests"],
                 [[i, g["priority"], f"{g['use_case']} {g['use_case_title']}", f"{g['scenario']} {g['title']}", g["type"],
                   ", ".join(f"`{e}`" for e in g["evidence"]) or "—", "; ".join(g["partial_tests"]) or "—"]
                  for i, g in enumerate(gaps, 1)]) if gaps else "No gaps.", ""]

    md += ["## Tests not mapped to a documented use case", ""]
    md += [table(["Test", "Title", "Status"], [[tref(t), t["title"], t["status"]] for t in m["unmapped_tests"]])
           if m["unmapped_tests"] else "None.", ""]
    md += ["## Inactive tests (skipped, fixme, expected-fail, conditional skip)", "",
           "These never count as coverage.", ""]
    md += [table(["Test", "Title", "Status"], [[tref(t), t["title"], t["status"]] for t in m["inactive_tests"]])
           if m["inactive_tests"] else "None.", ""]
    md += ["## Functionality in the code but not in the README", "",
           "Not part of the coverage denominator: the README is the test basis. Document these (then re-run) or confirm they are out of scope.", ""]
    md += [table(["Functionality", "Evidence", "Tested by"],
                 [[u.get("title", ""), ", ".join(f"`{e}`" for e in u.get("evidence", [])), ", ".join(u.get("tests", [])) or "—"]
                  for u in m["undocumented"]]) if m["undocumented"] else "None found.", ""]
    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("check", "report"))
    ap.add_argument("--map", required=True)
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--level", choices=("high", "detailed"), default="high")
    ap.add_argument("--out")
    ap.add_argument("--metrics")
    a = ap.parse_args()
    cmap = json.loads(Path(a.map).read_text(encoding="utf-8"))
    inv = json.loads(Path(a.inventory).read_text(encoding="utf-8"))
    ck, areas, ucs, linked = evaluate(cmap, inv, a.repo)
    for w in ck.warnings:
        print(f"WARN  {w}", file=sys.stderr)
    for e in ck.errors:
        print(f"ERROR {e}", file=sys.stderr)
    if ck.errors:
        print(f"{len(ck.errors)} error(s): fix the coverage map; no metrics computed.", file=sys.stderr)
        return 2
    if a.command == "check":
        print(f"OK: {len(ucs)} use case(s), {sum(len(u['scenarios']) for u in ucs)} scenario(s), {len(ck.warnings)} warning(s)")
        return 0
    m = metrics(cmap, inv, areas, ucs, linked)
    m["warnings"] = ck.warnings
    md = render(m, a.level)
    if a.metrics:
        Path(a.metrics).write_text(json.dumps(m, indent=2), encoding="utf-8")
    if a.out:
        Path(a.out).write_text(md + "\n", encoding="utf-8")
        o = m["overall"]
        print(f"Functional coverage {fmt_pct(o['coverage_pct'])} ({o['covered']}/{o['scenarios']} scenarios); "
              f"use cases Full {o['full']}, Partial {o['partial']}, None {o['none']}; {len(m['gaps'])} gap(s) -> {a.out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
