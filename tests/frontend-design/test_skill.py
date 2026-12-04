#!/usr/bin/env python3
"""Tests for frontend-design's Step 0 (the FRONTEND.md standard).

Covers the four cases SKILL.md's Step 0 describes: the file already exists, a link is given,
references are given, and a scan is approved (plus the approval gate and the no-overwrite guard
that make the scan and re-run cases safe). Run: python3 tests/frontend-design/test_skill.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
script = str(root / "skills/frontend-design/scripts/frontend_standard.py")
skill_md = (root / "skills/frontend-design/SKILL.md").read_text()
problems = []


def run(*a):
    return subprocess.run([sys.executable, script, *a], capture_output=True, text=True)


def expect(cond, msg, detail=""):
    if not cond:
        problems.append(msg + (f" ({detail})" if detail else ""))


def fresh_repo():
    d = Path(tempfile.mkdtemp())
    return d


# ---- Case 0: no file yet -> check reports absent
repo = fresh_repo()
r = run("check", "--root", str(repo))
j = json.loads(r.stdout)
expect(r.returncode == 0, "check on empty repo must exit 0", r.stdout + r.stderr)
expect(j == {"exists": False, "file": None, "path": None, "is_link_pointer": False, "link": None},
       "check on empty repo must report no file", json.dumps(j))

# ---- Case 1: the file already exists (FRONTEND.md wins over frontend-design.md)
repo = fresh_repo()
(repo / "FRONTEND.md").write_text("<!-- source: references, recorded: 2026-01-01 -->\nPalette: see design/tokens.css\n")
(repo / "frontend-design.md").write_text("ignored, FRONTEND.md should win\n")
j = json.loads(run("check", "--root", str(repo)).stdout)
expect(j["exists"] is True and j["file"] == "FRONTEND.md", "FRONTEND.md must win when both exist", json.dumps(j))
expect(j["is_link_pointer"] is False, "a plain standard file must not be reported as a link pointer", json.dumps(j))

# frontend-design.md alone is also recognized
repo2 = fresh_repo()
(repo2 / "frontend-design.md").write_text("Palette: see design/tokens.css\n")
j2 = json.loads(run("check", "--root", str(repo2)).stdout)
expect(j2["exists"] is True and j2["file"] == "frontend-design.md", "frontend-design.md alone must be recognized", json.dumps(j2))

# ---- Case 2: a link is given -> stored as a pointer, re-read each run (not copied)
repo = fresh_repo()
r = run("write", "--root", str(repo), "--source", "link", "--link", "https://design.example.com/standard")
j = json.loads(r.stdout)
expect(r.returncode == 0 and j["written"] is True, "writing a link-sourced standard must succeed", r.stdout)
j = json.loads(run("check", "--root", str(repo)).stdout)
expect(j["exists"] is True and j["is_link_pointer"] is True, "a link-sourced file must be detected as a pointer", json.dumps(j))
expect(j["link"] == "https://design.example.com/standard", "the recorded link must be read back exactly", json.dumps(j))
content = (repo / "FRONTEND.md").read_text()
expect("design.example.com" in content and len(content) < 400,
       "a link-sourced file must store the pointer, not a copy of the linked content", content)

# write --source link with no --link must be rejected
r = run("write", "--root", str(fresh_repo()), "--source", "link")
expect(r.returncode != 0, "writing source=link without --link must fail")

# ---- Case 3: references are given -> written verbatim
repo = fresh_repo()
refs = repo / "refs.txt"
refs.write_text("Primary color: #2a6df4\nType: Inter, 16px body minimum\n")
r = run("write", "--root", str(repo), "--source", "references", "--content-file", str(refs))
j = json.loads(r.stdout)
expect(r.returncode == 0 and j["written"] is True, "writing a references-sourced standard must succeed", r.stdout)
content = (repo / "FRONTEND.md").read_text()
expect("Primary color: #2a6df4" in content, "references content must be written verbatim", content)
j = json.loads(run("check", "--root", str(repo)).stdout)
expect(j["is_link_pointer"] is False, "a references-sourced file must not be mistaken for a link pointer", json.dumps(j))

# ---- Case 4: scan -> requires explicit approval; refuses silently otherwise
repo = fresh_repo()
summary = repo / "scan-summary.txt"
summary.write_text("Spacing scale: 4/8/16/24 (inferred from globals.css)\n")
r = run("write", "--root", str(repo), "--source", "scan", "--content-file", str(summary))
j = json.loads(r.stdout)
expect(r.returncode != 0 and j["written"] is False, "a scan write without --approved must be refused", r.stdout)
expect(not (repo / "FRONTEND.md").exists(), "a refused scan write must not create the file")

r = run("write", "--root", str(repo), "--source", "scan", "--content-file", str(summary), "--approved")
j = json.loads(r.stdout)
expect(r.returncode == 0 and j["written"] is True, "an approved scan write must succeed", r.stdout)
expect((repo / "FRONTEND.md").exists(), "an approved scan write must create the file")

# ---- Guard: an existing standard is never silently overwritten
r = run("write", "--root", str(repo), "--source", "references", "--content-file", str(summary))
expect(r.returncode != 0, "writing over an existing standard without --force must be refused", r.stdout)
r = run("write", "--root", str(repo), "--source", "references", "--content-file", str(summary), "--force")
expect(r.returncode == 0, "writing over an existing standard with --force must succeed", r.stdout + r.stderr)

# ---- Contract: Step 0's ask is mandatory regardless of task size (not just script behavior,
#      a prose rule a model could otherwise reason its way out of for a "trivial" request)
expect("no matter how small" in skill_md,
       "SKILL.md must state Step 0's ask applies no matter how small the request")
expect("reusable patterns or styles to copy" in skill_md,
       "SKILL.md must explicitly reject 'there are existing patterns to reuse' as a reason to skip the ask")
expect("only thing that makes Step 0 silent is the file already existing" in skill_md,
       "SKILL.md must name file-exists as the only silent case, so no other exception can be read in")

if problems:
    print(f"{len(problems)} problem(s):")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK")
