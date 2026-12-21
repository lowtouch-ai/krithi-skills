# krithi-skills

Reusable Codex skills from lowtouch.ai, built for the Krithi SDLC workflow.

## What is Krithi?

[Krithi](https://krithi.ai) is [lowtouch.ai](https://www.lowtouch.ai/agents/krithi/)'s agentic software delivery workflow. It turns a ticket into a reviewed pull request, running on the customer's own infrastructure (on-prem, private cloud or air-gapped), so code does not leave the customer's environment.

Work moves through four stages, and a human approves each one before anything merges to main:

| Stage | What happens |
|---|---|
| Plan | Requirements and sprint planning, with traceability back to legacy code and customer feedback. |
| Code | Code is generated and self-reviewed against the approved requirement. |
| Test | Playwright-based UI, API, performance and regression tests; defects go back to the coding stage. |
| Compliance audit | Security scans (SAST, dependency, secrets) and accessibility checks against standards such as OWASP ASVS and WCAG 2.2 AA. |

An orchestration agent routes each task to the model that suits it (Claude Code, Codex, Kimi or Gemma) and syncs status with Jira, Azure DevOps or ServiceNow. Krithi is aimed at engineering teams with a backlog and too few engineers, especially in regulated environments, for work such as legacy modernization, greenfield builds, data pipelines and platform migrations. lowtouch.ai also offers it as a managed service ([Velocity Pods](https://www.lowtouch.ai/agents/krithi/)), where its engineers run Krithi and own the review gates.

The skills in this repository are reusable building blocks for that kind of work: accessibility scanning, security auditing, agent-ready documentation, ticket-to-plan prompt building, migration effort estimation, pull request preparation, pull request review, pull request validation, functional test coverage assessment and video editing (long-form videos and short clips from raw recordings).

## Skills

| Skill | What it does |
|---|---|
| [`repo-readme-generator`](#repo-readme-generator) | Creates or updates a repo's README, or a full documentation suite with `AGENTS.md` and diagrams, from verified evidence. |
| [`appsec-static-audit`](#appsec-static-audit) | Source-code-only security audit of one repository or several (OWASP, SSO, secrets, dependencies and SBOM, IaC, CI/CD, PII/FTI) with a timestamped enterprise report, SARIF output and a CI gate, mapped to NIST 800-53, IRS Pub 1075 and EOTSS. |
| [`wave-a11y-scan`](#wave-a11y-scan) | WAVE-style accessibility scan of a project's source code with a client-ready report (WCAG 2.2, Section 508 note). |
| [`plan-builder`](#plan-builder) | Turns a ticket (text, screenshot, HTML, Markdown, logs) into a ready-to-paste Codex Plan Mode prompt; supporting artifacts are saved under `~/.krithi/<TICKET>/` (outside the repo) and referenced by verified absolute paths; the prompt is saved under `docs/plan-prompts/`. |
| [`get-ticket`](#get-ticket) | Pulls one ticket by key, number or URL from Jira Cloud or GitHub Issues (ServiceNow planned) as one normalized record: title, description, type, status, priority, assignee, labels, acceptance criteria, comments, attachments, links and parent/epic. Checks and, with your yes, sets up `acli`/`gh` and sign-in the first time either is needed. |
| [`create-ticket`](#create-ticket) | Creates a story, task, bug or sub-task in Jira, or a labelled issue in GitHub; shows the full ticket and waits for a yes before creating anything. Reuses `get-ticket`'s adapters; needs it installed. |
| [`update-ticket`](#update-ticket) | Edits fields, adds a comment, changes status or links a PR on a Jira/GitHub ticket; shows a before/after diff and waits for a yes before writing anything. Reuses `get-ticket`'s adapters; needs it installed. |
| [`migration-estimate`](#migration-estimate) | Reads a codebase and estimates migration or modernisation effort the Krithi way: high-level PRD, detailed PRDs, stories and sprints, with a human-team vs Krithi timeline side by side, an approximate go-live allowance, and a self-review for coverage; all Markdown under `docs/migration-estimate/`. It plans every migration onto Krithi's standard architecture (FastAPI, PostgreSQL, Redis, Next.js, Airflow; our AI stack when the app has AI agents). It also estimates the effort to fix an accessibility report and a security audit (`docs/remediation-estimate/`). |
| [`feature-estimate`](#feature-estimate) | Turns customer emails, meeting notes, bug reports, tickets and user stories into a requirements register (with traceability to the input), high-level and detailed PRDs, stories and sprints, estimated for a human team vs Krithi. It follows `migration-estimate` exactly and runs its scripts; only the input and the code scope differ (documented in `references/feature-delta.md`). Writes `docs/feature-estimate/`. Needs `migration-estimate` installed. |
| [`prepare-pr`](#prepare-pr) | Takes finished, tested work to a pull request: reviews the change (bugs, security, quality, performance, requirements) and fixes what you approve, runs the tests, updates only the docs the change affects, checks the branch name fits the work, commits only in-scope files with a detailed message, then asks before pushing and opening the PR. |
| [`review-pr`](#review-pr) | Reviews a pull request (a workshop participant's or one Krithi generated) against its requirements and the Krithi development process: validated findings with severity, file and line and a fix; a process compliance table for the eight workflow steps; a five-factor weighted scorecard and a recommendation. Fully automated from just the PR link: the reviewer needs no context and is never asked anything; requirements are inferred when not linked, the build and tests run in a sandbox, and an automatic quality gate checks the review before the review is posted (only when you say `post`) as one GitHub review: each finding as a comment on its code line, with the report summary on top. |
| [`validate-pr`](#validate-pr) | Validates a pull request by testing it: works out the requirements, writes a test plan and Playwright tests into the repository (committed to the PR only after you approve the exact diff), builds and launches the app from the PR's exact commit for any stack, runs the tests, and saves screenshots, traces, console errors and app logs outside the repository per owner/repo/PR/run. Triages each failure as an application defect, a test problem or an environment issue, and computes Passed, Failed, Blocked or Needs Manual Verification. Supports reviewer challenges, extra scenarios, reruns and retests after fixes. |
| [`video-editor`](#video-editor) | Turns a raw recording (podcast, webinar, training session; Zoom, Meet or Restream export) into a clean long-form video and a set of short vertical clips, locally with ffmpeg and Whisper. Transcribes, finds dead air and false starts, and proposes a cut list and a ranked list of 30 to 90 second moments; nothing renders until you approve each list. Long form: dead air and chatter cut, brand intro and outro, lower thirds, burned-in or SRT captions, loudness normalised, YouTube chapter timestamps. Shorts: 9:16 with the speaker kept in frame, word-by-word captions, title overlay, lower third, end card, plus a suggested title and post caption for each clip; a split-screen explainer look with animated graphics above the speaker. Promo: a vertical animated video made from a script and a voiceover, with no recording. |
| [`status-bar`](#status-bar) | Installs a permanent status line showing repo (folder) name, branch, PR number, model and context as tokens and a percent of a 200k budget (uncapped). In Codex it registers a small custom status-line provider; in Claude Code it installs a command-driven status line. |
| [`frontend-design`](#frontend-design) | Designs new screens and fixes UI issues in web apps. Combines the standard `frontend-design` method (plan, review, build, critique, writing) with our brand-neutral guidelines for tokens, light and dark themes, type minimums, WCAG AA contrast, the app shell, tables and boards, drawers and modals, forms and feedback. Follows the project's own design system; does not impose a palette or fonts. |
| [`test-coverage`](#test-coverage) | Independent QA-lead assessment of a repository's functional test coverage. It checks first that the README was generated by `repo-readme-generator` and is up to date with the source, then asks whether you want a **high-level** report (overall coverage %, coverage by functional area, missing or partial areas, findings and recommendations) or a **detailed** one (each README use case mapped to its Playwright tests, positive, negative and edge-case analysis, a requirements traceability matrix and prioritized tests to add). Scenarios come from the code that handles them and every percentage is computed by a script from cited evidence; documented (static) coverage is kept separate from execution results. Read-only; writes `docs/test-coverage/`. |

In Codex, install a skill with the command in its section, then restart Codex. Skills are installed as folders under `~/.codex/skills/` (or `$CODEX_HOME/skills/` if you set `CODEX_HOME`).

## repo-readme-generator

Creates or updates a repo's README, or a full documentation suite with `AGENTS.md` and diagrams, from verified evidence. Details: [`SKILL.md`](skills/repo-readme-generator/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/repo-readme-generator
```

### Test

Open Codex in the folder you want to work on and run:

```
$repo-readme-generator create the README for this repo
```

For the full documentation suite:

```
$repo-readme-generator document this repo fully
```

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/repo-readme-generator
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/repo-readme-generator
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/repo-readme-generator
```

### Uninstall

```
rm -rf ~/.codex/skills/repo-readme-generator
```

## appsec-static-audit

Source-code-only security audit of one repository or several, for any organization or stack. A scanner finds candidates (injection and other OWASP issues with data-flow tracking, access control, SSO/JWT/SAML, sessions, secrets including git history, dependency vulnerabilities from a bundled OSV snapshot, SBOM, cryptography, PII/FTI handling, IaC, Docker/Kubernetes, GitHub Actions); the agent then reads the code, confirms or rejects each candidate and writes a timestamped Markdown report with tables, severity, file and line evidence, concrete fixes and mappings to NIST 800-53, IRS Pub 1075 and EOTSS. It needs only Python 3 and git, makes no network calls, never modifies the audited repositories, and writes `security-audit/security-audit-report_<timestamp>.md` plus `sbom.cdx.json`, `scan.json` and `triage.json` (and optionally a SARIF file). Details: [`SKILL.md`](skills/appsec-static-audit/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/appsec-static-audit
```

### Test

Open Codex in the folder you want to work on and run:

```
$appsec-static-audit audit this repository for security
```

### Sample prompts

Run these in Codex from the folder you want to audit (replace the paths and names with your own).

```
$appsec-static-audit audit this repository for security
```

Several repositories as one report:

```
$appsec-static-audit audit ../platform ../shared-libs ../installer as one workspace called "Acme Platform", exclude **/node_modules and **/target
```

Re-auditing the same code and proving nothing was lost:

```
$appsec-static-audit re-audit this repository into ./security-audit-new and compare with the previous review in ./security-audit-old: list every finding confirmed before and not confirmed now, and why.
```

### What you get

- **Report** (`security-audit-report_<timestamp>.md`): executive summary, scope and limitations, findings register, a control checklist per domain (No., Issue, Status, Evidence), detailed findings with exploit scenario, impact, evidence and fix, compliance mapping, dependencies and SBOM, remediation roadmap, and appendices for scan coverage (scanner fingerprint, repository revisions, per-component coverage and review status) and rejected candidates.
- **Stable IDs**: a finding keeps its `FND-nnn` number across re-scans, so an existing `triage.json` stays valid.
- **Honest status**: controls nobody reviewed show as `NOT ASSESSED`, never as a pass. Low-confidence candidates are capped at Medium until confirmed. The report states how many candidates were decided one by one versus by bulk rule.
- **Verification**: confirmed Critical and High findings can be re-checked blind by a second reader; the report records who agreed, who disputed and whether the verdict is tied to the exact packet reviewed.
- **Re-audits**: `--previous-triage` lists every earlier confirmed finding that this review does not confirm, with its status now.
- **Pipelines**: `--emit-sarif` for code-scanning tools, `--fail-on High` for CI gates, and a suppression policy file for accepted risks and known false positives.

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/appsec-static-audit
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/appsec-static-audit
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/appsec-static-audit
```

### Uninstall

```
rm -rf ~/.codex/skills/appsec-static-audit
```

On Windows (PowerShell):

```
Remove-Item -Recurse -Force "$env:USERPROFILE\.codex\skills\appsec-static-audit"
```

Files the skill wrote into your projects (`security-audit/`) are not removed with the skill; delete them separately if you no longer need them.

## wave-a11y-scan

WAVE-style accessibility scan of a project's source code (HTML, templates, JSX/TSX, Vue, Svelte, Astro) with a client-ready report (WCAG 2.2, Section 508 note). The report also covers the [Mass.gov web testing checklist](https://accessibility.mass.gov/testing-checklists/web-testing-checklist/): each of its 50 items is marked as checked by the scan, partly checked, or manual-only, with a manual test for the rest. A second checklist of 21 items covers WCAG 2.2 criteria (target size, focus not obscured, accessible authentication, dragging), other WCAG 2.1 criteria and React/Material-UI patterns, with matching source checks. It also adds a static subset of axe-core rules, lists contrast checks left for a person, and points to the tools Mass.gov recommends (axe DevTools, WAVE, Accessibility Insights, ANDI, contrast checkers). Findings carry file and line. It needs only Python 3; no browser or install. Automated checks do not prove code is accessible; manual keyboard and screen-reader testing is still required. Details: [`SKILL.md`](skills/wave-a11y-scan/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/wave-a11y-scan
```

### Test

Open Codex in the folder you want to work on and run:

```
$wave-a11y-scan scan this project
```

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/wave-a11y-scan
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/wave-a11y-scan
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/wave-a11y-scan
```

### Uninstall

```
rm -rf ~/.codex/skills/wave-a11y-scan
```

Files the skill wrote into your projects (`docs/a11y-report/`) are not removed with the skill.

## plan-builder

Converts a ticket for a bug, enhancement, new feature, removal, UI/accessibility change or refactor into a complete Codex Plan Mode prompt. If [`get-ticket`](#get-ticket) is installed and signed in, it fetches the ticket automatically instead of asking you to paste it; otherwise it asks for the ticket number and any supporting artifacts, saves the artifacts to `~/.krithi/<TICKET>/` (outside the repository, checksum-verified, referenced by absolute path), writes `docs/plan-prompts/<TICKET>-codex-plan-prompt.md`, and tells Codex to investigate, analyze impact, dependencies, implementation strategy, risks and tests while staying in Plan Mode without modifying code. It then runs that prompt automatically in a read-only `codex exec` session, saves the plan to `docs/plan-prompts/<TICKET>-implementation-plan.md`, shows the full plan and asks whether to **build it** or **change it** (changes re-run the plan with your comments; build asks about the branch, then implements the approved plan, without committing). Details: [`SKILL.md`](skills/plan-builder/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/plan-builder
```

### Test

Open Codex in the repository the ticket applies to and run:

```
$plan-builder build a plan prompt for ABC-123 from this ticket: <paste text or give a screenshot/HTML/Markdown path>
```

The skill shows the plan and asks: build it, or change it. If the automatic plan run fails (no `codex` on the path, timeout), it falls back to the manual route: switch Codex to Plan mode (Shift+Tab or `/plan`) and paste the prompt, or say: `Read <prompt path> and follow it`.

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/plan-builder
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/plan-builder
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/plan-builder
```

### Uninstall

```
rm -rf ~/.codex/skills/plan-builder
```

Files the skill wrote (`~/.krithi/<TICKET>/` artifacts and `docs/plan-prompts/` prompts in your projects) are not removed with the skill.

## get-ticket

Pulls one ticket by its key, number or URL from Jira Cloud or GitHub Issues (ServiceNow planned) and returns it as one normalized record, whatever system it came from: title, description, type, status, priority, assignee, labels, acceptance criteria, comments, attachments, linked items and the parent or epic. It detects the system from what it's given (a Jira key like `ABC-123` or an `atlassian.net` link means Jira; `#123`, `owner/repo#123` or a `github.com` issue link means GitHub) and falls back to the repo's configured default in `~/.krithi/tickets.json`, or asks. The first time either CLI is needed on a machine, it checks whether `acli` (Jira) or `gh` (GitHub) is installed and signed in, shows one combined list of what's missing, asks once, and walks through sign-in; it never stores a token itself — each CLI keeps its own session. `plan-builder`, `prepare-pr`, `review-pr` and `validate-pr` call this instead of asking you to paste a ticket, and fall back to their own earlier behaviour when it isn't installed or signed in. Details: [`SKILL.md`](skills/get-ticket/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/get-ticket
```

### Test

Open Codex anywhere and run:

```
$get-ticket show me ABC-123
$get-ticket show me https://github.com/owner/repo/issues/42
```

The first run against a system checks for its CLI and sign-in, shows what's missing, and asks once before installing or starting a login.

### Update

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/get-ticket
```

### Uninstall

```
rm -rf ~/.codex/skills/get-ticket
```

`~/.krithi/tickets.json` (non-secret settings) is not removed with the skill.

## create-ticket

Creates a story, task, bug or sub-task in Jira Cloud, or (in GitHub) an issue carrying the matching type/priority labels, from a title, description, priority, labels, acceptance criteria and parent/epic. Shows the full ticket exactly as it will be created and waits for a yes before creating anything. Reuses `get-ticket`'s adapters and sign-in state unchanged, the same way `feature-estimate` reuses `migration-estimate`'s scripts — needs `get-ticket` installed. Details: [`SKILL.md`](skills/create-ticket/SKILL.md).

### Install

`create-ticket` uses `get-ticket`'s adapters, so install both:

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/get-ticket
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/create-ticket
```

### Test

```
$create-ticket file a bug in ABC: "Totals ignore discounts" — discounts are dropped from the invoice total; include a repro
```

The skill shows the full ticket (project/repo, type, labels it will add, every field) and asks for a yes before creating it.

### Update

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/create-ticket
```

### Uninstall

```
rm -rf ~/.codex/skills/create-ticket
```

Tickets the skill created are not removed with the skill.

## update-ticket

Edits a Jira or GitHub ticket's fields, adds a comment, changes its status, or links a pull request to it. Always fetches the ticket's current state first and shows a before/after diff for every change, waiting for a yes before writing anything. Reuses `get-ticket`'s adapters and sign-in state unchanged — needs `get-ticket` installed. Details: [`SKILL.md`](skills/update-ticket/SKILL.md).

### Install

`update-ticket` uses `get-ticket`'s adapters, so install both:

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/get-ticket
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/update-ticket
```

### Test

```
$update-ticket on ABC-123, set priority to high and add a comment: "Confirmed in staging"
$update-ticket link https://github.com/owner/repo/pull/42 to ABC-123
```

The skill shows a before/after diff and asks for a yes before writing anything.

### Update

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/update-ticket
```

### Uninstall

```
rm -rf ~/.codex/skills/update-ticket
```

## migration-estimate

Estimates the effort to migrate or modernise the application in the current repository: it reads the code, writes a high-level PRD in Kriti-REQ's PRD format (use cases, business rules, roles, data, citations, confidence), breaks it into detailed PRDs, converts each into stories and counts sprints. Five stories make one sprint of two engineers; a human team runs a sprint in 10 working days and Krithi in 2, so the same sprint count is five times faster (40 sprints = 80 weeks vs 16 weeks). The estimate covers development and testing only; QA sign-off, production deployment and data migration are listed separately with an approximate 20% go-live allowance. All numbers are computed by a script from the PRDs. Before finishing, the skill checks the PRDs against the codebase for missed modules, integrations and features, scores the gap the way Kriti-REQ's quality check does, reworks above 30%, re-runs the estimate and records the check in `review.md`.

**Target architecture.** Every estimate is planned on Krithi's standard architecture: FastAPI backend, PostgreSQL (one database and user per application), Redis, a Next.js UI that follows the design system (WCAG 2.1 AA), Airflow for scheduled, long-running and event-driven work, Vault for secrets and MinIO when files are stored; multi-tenancy plumbing only for multi-tenant apps. If the inventory finds AI agents, the plan uses our AI stack (agentomatic, agentvector, Ollama, agentconnector, DAGs as tools) and never Open WebUI. Each legacy screen group, endpoint group and scheduled job maps to a Next.js, FastAPI or Airflow DAG story, foundation stories are added, and anything that cannot follow the standard is recorded as a deviation. The script checks the mapping. See [`target-architecture.md`](skills/migration-estimate/references/target-architecture.md).

**Remediation estimates.** It also estimates the effort to fix what `wave-a11y-scan` and `appsec-static-audit` found. A script reads `docs/a11y-report/results.json` and the audit's SARIF (render the report with `--emit-sarif`), turns findings into fix stories (one rule in one folder, split above a cap, plus a verification story per report) and counts sprints on the same rules, human team vs Krithi, per report and combined, in `docs/remediation-estimate/`. Accessibility alerts and unconfirmed security leads are listed but not estimated unless asked. Run it with `$migration-estimate estimate the effort to fix the a11y report and the security audit`. Details: [`SKILL.md`](skills/migration-estimate/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/migration-estimate
```

### Test

Open Codex at the root of the application repository and run:

```
$migration-estimate estimate the migration effort for this codebase
$migration-estimate estimate the effort to fix the a11y report and the security audit
```

The first prompt writes, in the repository: `docs/migration-estimate/00-high-level-prd.md`, one `prd-NN-<slug>.md` per detailed PRD, `estimate-summary.md` and `review.md`. The codebase inventory is saved outside the repository under `~/.krithi/migration-estimate/<repo>/`.

The second prompt needs `docs/a11y-report/results.json` (from `wave-a11y-scan`) and the security audit's SARIF file (from `appsec-static-audit`, rendered with `--emit-sarif`). It writes `docs/remediation-estimate/`.

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/migration-estimate
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/migration-estimate
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/migration-estimate
```

### Uninstall

```
rm -rf ~/.codex/skills/migration-estimate
```

Files the skill wrote (`docs/migration-estimate/` in your projects and `~/.krithi/migration-estimate/`) are not removed with the skill.

## feature-estimate

Estimates the effort to build what a customer asked for: emails and threads, meeting notes and transcripts, bug reports, enhancement tickets, user stories and other feedback. It saves each input, extracts a requirements register (assumptions, open questions, and a quote tracing every requirement to its source), inspects the repository for the modules, integrations, APIs and data the changes touch, and then runs **exactly** the `migration-estimate` process: high-level PRD in Kriti-REQ's format, detailed PRDs, stories, sprints (5 stories = 1 sprint of 2 engineers; 10 working days for a human team vs 2 with Krithi), about 20% go-live allowance, and a self-review with rework above a 30% gap.

**One set of rules.** The skill contains no estimation logic. Its `estimate.py` and `inventory.py` run `migration-estimate`'s scripts (only the output folder and the summary title differ), so the two cannot produce different numbers. The one new check, `requirements.py`, confirms every requirement is covered by a story (or marked out of scope or deferred with a reason) and every story traces to a requirement; it never changes a count. The intentional differences are listed in [`feature-delta.md`](skills/feature-estimate/references/feature-delta.md): customer input instead of the codebase as the requirement, reading only the affected code, no foundation stories the application already has, building in the application's existing architecture (recorded as architecture deviations where it differs from Krithi's standard), and a `Requirements coverage` section in the review. `tests/feature-estimate/test_feature_estimate.py` runs the same PRDs through both skills and fails if anything differs.

### Install

`feature-estimate` uses `migration-estimate`'s scripts, so install both:

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/migration-estimate
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/feature-estimate
```

### Test

Open Codex at the root of the application repository and run, pasting or attaching the customer input:

```
$feature-estimate estimate this customer request: <paste the email, notes or ticket>
```

It writes `docs/feature-estimate/`: `inputs/`, `00-requirements.md`, `00-high-level-prd.md`, one `prd-NN-<slug>.md` per feature area, `estimate-summary.md` and `review.md`. The inventory is saved under `~/.krithi/feature-estimate/<repo>/`.

### Update

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/feature-estimate
```

### Uninstall

```
rm -rf ~/.codex/skills/feature-estimate
```

Files the skill wrote (`docs/feature-estimate/` in your projects and `~/.krithi/feature-estimate/`) are not removed with the skill.

## prepare-pr

Run it once the implementation is done and tested. It reviews every change against the original requirements (correctness, security, performance, maintainability), verifies each finding before reporting it, fixes the ones you approve and runs the relevant tests. It then updates only the documentation the change makes wrong, checks that the feature branch name matches the work (and offers a new branch if it does not), commits only the files that belong to this work with a commit message that explains what changed and why and how it was tested, and finally asks whether to push and open the PR. If the requirement came from a ticket and [`update-ticket`](#update-ticket)/[`create-ticket`](#create-ticket) are installed and signed in, it offers to link the PR to the ticket and log unfixed findings as follow-up tickets, always with a yes first; otherwise it says so and skips that step. It stops for your answer before a new branch, a commit and a push; it never commits unrelated changes, force-pushes, bypasses hooks or pushes to the default branch, and it blocks staged secrets and `.env` files. It needs Python 3 and git; opening the PR needs the `gh` CLI (without it, the skill pushes and prints the PR title, body and compare link). Details: [`SKILL.md`](skills/prepare-pr/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/prepare-pr
```

### Test

Open Codex in the repository where you finished the work and run:

```
$prepare-pr
```

With the requirement or ticket, so the review checks against it:

```
$prepare-pr this implements ABC-123: invoices must include every line item in the total
```

If you answer **no** at the push question, the commit stays on your local feature branch and nothing is pushed.

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/prepare-pr
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/prepare-pr
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/prepare-pr
```

### Uninstall

```
rm -rf ~/.codex/skills/prepare-pr
```

Commits, branches and PRs the skill made are not removed with the skill.

## review-pr

Reviews one GitHub pull request, from a workshop participant or generated by Krithi, **fully automatically from just the PR link**. It is built for the case where person A opens a PR and hands it to person B, who knows nothing about it: B gives the link and is never asked a question. Every decision that used to be a question has a default rule, and each assumption is listed in the report under "Automated decisions". With `post` and [`update-ticket`](#update-ticket)/[`create-ticket`](#create-ticket) installed and signed in, it also posts the verdict as a ticket comment, links the PR, and files a ticket per confirmed Critical/High finding — gated by the same `post` flag and quality gate as the GitHub comment, never a separate question (this skill never asks anything).

It works out the requirements itself (request context, linked issues and their comments, tickets through any connected tracker, plan-builder prompt and plan, PR description; failing those, inferred from the change and labelled **(inferred)** with Low confidence). It reads the diff at the PR's head commit with the surrounding code, builds and runs the tests in a temporary detached worktree with secret environment variables removed (skip with `no-run`), and reviews the code in parallel independent passes (guidance-file compliance twice, bugs in the diff, problems in the new code, security, tests, and silent failures, comment accuracy, type design and accessibility when those areas change), high-signal issues only, then a separate validation of every candidate; anything not validated is dropped. Issues are grouped Critical / Important / Suggestions, with Strengths. It checks for evidence of each step of the Krithi workflow (README Generator, Prompt-Builder, Codex Plan Mode, Plan Review, Implementation, Build and Testing, prepare-pr, PR Submission) and marks each Verified, Partially Verified, Not Evidenced or Not Applicable; Not Evidenced means no evidence was found, not that the step was skipped. A five-factor scorecard (functional 30%, quality/security/accessibility 25%, testing 20%, process 15%, PR documentation 10%) gives a weighted score from 1 to 5, and the recommendation (Approve, Request Changes, Needs Further Verification) is computed so that a confirmed Critical or High finding always means Request Changes.

Instead of asking the reviewer to approve, an automatic quality gate re-checks the review (citations exist at the head commit, every requirement and process step covered, recommendation matches the scorecard, neutral wording, no instructions taken from PR content, assumptions listed), repairs it up to twice, and only then approves it. With `post`, it publishes **one GitHub review** (type Comment; it never approves or blocks the PR): each finding appears as a comment on its line in the PR's "Files changed" tab, and the report (verdict, scorecard, required changes, process gaps, missing tests) is the review summary. A finding on a line that isn't part of the diff goes into the summary instead, because GitHub only accepts comments on diff lines. If GitHub refuses the review, everything is posted as one plain comment instead. Without `post`, the summary and line comments are saved and the final summary prints the command to post them. Reviews are kept under `~/.krithi/reviews/` (outside the repository). Needs Python 3, git and the `gh` CLI logged in. Details: [`SKILL.md`](skills/review-pr/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/review-pr
```

Then restart Codex.

### Test

Open Codex anywhere and give it only the PR link:

```
$review-pr review https://github.com/<owner>/<repo>/pull/<n>
```

To also post the review on the PR once the quality gate passes (line comments on the code, report as the summary):

```
$review-pr review https://github.com/<owner>/<repo>/pull/<n> post
```

Optional: add an exercise brief or acceptance criteria if you happen to have them (never required):

```
$review-pr review PR 42; requirements: invoices must include every line item in the total, with tests for 0, 1 and many items
```

The skill itself asks nothing. If Codex still shows "allow this command?" prompts (for `gh`, `git fetch` or package installs), those come from Codex's approval setting. To run with no prompts, use `codex exec --sandbox danger-full-access '$review-pr review <PR link>'` or start Codex with `--ask-for-approval never --sandbox danger-full-access`, on a machine where giving the agent full access is acceptable.

If the skill does ask questions such as "what are the requirements?" or "shall I post?", you have a version from before it was automated; update it (below) and restart Codex.

What you get, for each review (in `~/.krithi/reviews/<owner>__<repo>/PR-<n>/`): `report-v<k>.md` (technical review, requirements coverage, process compliance table, scorecard, recommendation, feedback history), `scorecard-v<k>.json`, `evidence.json`, `history.jsonl`, `comment.md` (review summary) and `inline.json` (line comments), posted only with `post`. If you later disagree with something, just say so (optional): the feedback is re-checked against the evidence and saved as a new version. Every feedback event is also added to `~/.krithi/review-pr/learning-log.jsonl`; ask `$review-pr improve the skill from the feedback log` to get proposed changes, which are applied only after you approve them and the tests pass.

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/review-pr
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/review-pr
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/review-pr
```

### Uninstall

```
rm -rf ~/.codex/skills/review-pr
```

Reviews and the feedback log in `~/.krithi/reviews/` and `~/.krithi/review-pr/`, and comments already posted on PRs, are not removed with the skill.

## validate-pr

Validates one GitHub pull request by running it, and complements `review-pr` (which reads it). Give it the PR link. After the report (and after every retest), if [`update-ticket`](#update-ticket)/[`create-ticket`](#create-ticket) are installed and signed in it offers, with a yes first, to post the validation result as a ticket comment and log each confirmed application defect as its own ticket. It works out the requirements and acceptance criteria (linked issue, ticket, plan-builder files, PR description, or inferred and labelled), checks out the PR's exact head commit in an isolated worktree, and reads the change, the existing tests and the repository's conventions. It writes a **test plan** (requirements, test cases with positive, negative, boundary, accessibility and regression scenarios, Required or Optional, Automated or Manual) and **Playwright tests** whose titles carry the plan's test-case IDs; `test_plan.py` checks that every requirement has a test case and every automated case has a test. It then builds and launches the application for whatever stack it finds (Node, Python, JVM, .NET, Go, Ruby, PHP, static sites; monorepos by the folder the PR changes), waits until it answers, runs the tests with screenshots and traces forced on and no retries, and collects browser console errors and application logs.

Every failure is triaged as an **application defect** (with severity, requirement, expected and actual behaviour, reproduction steps and evidence), a **test-automation problem** (fixed in the test, never in the app) or an **environment issue**; defects the PR did not introduce are marked pre-existing. `verdict.py` computes the status from the evidence: **Passed**, **Failed**, **Blocked** (for example the app cannot start; the blocker, command, exit code and log tail are recorded, never a pass) or **Needs Manual Verification**. The skill never changes application code: `commit_tests.py` commits only test plans, tests, fixtures and test configuration, only the exact diff you approved, and asks again before a fast-forward push to the PR branch (fork PRs without maintainer edits get a patch instead).

**Two locations.** Committable artifacts (plan, specs, fixtures, Playwright config) go in the repository, following its conventions; if adding Playwright to the app would break its rules (a type-check that includes every `.ts` file, a lockfile policy), they go in a self-contained `e2e/` package. Execution evidence goes outside the repository, one folder per run, keyed by GitHub's owner, repository and PR number, so PR #12 in two repositories and every run of one PR stay separate:

```
~/.krithi/validate-pr-artifacts/github/<owner>/<repo>/pr-<n>/run-<UTC timestamp>-<sha12>/
    metadata.json   PR URL, repository URL, tested commit, timestamps, environment, app, tests, status
    results/  screenshots/  traces/  logs/  defects/  report/validation-report.md
```

Set `VALIDATE_PR_ARTIFACTS` to use another location. After the report you can challenge a defect (it is re-checked against the evidence and every change is recorded with its reason), ask for more scenarios, rerun selected tests, or retest after the author pushes fixes: a retest is a new run that marks each earlier defect Resolved, Still open or Needs verification. Needs Python 3.8+, git, the `gh` CLI logged in, and the application's own toolchain; Playwright browsers are installed when missing. Details: [`SKILL.md`](skills/validate-pr/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/validate-pr
```

Then restart Codex.

### Test

Open Codex in a clone of the repository the PR belongs to (or anywhere, with a full PR URL) and run:

```
$validate-pr validate https://github.com/<owner>/<repo>/pull/<n>
```

With acceptance criteria, and without offering to commit the tests:

```
$validate-pr validate PR 42 no-commit; acceptance criteria: quantity 0 shows "Quantity must be at least 1"
```

After the author pushes fixes:

```
$validate-pr retest https://github.com/<owner>/<repo>/pull/<n>
```

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/validate-pr
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/validate-pr
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/validate-pr
```

### Uninstall

```
rm -rf ~/.codex/skills/validate-pr
```

Validation evidence in `~/.krithi/validate-pr-artifacts/`, clones and worktrees in `~/.krithi/validate-pr/`, and test plans and tests committed to PRs are not removed with the skill.

## video-editor

Turns a raw recording into finished videos with very little manual editing. Point the agent at a podcast, webinar or training session (MP4 or MOV, one file or several clips from one session) and it returns a clean long-form video and a set of short clips. Everything runs on your machine with ffmpeg and a Whisper model; nothing is uploaded and no paid editing service is involved. The one exception is the optional voice step of a promo (below), which sends the approved script to HeyGen after asking you.

It works transcript first. It transcribes the recording, finds the gaps where nothing is happening (short pauses and long dead stretches, keeping any silent stretch where the picture is changing), and the agent proposes a **cut list**: where the real content starts and ends, which gaps and false starts to remove, and chapter markers. You see the cuts with the words around each one and the reason, and approve or edit them. Only then does it render. For shorts, the agent reads the transcript and proposes the strongest **30 to 90 second moments**, each with a hook, a one-line reason, a score, a title and a post caption, and renders only the ones you choose. Scripts check every list (no cut inside a word, clip lengths, opening words, overlaps, copy style) before anything renders.

Branding lives in one file, `assets/brand/brand.json`: logos, fonts, colours, intro and outro cards, lower-third and caption styles, loudness targets and a glossary of names for Whisper. The bundled defaults are lowtouch.ai's; pass `--brand` to use another.

**Long form** (`long.mp4`, `long.srt`, `chapters.txt`): dead air, long pauses, false starts and the chatter before and after the session cut; brand intro and outro; lower thirds; burned-in or sidecar (SRT) captions as you choose; loudness normalised to -16 LUFS; chapter timestamps ready to paste into YouTube.

**Shorts** (one folder per clip: `clip.mp4`, `clip.srt`, `meta.md`): 1080x1920 with the speaker kept in frame by a face-aware crop that changes only at cuts; a title over the first seconds; word-by-word captions with the current word highlighted; a lower third; a gradient end card; loudness at -15 LUFS; and `meta.md` with the title, post caption and reason.

**Explainer look** (a second style for shorts): ask for a "split-screen explainer" or "graphics above the speaker". A dark panel fills the top 40% of the frame with animated scenes (terminal, file tree, flow, checklist, chat bubble, steps, title, or a checked free-form scene) that start on the words they describe; the speaker fills the lower part, sized from their face, with monospace captions at the seam, a name tag, and optional call-to-action pills and a recap card. The scenes are drawn with HyperFrames (Apache 2.0), which needs Node.js 22+ and about 300 MB. A recording stored sideways (a normal phone video) is read upright.

**Snap look** (a third style for shorts): ask for the "snap template" or "the grid template". A light grid background; cards in the top zone (tiles that tick as each is said, count-up numbers) timed to the words that trigger them; the speaker in a rounded window below with the head rising over its top edge (a small person cut-out model, 4.6 MB, downloaded only after you agree); full-frame moments with a blue tag pill; word-by-word captions. The agent shows the cover text, every card and every full-frame moment and renders only after you approve. A 70 second clip takes about 8 to 15 minutes. Needs Node.js 22+ and HyperFrames like the explainer look. No name tag or end card.

**Promo** (no recording): ask for "a vertical promo video" from a brief or a voiceover. The agent writes a script from your facts only (a length check flags long sentences and words a voice may misread), shows the script and a scene plan for approval, makes the voice, and renders `promo.mp4`, `promo.srt` and `cover.png`: a gradient background, a header, an optional title, word-by-word captions and animated scenes in the middle (a growing pile, a timeline, stages with status pills, a grid, one big number, a privacy box, rows of "this becomes that", a statement, and a closing card with a button). Every scene starts on the words it shows, and every word on screen comes from your brief. The voice is made with HeyGen's `heygen` command-line tool signed in with your HeyGen account, which sends the approved script to HeyGen after asking you, and uses a small amount of your plan's credits (about 1 credit for a 50-second script in tests on a Creator plan); or bring your own audio file (MP3, WAV or M4A) and nothing is sent anywhere. `heygen` runs on Linux and macOS (use WSL on Windows).

**Filler sounds.** "Um" and "uh" are cut out by default (ask to keep them if you prefer), for the long video and for shorts, and are never shown in captions. Whisper normally leaves them out of its text, so the skill asks it to keep them (this makes transcription about a third slower). It then lines every real word up with the audio (a small speech model, a 95 MB download the first time) to get each word's true start and end, and cuts each filler where its sound is (not where the transcript says it is), keeps clear of the next word, trims the quiet left behind to a natural pause, and also cuts sounds in long pauses and fillers hidden inside stretched words. This takes about 10 s per minute of speech. It also cuts words said twice ("that, that") and short false starts of up to four words that are said again in the same words ("there is a certain, there are a certain guidelines"), keeping the last try; lists of parallel phrases are left alone. These are the only cuts that remove real words, so each one is listed with the words removed and you can ask for any to be left in. Some fillers can still stay in (ones the transcript never wrote, or said straight out of the end of a word); the skill says so and asks you to listen. In tests on one-minute recordings it removed most fillers (6 of 7 on two minutes that were not used to tune it, a small sample), so expect to listen and send the times of any that remain.

Re-running with different instructions is cheap. The transcript and the dead-air analysis are kept in `~/.krithi/video/<name>/`, so "find three more clips about security" or "cut more of the pauses" starts from the existing work instead of transcribing again.

**Limits to know about.** Face detection is simple: it suits one person facing the camera, and a panel or a side-by-side layout needs a check by eye. Speaker names are supplied by you, because Zoom, Meet and Restream files carry no speaker labels. Cutting false starts and choosing moments is the agent's judgement, so review the lists before approving. Export of the cut list to Premiere or DaVinci is not included yet.

**Needs:** Python 3.8+ (3.11 or 3.12 recommended), `ffmpeg` and `ffprobe` built with `libass` and `libx264`, about 1 GB of disk for the Python packages in a virtualenv under `~/.krithi/video/venv` (outside any repository), and about 0.5 GB for the default Whisper model, which downloads on first use. Transcription takes roughly 0.4 times the recording's length on a CPU-only laptop; a GPU is faster. The first time you use the skill it checks your machine and shows one list of anything missing (ffmpeg, Node.js, the Python packages, the graphics layer, and for promos HeyGen's tool and sign-in); it asks once and installs what it can on your yes, and shows the command for anything that needs an administrator password. Details: [`SKILL.md`](skills/video-editor/SKILL.md).

Install ffmpeg first if you do not have it (the skill checks and prints the right command for your system):

```
sudo apt install ffmpeg          # Debian or Ubuntu
brew install ffmpeg-full         # macOS (the plain "ffmpeg" formula has no libass, so captions fail)
winget install Gyan.FFmpeg       # Windows (the full build, not "Essentials")
```

### Install

In Codex:

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/video-editor
```

Then restart Codex.

In Claude Code, copy the skill folder into your personal skills folder:

```
git clone https://github.com/lowtouch-ai/krithi-skills.git
```

```
cp -r krithi-skills/skills/video-editor ~/.claude/skills/video-editor
```

Then start a new Claude Code session. The first time you use the skill it checks your machine and, with your agreement, sets up the Python virtualenv (`scripts/setup_env.py`).

### Test

Open Codex or Claude Code in any folder and run (in Codex use `$video-editor`; in Claude Code use `/video-editor`, or just describe what you want):

```
$video-editor edit /path/to/recording.mp4: a clean long video with SRT captions and a few shorts. The speaker is Alex Doe, Head of Product.
```

With notes:

```
$video-editor edit /path/to/webinar.mp4, focus on the pricing discussion and skip the first 10 minutes. Long video only, burned-in captions.
```

Several clips from one session:

```
$video-editor edit these clips as one session: /path/part1.mp4 /path/part2.mp4 /path/part3.mp4
```

A split-screen explainer from the same recording:

```
$video-editor make a split-screen explainer from /path/to/recording.mp4: graphics above the speaker. The speaker is Alex Doe, Head of Product.
```

A snap-template short from the same recording:

```
$video-editor make three shorts in the snap template from /path/to/recording.mp4. The speaker is Alex Doe, Head of Product.
```

A promo from a brief (the agent shows the script and asks before making the voice):

```
$video-editor I need a vertical promo video for <product>. Facts: <three to six facts>. Call to action: <what to do and where>. About 40 seconds. Make the whole video, including the voice. Put the finished files in /path/to/folder.
```

After the first run, ask for changes without starting over:

```
$video-editor find three more clips about security
```

### What you get

Working files stay under `~/.krithi/video/<name>/` (set `KRITHI_HOME` to change `~/.krithi`):

```
~/.krithi/video/<name>/
    source.json  transcript.json  transcript.md  analysis.json
    cutlist.json  clips.json  sentences.md
    renders/<run-id>/
        long.mp4  long.srt  chapters.txt
        clip-01-<title>/  clip.mp4  clip.srt  meta.md
```

Each render goes to a new folder, so earlier versions are kept. Your original recording is never modified.

### Update

To get the latest version, use either option, then restart Codex or start a new Claude Code session.

Option 1: in Codex, ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/video-editor
```

Option 2: remove the installed folder and install it again (the virtualenv and your working files are not affected):

```
rm -rf ~/.codex/skills/video-editor
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/video-editor
```

For Claude Code, pull the repository and copy the folder again:

```
git -C krithi-skills pull
```

```
rm -rf ~/.claude/skills/video-editor && cp -r krithi-skills/skills/video-editor ~/.claude/skills/video-editor
```

### Uninstall

```
rm -rf ~/.codex/skills/video-editor ~/.claude/skills/video-editor
```

To also remove the virtualenv and your working files: `rm -rf ~/.krithi/video`.
## status-bar

Adds a permanent status line to the bottom of the screen: repo (project folder) name, branch, PR number (or `no-pr`), model, and context used, for example `website · main · #25 · GPT-6-Sol · ctx 84K (42%)`. The context percent is of a 200k token budget and is not capped, so 300K shows `150%` (green, yellow from 80%, red from 100%). The PR number is looked up in the background, so it can show `no-pr` for a few seconds after the first render. Details: [`SKILL.md`](skills/status-bar/SKILL.md).

### Before you start

- **Codex with the "Custom status line" experiment.** This is the only way Codex can show tokens against a 200k budget. Codex's built-in items cannot (see "Built-in items only" below).
- **Python 3** (`python3`, or `python` on Windows) and **git**. The PR number also needs the **`gh` CLI**, logged in (`gh auth status`).
- **Run everything in the same environment Codex runs in.** Windows and WSL have separate `~/.codex` folders, so a setup done in one does not apply to Codex in the other.

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/status-bar
```

Restart Codex so it picks up the new skill.

### Set up in Codex

1. Open Codex in any repository and run:

   ```
   $status-bar
   ```

   Codex runs the skill's installer. It backs up `~/.codex/config.toml` (to `config.toml.bak`), turns on `tui_extensions_statusline` there, and registers a small local provider with `codex mcp add status-bar -- ...`. Codex may ask you to approve these steps because they write outside your project.

   If the approval is refused, or `codex` is not on the PATH inside Codex, run it yourself in a terminal in the same environment (use `python` on Windows):

   ```
   python3 ~/.codex/skills/status-bar/scripts/install.py
   ```

   If it prints a `codex mcp add status-bar -- ...` command instead of running it, copy and run that command too.

2. Restart Codex.
3. Type `/statusline`. The menu offers to choose a status line provider or to create a custom one. Pick **Choose a status line provider**, not the custom option.
4. In the provider list, select **Status bar**. The list also has **Default status line**; leave that for later (see below).

The bar appears in the footer. You only do steps 3 and 4 once; the choice is remembered.

### Switch back, or use built-in items only

- **Back to Codex's normal footer:** `/statusline` → **Choose a status line provider** → **Default status line**. Nothing is uninstalled, so you can switch to **Status bar** again at any time.
- **Built-in items only:** `python3 ~/.codex/skills/status-bar/scripts/install.py --mode builtin` sets Codex's own `tui.status_line` items (project name, branch, PR number, model, context). This needs no provider, but the context is a percent of the model's own window, not of 200k.

### Troubleshooting

| What you see | What to do |
|---|---|
| **Status bar** is not in the provider list | Open `/experimental`, turn on **Custom status line**, restart Codex, then try `/statusline` again. Check that `codex mcp list` shows `status-bar`. |
| The footer says **Status line timed out** (often with `1 warning · f2 to view`) | See "If the footer says Status line timed out" below. |
| The footer shows an error, or stops updating | Codex stops polling after an error or a timeout. Open `/statusline` and select **Status bar** again. |
| The bar still shows an old percent after updating the skill | Codex runs the file registered with `codex mcp add`. Update the files at that path, then quit and reopen Codex. `codex mcp list` shows the path. |
| PR shows `no-pr` but a PR exists | `gh` must be installed and logged in, and the branch must have an open PR. Give it a few seconds after the first render. |
| Repo shows only a folder name | Expected: the repo name is the project folder, not `owner/repo`. |

### If the footer says "Status line timed out"

Codex gives the provider 1 second to answer each time it refreshes the footer. If one answer is slower, Codex stops asking and shows this message. It does not recover by itself. Work through these in order:

1. **Update the skill and restart.** Current versions read the branch from `.git/HEAD` without starting `git` (starting `git` is slow on Windows). Update the skill folder (re-run `$skill-installer`, or copy the new files), then quit and reopen Codex.
2. **Run the diagnostic** in a terminal, in the same environment Codex runs in, from a repository folder (use `python` on Windows):

   ```
   python3 ~/.codex/skills/status-bar/scripts/diagnose.py
   ```

   It starts the provider the way Codex does and times it against the 1-second limit (`OK` under 0.5s, `SLOW` up to 1s, `FAIL` over 1s). It also checks that the feature is on in `config.toml`, that `status-bar` is registered and which file Codex runs, and whether `gh` is logged in. It changes nothing. Fix whatever is marked `FAIL` or `WARN`:

   | Diagnostic says | Fix |
   |---|---|
   | `provider start + first reply` is `SLOW` or `FAIL` | Python starts slowly. On Windows, install python.org Python (the Microsoft Store `python` alias is slow), or antivirus is scanning it; exclude the skill folder. |
   | `footer read` is `SLOW` or `FAIL` | Send the output to the skill maintainers. A read should take milliseconds. |
   | `feature ... not enabled` | Run `install.py`, or turn on **Custom status line** in `/experimental`. |
   | `status-bar is not registered` | Run `install.py`, or the `codex mcp add status-bar -- ...` command it prints. |
   | `Codex runs a different copy` | Update the file at the path shown by `codex mcp list`. |

3. **Select the provider again.** Restart Codex, then `/statusline` → **Choose a status line provider** → **Status bar**.
4. **Read the warning.** Press **F2** in Codex to see the exact warning text. Include it if you report the problem.
5. **Still stuck?** Use Codex's own items, which cannot time out: `python3 ~/.codex/skills/status-bar/scripts/install.py --mode builtin`. The context is then a percent of the model's own window, not of 200k. Switch back any time with `/statusline` → **Default status line**.

### Set up in Claude Code

Claude Code uses a status-line command instead of a provider. Copy the folder to `~/.claude/skills/status-bar`, then run:

```
python3 ~/.claude/skills/status-bar/scripts/install.py --host claude
```

(or ask Claude Code to set up the status bar). It sets `statusLine` in `~/.claude/settings.json` to the skill's `statusbar.py`, which prints `owner/repo · branch · #PR or no-pr · model · ctx 84K (42%)`. Restart Claude Code. The installer saves `settings.json.bak` first and only changes the `statusLine` key.

### Uninstall

Run the installer's uninstall first, in the same environment Codex runs in. It removes the `tui_extensions_statusline` setting (or the built-in `status_line` in `--mode builtin`) from `~/.codex/config.toml` and runs `codex mcp remove status-bar`. Then delete the skill folder:

```
python3 ~/.codex/skills/status-bar/scripts/install.py --uninstall
rm -rf ~/.codex/skills/status-bar
```

Deleting the folder alone leaves the `status-bar` MCP server registered with a script that no longer exists. In Claude Code, run `install.py --host claude --uninstall` before deleting `~/.claude/skills/status-bar`. The installer keeps a `.bak` copy of each config file it edits.

## frontend-design

Use it to design a new screen or fix a UI problem in an existing one. It has two layers. The method is the full text of Claude Code's `frontend-design` skill: ground the design in its subject, plan, review against the brief, build, critique, and write good interface copy. Our guidelines add conventions for how screens are built and behave: tokens instead of raw colors, light and dark themes, type minimums and WCAG AA contrast, the app shell and page containers, tables and boards, drawers and modals (and when to use which), forms and feedback. The guidelines are brand-neutral. The skill follows the project's own design system and does not impose a palette or fonts. Details: [`SKILL.md`](skills/frontend-design/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/frontend-design
```

### Test

Open Codex in the project you are working on and run:

```
$frontend-design add a drawer for editing an invoice, with status, due date and notes
```

To fix an existing screen:

```
$frontend-design the orders table is unreadable in dark mode and the delete button has no visible focus state
```

### Update

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/frontend-design
```

### Uninstall

```
rm -rf ~/.codex/skills/frontend-design
```

## test-coverage

An independent functional test coverage assessment, done the way an experienced QA lead would do it. The **test basis** is the README: it must have been produced by [`repo-readme-generator`](#repo-readme-generator) (its footer records the commit it was verified against), and `readme_gate.py` checks that no functional source has changed since then and runs the generator's drift check. A missing or hand-written README stops the assessment; a stale one makes the skill ask whether to update it first or proceed with the report marked stale.

The skill first asks which report you need:

| Report | Contents |
|---|---|
| High-level | Overall functional coverage %, coverage by functional area, scenario type and priority, areas with missing or partial coverage, key findings and recommendations. |
| Detailed | Everything above, plus each README use case mapped to its Playwright tests (fully, partially or not covered), positive, negative and edge-case analysis, a requirements traceability matrix (use case → scenario → test → static status → last run), prioritized gaps with proposed test cases, test suite health (unmapped and inactive tests) and functionality found in the code but not in the README. |

**How the numbers are made measurable.** Use cases come from the README, each citing its line. Positive, negative and edge-case scenarios come from the code: every negative or edge scenario cites the `file:line` of the validation, guard, limit or error branch that handles it, so the denominator is not invented. A scenario is covered only by an active Playwright test (not skipped, fixme or conditionally skipped) that drives it and asserts its outcome; links rest on reading the test, never on its title. `coverage.py` rejects citations that do not exist and computes every percentage, so two runs on the same commit give the same figures.

**Documented coverage vs execution.** Static coverage says a test exists that would verify the scenario. Execution results are reported separately, only from an existing Playwright JSON reporter file or JUnit XML, with the time they ran and whether they are older than the HEAD commit. The skill does not run the app or the tests unless you ask (use [`validate-pr`](#validate-pr) for that). It never changes code, tests or the README, and writes only under `docs/test-coverage/` (report, `coverage-map.json`, `test-inventory.json`, `metrics.json`), without committing. Needs Python 3.8+, git and [`repo-readme-generator`](#repo-readme-generator) (it creates the README this skill assesses against). The README check runs first, before any question; when it blocks, the skill gives the exact commands to run next, including installing `repo-readme-generator` if it is missing. Details: [`SKILL.md`](skills/test-coverage/SKILL.md).

### Install

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/test-coverage
```

It needs `repo-readme-generator` as well; install it too if you have not already:

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/repo-readme-generator
```

Then restart Codex.

### Test

Open Codex in the repository you want to assess. If it has no README from `repo-readme-generator` yet, create one first with `$repo-readme-generator create the README for this repo` (choose README only). Then run:

```
$test-coverage assess the functional test coverage of this repo
```

Straight to a detailed report, with execution results from an earlier run:

```
$test-coverage detailed report, test results in playwright-report/results.json
```

### Update

To get the latest version, use either option, then restart Codex.

Option 1: ask the installer to update from the URL:

```
$skill-installer update https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/test-coverage
```

Option 2: remove the installed folder and install it again:

```
rm -rf ~/.codex/skills/test-coverage
```

```
$skill-installer install https://github.com/lowtouch-ai/krithi-skills/tree/main/skills/test-coverage
```

### Uninstall

```
rm -rf ~/.codex/skills/test-coverage
```

Reports under `docs/test-coverage/` in assessed repositories are not removed with the skill.

## Uninstalling from inside Codex

`$skill-installer` can only list and install skills; it has no uninstall command. You can still ask Codex to do the removal in plain language:

```
Delete the skill folder ~/.codex/skills/appsec-static-audit
```

Codex runs the delete for you. The folder is outside your project, so Codex asks you to approve the command. Restart Codex afterwards so the skill list refreshes. Do not remove the skills in `~/.codex/skills/.system/` (for example `skill-installer`); Codex manages those. If you use Codex inside WSL, the skills live in the WSL home directory, not the Windows one.
