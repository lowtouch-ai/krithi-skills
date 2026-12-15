# Report templates

Write the report to `docs/test-coverage/test-coverage-<level>-<YYYY-MM-DD>.md`. Paste the tables `coverage.py report` produced **unchanged** in the places marked `<tables>`; write only the narrative parts yourself. Every finding cites evidence (a use case or scenario id, a `file:line`, or a metric from the tables).

## High-level report

```markdown
# Functional test coverage: <project name>

| | |
|---|---|
| Repository | <name> at commit `<sha12>` (<branch>) |
| Assessed on | <YYYY-MM-DD> |
| Test basis | README.md (repo-readme-generator footer `<sha12>`, <date>; gate: current / stale, accepted by the developer) |
| Test suite | <n> Playwright tests in <n> files (<runner>, config `<path>`) |
| Execution results | <file, run time, matched n/n, older than HEAD yes/no> or "None: static coverage only" |
| Report level | High-level |

## Verdict

<2 to 4 sentences: the headline coverage figure and what it means, the weakest areas, and the single most important risk. Say plainly whether the figures are static only.>

<tables: Coverage summary, Coverage by functional area, Coverage by scenario type, Coverage by use case priority, Areas with missing or partial coverage, Top coverage gaps>

## Key findings

Numbered, most important first, 4 to 8 items. Each: one sentence of fact with its evidence, one sentence of impact. Typical findings:
- High-priority use cases with no or partial coverage.
- Negative and edge coverage far below positive (tests only prove the happy path).
- Tests that exist but do not count (skipped, fixme, no assertions, incidental only).
- Execution results missing, failing or older than HEAD.
- Documented but not implemented, or implemented but not documented (README gaps).

## Recommendations

Numbered, highest value first, 3 to 6 items. Each names the use cases or areas, the kind of tests to add (positive, negative, edge), and roughly how many tests it takes. End with the next step: a detailed report, `$validate-pr` for a PR, or a run with test results.

## Method and limits

- Coverage = covered scenarios ÷ identified scenarios; a scenario is covered only by an active Playwright test that drives it and asserts its outcome. Scenarios come from README use cases, and negative and edge scenarios only where the code handles them (cited `file:line`).
- This is **functional (requirements) coverage**, not code coverage (lines or branches); it does not measure unit or API tests outside Playwright, and it does not prove the tests pass unless execution results are listed above.
- <limits of this run: parsing caveats, tests the agent could not interpret, README stale, results stale>.
```

## Detailed report

Everything in the high-level report, in the same order, then:

```markdown
## Use case analysis

<tables: Use case coverage>

For each use case that is not Full, one short paragraph: what is documented (README line), what the code does (implementation refs), which scenarios are covered by which tests, and what is missing and why it matters.

## Positive, negative and edge-case analysis

<Coverage by scenario type table, repeated here if helpful> then 3 to 6 bullets: where the suite only tests the happy path, which validation rules and error branches in the code have no test, and which boundaries are untested.

## Requirements traceability matrix

<tables: Requirements traceability matrix>

## Prioritized recommendations for additional test cases

<tables: Prioritized gaps>

Then, for every P1 gap (and P2 when there are fewer than 10 P1s), a proposed test case:

| ID | Gap | Title | Preconditions | Steps | Expected result | Suggested spec file |
|---|---|---|---|---|---|---|

P1 = High-priority positive or negative, or Medium-priority positive; P2 = other High, Medium negative, Low positive; P3 = the rest (computed by coverage.py).

## Test suite health

<tables: Tests not mapped to a documented use case; Inactive tests> then observations backed by the inventory: tests without direct assertions, tests that are only setup for others, fixed waits or other flakiness patterns seen while reading the tests.

## Functionality not in the README

<tables: Functionality in the code but not in the README>

## Appendix: assumptions and decisions

Each judgement call (merged use cases, priority choices, links rated incidental, scenarios dropped by the cap) with one line of reason.
```
