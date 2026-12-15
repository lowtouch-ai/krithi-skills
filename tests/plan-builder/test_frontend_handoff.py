#!/usr/bin/env python3
"""Contract test: plan-builder hands UI tickets to frontend-design instead of acting on FRONTEND.md
itself.

plan-builder's hard rules forbid reading source code or writing anything before "build it" is
approved (step 0-7), so there is no script in plan-builder that touches FRONTEND.md to exercise
here; the behaviour lives in the prose contract in SKILL.md and task-type-modules.md. This test
asserts that contract: step 5b only checks for existence (never opens the file, never scans, never
writes), and step 10 hands the actual standard-reading, asking and writing over to the
frontend-design skill. Run: python3 tests/plan-builder/test_frontend_handoff.py
"""
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
skill_md = (root / "skills/plan-builder/SKILL.md").read_text()
modules_md = (root / "skills/plan-builder/references/task-type-modules.md").read_text()
problems = []


def expect(cond, msg, detail=""):
    if not cond:
        problems.append(msg + (f" ({detail})" if detail else ""))


def section(text, heading_pattern, next_heading_pattern=r"\n#"):
    m = re.search(heading_pattern, text)
    assert m, f"heading not found: {heading_pattern}"
    rest = text[m.end():]
    n = re.search(next_heading_pattern, rest)
    return rest[: n.start()] if n else rest


hard_rules = section(skill_md, r"## Hard rules\n", r"\n## ")
step5b = section(skill_md, r"### 5b\. Light repo context", r"\n### ")
step10 = section(skill_md, r"### 10\. Act on the answer", r"\n## ")
ui_module = section(modules_md, r"## ui-accessibility\n", r"\n## ")

# --- hard rule 8: FRONTEND.md is allowed to be checked for existence, but reading source is still banned
expect("FRONTEND.md" in hard_rules, "hard rule 8 must mention FRONTEND.md")
expect("never its content" in hard_rules or "existence" in hard_rules,
       "hard rule 8 must make clear only existence is checked, not content", hard_rules)
expect("Never read, grep or list source code" in hard_rules,
       "hard rule 8 must still forbid reading source code")

# --- step 5b: existence check only, no scanning, no opening/reading, no writing
expect("FRONTEND.md" in step5b, "step 5b must mention FRONTEND.md")
expect("do not open" in step5b.lower() or "not open" in step5b.lower(),
       "step 5b must say the file itself is not opened", step5b)
expect("scan the" not in step5b.lower() and "scans the" not in step5b.lower(),
       "step 5b must not instruct plan-builder to scan the codebase itself", step5b)
expect("Open question" in step5b, "step 5b must route a missing file to Open questions", step5b)

# --- hard rule 1: the "no writes before approval" guarantee still covers FRONTEND.md
expect("only things written are" in hard_rules,
       "hard rule 1 must still state the only things written before approval", hard_rules)

# --- step 10: hands the actual work to frontend-design, including its own Step 0
expect("frontend-design" in step10, "step 10 must name the frontend-design skill")
expect("Step 0" in step10, "step 10 must say frontend-design runs its own Step 0 (the ask/scan/write flow)", step10)
expect(re.search(r"hand(s|ed|ing)?\b.*frontend-design|frontend-design\b.*hand", step10, re.I),
       "step 10 must describe handing the UI-touching part of the build over, not doing it inline", step10)

# --- the ui-accessibility module must point at FRONTEND.md and frontend-design without implying
#     plan-builder itself opens, scans or writes it
expect("FRONTEND.md" in ui_module, "ui-accessibility module must mention FRONTEND.md")
expect("existence check only" in ui_module or "do not open" in ui_module.lower(),
       "ui-accessibility module must make clear it is an existence check only", ui_module)
expect("frontend-design" in ui_module, "ui-accessibility module must name frontend-design as the one that establishes the standard")

# --- the existing script-based plan-builder smoke test must still pass; run it as part of this suite
import subprocess
smoke = root / "tests/plan-builder/test_plan_builder.py"
r = subprocess.run([sys.executable, str(smoke)], capture_output=True, text=True)
expect(r.returncode == 0, "existing plan-builder smoke test must still pass", r.stdout + r.stderr)

if problems:
    print(f"{len(problems)} problem(s):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
