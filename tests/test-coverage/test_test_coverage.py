#!/usr/bin/env python3
"""Offline tests for test-coverage's scripts: a temp git repo with a generated README, Playwright specs (TS and
pytest-playwright), a synthetic Playwright JSON report and JUnit XML. No network, no browser.
Run: python3 tests/test-coverage/test_test_coverage.py"""
import importlib.util, json, os, subprocess, sys, tempfile, time
from pathlib import Path

root = Path(__file__).resolve().parents[2]
S = root / "skills/test-coverage/scripts"
tmp = Path(tempfile.mkdtemp())
problems = []


def expect(cond, msg):
    if not cond:
        problems.append(msg)


def py(script, *a, cwd=None):
    r = subprocess.run([sys.executable, str(S / script), *map(str, a)], capture_output=True, text=True, cwd=cwd)
    try:
        j = json.loads(r.stdout)
    except ValueError:
        j = {}
    return r, j


def g(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
                          check=True, capture_output=True, text=True).stdout.strip()


def write(repo, rel, text):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


# ---------- fixture repository ----------
repo = tmp / "shop"
repo.mkdir()
g(repo, "init", "-q")
write(repo, "package.json", json.dumps({"name": "shop", "devDependencies": {"@playwright/test": "^1.48.0"}}))
write(repo, "src/api/auth.ts", "export function login(u, p) {\n  if (!u) throw new Error('email required');\n"
      "  if (p.length < 8) throw new Error('too short');\n  return true;\n}\n")
write(repo, "src/api/cart.ts", "export function add(qty) {\n  if (qty > 99) throw new Error('max 99');\n  return qty;\n}\n")
write(repo, "playwright.config.ts", "import { defineConfig } from '@playwright/test';\nexport default defineConfig({ testDir: './e2e', "
      "use: { baseURL: 'http://localhost:3000' }, projects: [{ name: 'chromium' }] });\n")
write(repo, "e2e/auth.spec.ts", """import { test, expect } from '@playwright/test';
// test('commented out', async () => {});
test.describe('Login', () => {
  test('signs in with valid credentials @smoke', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill('a@b.co');
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page).toHaveURL('/dashboard');
  });
  test('rejects a short password', async ({ page }) => {
    await page.goto('/login');
    const msg = "test('not a real test')";
    await expect(page.getByText('too short')).toBeVisible();
  });
  test.skip('locks the account', async ({ page }) => {
    await page.goto('/login');
  });
  test('only navigates', async ({ page }) => {
    await page.goto('/login');
  });
});
test.describe.skip('Legacy', () => {
  test('old flow', async ({ page }) => { await expect(page).toHaveTitle('x'); });
});
""")
write(repo, "e2e/cart.spec.ts", """import { test, expect } from '@playwright/test';
test('adds an item', async ({ page, request }) => {
  test.skip(process.env.CI === 'true', 'flaky on CI');
  const r = await request.post('/api/cart', { data: { qty: 1 } });
  expect(r.ok()).toBeTruthy();
});
test('rejects quantity over 99', async ({ request }) => {
  await test.step('post 100', async () => {
    const r = await request.post('/api/cart', { data: { qty: 100 } });
    expect(r.status()).toBe(400);
  });
});
""")
write(repo, "tests/e2e/test_search.py", """import pytest
from playwright.sync_api import Page, expect

def test_search_finds_item(page: Page):
    page.goto("/search?q=shoe")
    expect(page.get_by_role("heading")).to_have_text("Results")

@pytest.mark.skip(reason="wip")
def test_search_empty(page: Page):
    page.goto("/search?q=")
""")
write(repo, "src/unit.test.ts", "import { describe, it, expect } from 'vitest';\nit('unit', () => { expect(1).toBe(1); });\n")

# ---------- readme_gate ----------
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(r.returncode == 2 and j.get("status") == "missing", f"no README must be `missing` (exit 2): {r.returncode} {j.get('status')}")
steps = j.get("next_steps", [])
expect(j.get("readme_generator_installed") is False and steps[:1] == [
    "$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/repo-readme-generator"],
    f"blocked without the generator: install it first: {steps}")
expect(any(s_.startswith("$repo-readme-generator create") for s_ in steps) and steps[-1].startswith("$test-coverage"),
       f"next steps: create the README, then re-run the assessment: {steps}")
expect(not list(repo.rglob("readme-gate.json")), "a blocked gate must not write into the repository")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", root / "skills/repo-readme-generator")
expect(j.get("readme_generator_installed") is True and not any("skill-installer" in s_ for s_ in j.get("next_steps", [])),
       f"with the generator installed, no install step: {j.get('next_steps')}")
write(repo, "readme.md", "# shop\n")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(j.get("status") == "missing" and "exactly README.md" in " ".join(j.get("reasons", [])), "a lower-case readme.md must be called out")
(repo / "readme.md").unlink()
write(repo, "README.md", "# shop\n\nUsers sign in.\n")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(r.returncode == 2 and j.get("status") == "not-generated", f"README without footer must be `not-generated`: {j.get('status')}")
g(repo, "add", "-A"); g(repo, "commit", "-qm", "app")
sha = g(repo, "rev-parse", "HEAD")
readme = ("# shop\n\n## Project Overview\n\nUsers sign in with email and password.\n\nUsers add items to the cart.\n\n"
          "Users search the catalogue.\n\n" + f"<!-- repo-readme-generator: commit={sha} date=2026-12-01 -->\n")
write(repo, "README.md", readme)
g(repo, "add", "-A"); g(repo, "commit", "-qm", "docs: readme")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(r.returncode == 0 and j.get("status") == "current", f"README-only commit after footer must stay `current`: {j}")
expect("not installed" in (j.get("drift_check") or ""), "missing repo-readme-generator must be reported, not silently skipped")
write(repo, "e2e/extra.spec.ts", "import { test } from '@playwright/test';\n")
g(repo, "add", "-A"); g(repo, "commit", "-qm", "test only")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(j.get("status") == "current", "a test-only change must not make the README stale")
write(repo, "src/api/orders.ts", "export const x = 1;\n")
g(repo, "add", "-A"); g(repo, "commit", "-qm", "orders")
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", tmp / "nowhere")
expect(r.returncode == 1 and j.get("status") == "stale" and "src/api/orders.ts" in j.get("functional_changes_since_footer", []),
       f"a source change after the footer must make it `stale`: {j.get('status')} {j.get('functional_changes_since_footer')}")
# with the real repo-readme-generator installed alongside, the drift check runs
r, j = py("readme_gate.py", "--repo", repo, "--readme-skill", root / "skills/repo-readme-generator")
expect((j.get("drift_check") or "").startswith("ran "), f"drift check should run when repo-readme-generator is available: {j.get('drift_check')}")
expect(j.get("drift"), "drift should be found (src/ and e2e/ are not mentioned in the README)")
(repo / "e2e/extra.spec.ts").unlink(); (repo / "src/api/orders.ts").unlink()
g(repo, "add", "-A"); g(repo, "commit", "-qm", "cleanup")

# ---------- inventory_tests ----------
r, inv = py("inventory_tests.py", "--repo", repo)
expect(r.returncode == 0, f"inventory failed: {r.stderr[-400:]}")
tests = {t["title"]: t for t in inv.get("tests", [])}
expect("unit" not in tests, "a vitest unit test must not be inventoried as Playwright")
expect("commented out" not in tests and "not a real test" not in tests, "tests inside comments or strings must be ignored")
want = {"signs in with valid credentials @smoke", "rejects a short password", "locks the account", "only navigates", "old flow",
        "adds an item", "rejects quantity over 99", "test_search_finds_item", "test_search_empty"}
expect(set(tests) == want, f"inventory titles: missing {want - set(tests)}, extra {set(tests) - want}")
if set(tests) == want:
    s = tests["signs in with valid credentials @smoke"]
    expect(s["describe"] == ["Login"] and s["status"] == "active" and s["assertions"] == 1 and s["line"] == 4,
           f"sign-in test facts: {s}")
    expect(s["gotos"] == ["/login"] and "@smoke" in s["tags"] and "role:button 'Sign in'" in s["locators"], f"sign-in details: {s}")
    expect(s["key"] == "e2e/auth.spec.ts::Login > signs in with valid credentials @smoke", f"stable key: {s['key']}")
    expect(tests["locks the account"]["status"] == "skipped", "test.skip(title) is skipped")
    expect(tests["old flow"]["status"] == "skipped", "a test inside describe.skip is skipped")
    expect(tests["adds an item"]["status"] == "conditional-skip", "test.skip(condition) inside a body is a conditional skip")
    expect(tests["only navigates"]["assertions"] == 0, "a test without expect has 0 assertions")
    q = tests["rejects quantity over 99"]
    expect(q["steps"] == ["post 100"] and q["api_calls"] == ["POST /api/cart"] and q["assertions"] == 1, f"step/api facts: {q}")
    expect(tests["test_search_finds_item"]["assertions"] == 1 and tests["test_search_finds_item"]["gotos"] == ["/search?q=shoe"],
           f"pytest-playwright facts: {tests['test_search_finds_item']}")
    expect(tests["test_search_empty"]["status"] == "skipped", "@pytest.mark.skip is skipped")
    expect([t["id"] for t in inv["tests"]] == [f"T-{i:03d}" for i in range(1, 10)], "ids are sequential by file and line")
expect(inv.get("execution_source") is None and all("execution" not in t for t in inv.get("tests", [])),
       "without --results there must be no execution data at all")

# execution results: Playwright JSON (two projects, worst wins) and JUnit
time.sleep(1.1)
pw = {"config": {"rootDir": str(repo / "e2e")}, "stats": {"startTime": "2020-01-01T00:00:00.000Z"},
      "suites": [{"title": "auth.spec.ts", "file": "auth.spec.ts", "specs": [], "suites": [{"title": "Login", "file": "auth.spec.ts", "specs": [
          {"title": "signs in with valid credentials @smoke", "file": "auth.spec.ts", "line": 4,
           "tests": [{"projectName": "chromium", "status": "expected"}, {"projectName": "firefox", "status": "expected"}]},
          {"title": "rejects a short password", "file": "auth.spec.ts", "line": 10,
           "tests": [{"projectName": "chromium", "status": "expected"}, {"projectName": "firefox", "status": "unexpected"}]}]}]},
                 {"title": "cart.spec.ts", "file": "cart.spec.ts", "specs": [
          {"title": "rejects quantity over 99", "file": "cart.spec.ts", "line": 7, "tests": [{"status": "flaky"}]}]}]}
write(tmp, "results.json", json.dumps(pw))
r, inv2 = py("inventory_tests.py", "--repo", repo, "--results", tmp / "results.json")
ex = {t["title"]: t.get("execution") for t in inv2.get("tests", [])}
expect(ex.get("signs in with valid credentials @smoke") == "passed", f"passed in both projects: {ex}")
expect(ex.get("rejects a short password") == "failed", f"failed in one project must be failed: {ex}")
expect(ex.get("rejects quantity over 99") == "flaky", f"flaky: {ex}")
expect(ex.get("only navigates") == "not-run", "a test with no result is not-run")
es = inv2.get("execution_source") or {}
expect(es.get("matched") == 3 and es.get("older_than_head") is True, f"results from 2020 must be older than HEAD: {es}")
write(tmp, "junit.xml", '<testsuites><testsuite name="s" timestamp="2099-01-01T00:00:00">'
      '<testcase name="test_search_finds_item" classname="tests.e2e.test_search" file="tests/e2e/test_search.py" line="4"/>'
      '<testcase name="adds an item" file="e2e/cart.spec.ts" line="2"><skipped/></testcase></testsuite></testsuites>')
r, inv3 = py("inventory_tests.py", "--repo", repo, "--results", tmp / "junit.xml")
ex3 = {t["title"]: t.get("execution") for t in inv3.get("tests", [])}
expect(ex3.get("test_search_finds_item") == "passed" and ex3.get("adds an item") == "skipped", f"junit outcomes: {ex3}")
expect((inv3.get("execution_source") or {}).get("format") == "junit-xml", "junit format detected")
write(tmp, "evil.xml", '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><testsuites/>')
r, _ = py("inventory_tests.py", "--repo", repo, "--results", tmp / "evil.xml")
expect(r.returncode != 0 and "DOCTYPE" in r.stderr, "a results file with a DTD must be refused")

# ---------- coverage.py ----------
inv_path = tmp / "inv.json"
inv_path.write_text(json.dumps(inv2))
T = {t["title"]: t["id"] for t in inv2["tests"]}
cmap = {
    "readme": {"path": "README.md", "footer_commit": sha, "gate": "current"},
    "areas": [{"id": "AUTH", "name": "Authentication"}, {"id": "CART", "name": "Cart"}, {"id": "SRCH", "name": "Search"}],
    "use_cases": [
        {"id": "UC-AUTH-01", "area": "AUTH", "title": "Sign in", "priority": "High", "source": {"ref": "README.md:5"},
         "implementation": ["src/api/auth.ts:1"],
         "scenarios": [
             {"id": "UC-AUTH-01-P1", "type": "positive", "title": "valid sign in",
              "tests": [{"test": "e2e/auth.spec.ts::Login > signs in with valid credentials @smoke", "why": "expects /dashboard"}]},
             {"id": "UC-AUTH-01-N1", "type": "negative", "title": "short password", "evidence": ["src/api/auth.ts:3"],
              "tests": [{"test": T["rejects a short password"], "why": "expects 'too short'"}]},
             {"id": "UC-AUTH-01-N2", "type": "negative", "title": "missing email", "evidence": ["src/api/auth.ts:2"],
              "tests": [{"test": T["only navigates"], "why": "goes to login only"}, {"test": T["locks the account"]}]}]},
        {"id": "UC-CART-01", "area": "CART", "title": "Add to cart", "priority": "Medium", "source": {"ref": "README.md:7"},
         "implementation": ["src/api/cart.ts:1"],
         "scenarios": [
             {"id": "UC-CART-01-P1", "type": "positive", "title": "add one", "tests": [{"test": T["adds an item"]}]},
             {"id": "UC-CART-01-E1", "type": "edge", "title": "qty 100 rejected", "evidence": ["src/api/cart.ts:2"],
              "tests": [{"test": "e2e/cart.spec.ts:7"}]}]},
        {"id": "UC-SRCH-01", "area": "SRCH", "title": "Search", "priority": "Low", "source": {"ref": "README.md:9"},
         "implementation": [], "scenarios": [{"id": "UC-SRCH-01-P1", "type": "positive", "title": "finds items", "tests": []}]}],
    "undocumented": [{"title": "Orders API", "evidence": ["src/api/cart.ts:1"]}]}
map_path = tmp / "map.json"
map_path.write_text(json.dumps(cmap))
r, _ = py("coverage.py", "check", "--map", map_path, "--inventory", inv_path, "--repo", repo)
expect(r.returncode == 0, f"valid map must pass check: {r.stderr[-600:]}")
expect("UC-SRCH-01: no `implementation`" in r.stderr, "missing implementation must warn")

bad = json.loads(json.dumps(cmap))
bad["use_cases"][0]["source"]["ref"] = "README.md:999"
bad["use_cases"][0]["scenarios"][1]["evidence"] = []
bad["use_cases"][1]["scenarios"][0]["tests"] = [{"test": "T-999"}]
bad["use_cases"][2]["scenarios"][0]["type"] = "edge"
bad["use_cases"][2]["scenarios"][0]["evidence"] = ["src/nope.ts:1"]
bad["use_cases"][2]["area"] = "NOPE"
(tmp / "bad.json").write_text(json.dumps(bad))
r, _ = py("coverage.py", "check", "--map", tmp / "bad.json", "--inventory", inv_path, "--repo", repo)
for needle in ("outside `README.md`", "must cite the code", "`T-999` is not in the inventory", "needs at least one positive",
               "`src/nope.ts` does not exist", "area `NOPE`"):
    expect(needle in r.stderr, f"check must report: {needle!r}")
expect(r.returncode == 2, "an invalid map exits 2")

# classify_use_case: only the cases every sensible policy agrees on
cov = importlib.util.spec_from_file_location("coverage_mod", S / "coverage.py")
cm = importlib.util.module_from_spec(cov); cov.loader.exec_module(cm)
try:
    P, N, E = "positive", "negative", "edge"
    expect(cm.classify_use_case([{"type": P, "covered": True}, {"type": N, "covered": True}, {"type": E, "covered": True}]) == "Full",
           "all scenarios covered must be Full")
    expect(cm.classify_use_case([{"type": P, "covered": False}, {"type": N, "covered": False}]) == "None", "nothing covered must be None")
    expect(cm.classify_use_case([{"type": P, "covered": True}, {"type": N, "covered": False}]) == "Partial",
           "positive only, negative missing must be Partial")
    classified = True
except NotImplementedError:
    problems.append("classify_use_case() in skills/test-coverage/scripts/coverage.py is not implemented yet (TODO)")
    classified = False

if classified:
    out_md, met = tmp / "detailed.md", tmp / "metrics.json"
    r, _ = py("coverage.py", "report", "--level", "detailed", "--map", map_path, "--inventory", inv_path, "--repo", repo,
              "--out", out_md, "--metrics", met)
    expect(r.returncode == 0, f"report failed: {r.stderr[-500:]}")
    m = json.loads(met.read_text()) if met.exists() else {}
    o = m.get("overall", {})
    # counted: AUTH P1 (asserts), AUTH N1 (asserts), CART E1 (asserts). Not: N2 (no assertion / skipped), CART P1 (conditional
    # skip), SRCH P1 (no test). 3 / 6 = 50.0
    expect(o.get("scenarios") == 6 and o.get("covered") == 3 and o.get("coverage_pct") == 50.0, f"overall: {o}")
    expect(o.get("covered_passing") == 1 and o.get("covered_failing") == 2, f"execution split (P1 passed; N1 failed; E1 flaky): {o}")
    expect(m["by_type"]["edge"]["coverage_pct"] == 100.0 and m["by_type"]["positive"]["coverage_pct"] == 33.3, f"by type: {m.get('by_type')}")
    uc = {u["id"]: u for u in m["use_cases"]}
    expect(uc["UC-SRCH-01"]["status"] == "None", "a use case with no test is None")
    n2 = next(s for s in uc["UC-AUTH-01"]["scenarios"] if s["id"] == "UC-AUTH-01-N2")
    reasons = sorted(c["not_counted"] for c in n2["not_counted"])
    expect(not n2["covered"] and any("no direct assertion" in x for x in reasons) and any("skipped" in x for x in reasons),
           f"N2 must list why its tests do not count: {reasons}")
    gaps = [(g_["priority"], g_["scenario"]) for g_ in m["gaps"]]
    expect(gaps[0] == ("P1", "UC-AUTH-01-N2") and ("P1", "UC-CART-01-P1") in gaps and ("P2", "UC-SRCH-01-P1") in gaps,
           f"gap priorities: {gaps}")
    expect({t["title"] for t in m["unmapped_tests"]} == {"test_search_finds_item"}, f"unmapped active tests: {m['unmapped_tests']}")
    md = out_md.read_text() if out_md.exists() else ""
    uc_rows = {l.split("|")[1].strip(): l for l in md.splitlines() if l.startswith("| UC-") and l.count(" | ") == 9}
    auth = uc_rows.get("UC-AUTH-01", "")
    expect(f"{T['signs in with valid credentials @smoke']} `auth.spec.ts:4`" in auth and "*not counted:*" in auth
           and T["locks the account"] in auth.split("*not counted:*")[-1], f"UC-AUTH-01 Tests column: {auth}")
    expect("| — |" in uc_rows.get("UC-SRCH-01", ""), f"a use case with no tests shows — in Tests: {uc_rows.get('UC-SRCH-01')}")
    for needle in ("50.0%", "Requirements traceability matrix", "Prioritized gaps", "older than the HEAD commit",
                   "not counted, test is skipped", "Orders API", "Last run"):
        expect(needle in md, f"detailed report must contain {needle!r}")
    # high-level report without execution data says so and has no RTM
    inv_static = tmp / "inv_static.json"
    inv_static.write_text(json.dumps(inv))
    r, _ = py("coverage.py", "report", "--level", "high", "--map", map_path, "--inventory", inv_static, "--repo", repo, "--out", tmp / "high.md")
    hi = (tmp / "high.md").read_text() if (tmp / "high.md").exists() else ""
    expect("not measured" in hi and "static (documented) only" in hi, "static-only report must say execution was not measured")
    expect("Requirements traceability matrix" not in hi and "Top coverage gaps" in hi, "high-level report: gaps, no RTM")

# ---------- skill files ----------
skill = (root / "skills/test-coverage/SKILL.md").read_text()
expect(skill.startswith("---\nname: test-coverage\n"), "SKILL.md frontmatter name")
for f in ("scripts/readme_gate.py", "scripts/inventory_tests.py", "scripts/coverage.py", "references/coverage-method.md",
          "references/report-template.md", "agents/openai.yaml"):
    expect((root / "skills/test-coverage" / f).is_file(), f"missing {f}")
    expect(f.split("/")[-1] in skill or f.startswith("agents"), f"SKILL.md should mention {f}")
expect("claude" not in skill.lower(), "skills must not mention the model vendor")

if problems:
    print(f"FAIL ({len(problems)}):")
    for p in problems:
        print(f"  - {p}")
    sys.exit(1)
print("OK: test-coverage scripts")
