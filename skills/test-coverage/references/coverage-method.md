# Coverage method

How a use case, a scenario and a test link are decided, so that two reviewers given the same repository get the same numbers. Terms follow ISTQB: the **test basis** is the README; a **test condition** is a scenario; a **test case** is a Playwright test; the **requirements traceability matrix (RTM)** links them.

## 1. Use cases (the test basis)

The README produced by `$repo-readme-generator` is the only source of use cases. Read these sections, in this order:

| README section | What becomes a use case |
|---|---|
| A section named *Use Cases*, *Features*, *User Flows* or *Capabilities* (if the README has one) | each listed item |
| Project Overview | each user-facing capability ("users can export invoices as PDF") |
| APIs and Interfaces | each endpoint group or CLI command that a user or client calls for a purpose (group CRUD on one resource into one use case per verb that has its own business rule) |
| Application Execution Flow | each end-to-end flow a user starts (sign-up, checkout, import job) |
| Component Inventory | only user-facing components not already covered above |

Rules:
- A use case is something an actor does to reach a goal: **verb + object** ("Reset a forgotten password"), not a component ("Auth service").
- Each use case cites its README line: `source.ref` = `README.md:<line>`. No citation, no use case.
- Each use case cites the code that implements it (`implementation`: route, page, handler). A use case documented but not found in the code is kept, marked with a warning, and named in the findings ("documented but not implemented").
- Merge duplicates (the same flow described in Overview and Execution Flow is one use case).
- **Functional areas** group use cases the way the README groups them (its component or capability headings). Use 3 to 10 areas; never one area per use case.
- **Priority** (High / Medium / Low) is risk-based: High = authentication, authorization, payments or money, data loss or corruption, legal or compliance, the product's core flow; Medium = everyday features with a workaround; Low = cosmetic, admin conveniences, rarely used. Give the reason in `priority_reason`.
- Functionality you find in the code (routes, pages, endpoints) that the README does not describe goes to `undocumented`, with evidence. It is **not** in the denominator, because the README is the test basis; it is a finding ("the README is incomplete" or "dead code").

## 2. Scenarios (test conditions)

Each use case gets scenarios of three types. The denominator must come from the code, not from imagination:

| Type | What it is | Required evidence |
|---|---|---|
| positive | the main success path (one per distinct successful outcome, e.g. "sign in" and "sign in with remember-me" only if the code branches) | the use case's `implementation` |
| negative | invalid input, rejected action, error the system must handle: validation rules, auth failures, 4xx responses, not-found, conflict, permission denied, failed dependency handled in the UI | `evidence`: `file:line` of the validation, guard, error branch or error message in the code |
| edge | boundary values and special states: min/max lengths and amounts, empty list, first/last page, zero, duplicates, concurrency guard, timeouts, Unicode, very long input | `evidence`: `file:line` of the limit, the empty-state branch, the pagination code |

Rules:
- One scenario per **distinct rule in the code** (equivalence partitioning: one scenario per partition, not per value). Boundary value analysis: a numeric or length limit gives one edge scenario covering both sides of it.
- Do not add a negative or edge scenario the code does not handle. If the code *should* handle something and does not, that is a product risk for the findings, not a test gap.
- Cap at roughly 8 scenarios per use case; keep the most important by risk.
- `coverage.py check` rejects a negative or edge scenario without `evidence`.

## 3. Linking tests to scenarios

Open every test you link and read it. A test **verifies** a scenario only when all of these hold:

1. It drives the scenario: it reaches the use case's page or endpoint (goto, click path or API call) with the scenario's input (the invalid value for a negative case, the boundary value for an edge case).
2. It asserts the scenario's outcome: an `expect`/`assert` on the result the scenario is about (the error message, the redirect, the saved record, the response status). If the assertion is in a helper or page object, add `assertion_evidence: "file:line"` of that `expect`.
3. It is active: not `skip`, `fixme`, `fail`, or conditionally skipped. `coverage.py` enforces this from the inventory; inactive tests are listed but never count.

Link as `incidental` when the test only passes through the flow (a login performed as setup for another test does not verify the login use case's negative scenarios, and verifies its positive one only if it asserts the signed-in state). Incidental links are shown in the RTM but do not count.

Write one short `why` per link ("fills an 8-char password, expects the 'too short' message at line 31"). One test may verify several scenarios. Never link by title alone.

## 4. Status and formulas

Everything below is computed by `coverage.py`; never compute or round numbers yourself.

| Measure | Formula |
|---|---|
| Scenario covered | at least one active test linked as `verifies` with a direct assertion or `assertion_evidence` |
| **Functional coverage %** (headline) | covered scenarios ÷ all scenarios × 100 |
| Coverage % for an area, type or priority | the same ratio over that subset |
| Use case status | **Strict**: Full = every scenario (positive, negative and edge) covered; None = no scenario covered; Partial = anything in between, including when only negative or edge scenarios are covered and the main success path is not (`classify_use_case()` in `scripts/coverage.py`) |
| Use cases fully covered % | Full use cases ÷ all use cases × 100 |
| **Executed and passing %** (only with test results) | scenarios with a counting test whose last result passed ÷ all scenarios × 100 |

Scenario coverage is the headline because it weights each use case by the number of rules it has: a login with five validation rules and one test is not "covered".

## 5. Documented coverage vs execution results

Two different questions, always reported separately:

- **Documented (static) coverage**: does a test exist that would verify this scenario? It comes from reading the test code at the current commit. It says nothing about whether the test passes.
- **Execution results**: did that test pass, when, and on what code? They come only from a Playwright JSON reporter file or JUnit XML that already exists (or that the developer chooses to produce). Report the file, the time it ran, how many results matched tests, and whether it is older than the HEAD commit. A result older than HEAD is labelled as such and does not prove the current code works.

Never say a scenario "passes" without an execution result, and never let a failing or missing execution result lower static coverage.

## 6. coverage-map.json

```json
{
  "readme": {"path": "README.md", "footer_commit": "<sha>", "gate": "current | stale-accepted"},
  "areas": [{"id": "AUTH", "name": "Authentication", "source": "README.md:42"}],
  "use_cases": [
    {
      "id": "UC-AUTH-01",
      "area": "AUTH",
      "title": "Sign in with email and password",
      "priority": "High",
      "priority_reason": "authentication",
      "source": {"ref": "README.md:57", "quote": "Users sign in with email and password"},
      "implementation": ["src/app/login/page.tsx:12", "src/api/auth.ts:30"],
      "scenarios": [
        {"id": "UC-AUTH-01-P1", "type": "positive", "title": "Valid credentials open the dashboard",
         "tests": [{"test": "T-004", "kind": "verifies", "why": "fills valid user, expects URL /dashboard (line 19)"}]},
        {"id": "UC-AUTH-01-N1", "type": "negative", "title": "Wrong password shows an error",
         "evidence": ["src/api/auth.ts:41"], "tests": []},
        {"id": "UC-AUTH-01-E1", "type": "edge", "title": "Account locks after 5 failed attempts",
         "evidence": ["src/api/auth.ts:55-60"],
         "tests": [{"test": "e2e/auth.spec.ts::Login > lockout", "kind": "verifies",
                    "assertion_evidence": "e2e/pages/login.ts:22", "why": "LoginPage.expectLocked() asserts the lock banner"}]}
      ]
    }
  ],
  "undocumented": [{"title": "Admin CSV export", "evidence": ["src/app/admin/export/route.ts:8"], "tests": ["T-019"]}]
}
```

- Test references may be the inventory id (`T-004`), the stable key (`file::describe > title`) or `file:line`. Prefer the stable key when the map will be kept and re-used, because ids shift when tests are added.
- IDs: `UC-<AREA>-nn` for use cases, `<UC id>-P|N|En` for scenarios. Keep them when re-running on a later commit so reports can be compared.
