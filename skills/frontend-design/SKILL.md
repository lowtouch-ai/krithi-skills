---
name: frontend-design
description: Design new screens and fix UI issues in web applications with distinctive, intentional visual design plus solid conventions for structure, behaviour and accessibility. Reads the project's own UX/branding standard from a `FRONTEND.md` (or `frontend-design.md`) file at the repo root first, or helps create one from samples, a URL, screenshots or a code scan if none exists yet, then combines the standard frontend-design method (plan, review, build, critique, writing) with our guidelines for tokens, light and dark themes, type minimums, WCAG AA contrast, app shell, page containers, tables and boards, drawers and modals, forms and feedback. Brand-neutral: it follows the project's own design system and does not impose a palette or fonts. Use when asked to design, build, restyle or review a screen, page, drawer, modal, form or component, or to fix a layout, spacing, color, contrast, theme or responsive problem in existing UI, or any ticket classified as a UI/accessibility change.
---

# Frontend design

Two layers work together:

- **Method** (`references/design-method.md`): the standard `frontend-design` guidance. It covers how to
  ground a design in its subject, make deliberate choices of palette, type and layout, plan before
  building, critique the result, and write interface copy.
- **Our guidelines** (`references/guidelines.md`, `references/layout.md`): conventions that make a
  screen robust and consistent. These are tokens, themes, type minimums, contrast, how overlays and
  forms behave, and how app screens are organized. They are brand-neutral. They say nothing about
  which colors or fonts to use.

`<skill-dir>` is the folder containing this file. Read the references as needed:

| File | Read it for |
|---|---|
| `FRONTEND.md` (repo root) | The project's own UX/branding standard, if one has been recorded. See Step 0. |
| `references/design-method.md` | The full `frontend-design` method: principles, plan then critique, writing |
| `references/guidelines.md` | Tokens, light and dark themes, semantic color, type scale and minimums, contrast, shape, motion, copy |
| `references/layout.md` | App shell, page containers, tables and boards, drawers and modals, forms, feedback, page recipes |
| `references/component-architecture.md` | File structure, composition over configuration, container/presentation split, state-management choice, reference-led design when there is no system |
| `references/verification.md` | Concrete checks before handing back: rendered sizes, automated a11y audit commands, manual keyboard/zoom/contrast pass |
| `references/checklist.md` | The review checklist for new screens and fixes |
| `scripts/frontend_standard.py` | Checks for and writes the standard file. See Step 0. |

## Autonomous mode (Krithi headless runs)

Active when the request contains `autonomous`, or the environment has `KRITHI_AUTONOMOUS=1`. In this mode **nothing is asked of a human**: every question or approval point in this skill is answered by the rule below, the answer is recorded in the output under "Automated decisions", and the run continues. Krithi's own gates (G1 plan approval, G2 review policy) are the real approvals; the host workflow performs them, not this skill.

- **Step 0, file present:** read it and proceed (unchanged).
- **Step 0, file missing:** use, in order, a link given in the request or ticket, then references given in the request; otherwise scan the code and write the standard with `frontend_standard.py write --source scan --approved`. For this run, the request containing `autonomous` is the approval; the new file appears in the PR diff, where it is reviewed. Record the source in "Automated decisions".
- **Unclear UI request:** choose the interpretation that best matches the ticket's wording and label it an assumption. It is a blocker only if two interpretations would change different screens.

**Blocker protocol.** The only permitted stop is a blocker: a requirement or input that is missing, contradictory or unreadable such that the work cannot be done or judged without guessing, or a missing capability (no repository access, no credentials, tooling that cannot be installed unattended). Do not guess past a blocker. Stop, make no further changes, and print as the **last line** of the output one JSON object:

`KRITHI_BLOCKER {"blocker": true, "step": "<step>", "question": "<the single question that unblocks>", "needs": "requirements|plan|access"}`

Everything else (naming, scope, branch, wording, ordering, optional settings) is decided by the rules here and never raised as a question. Autonomous mode never relaxes the hard rules: no secrets, no force-push, no history rewriting, no discarding of existing work, no pushing to a default or protected branch.

## Step 0: Read the project's design standard

Before Mode 1 or Mode 2, look for a single standard file at the repo root: **`FRONTEND.md`**
(preferred) or `frontend-design.md`. Frontend standards are usually shared across all of a client's
apps and come from one place, so this file is the project's source of truth for UX and branding. It
overrides `guidelines.md`, `layout.md` and `design-method.md` wherever it speaks, and feeds "Find the
design system" in Mode 1 step 2 and Mode 2 step 2.

Check first:
```bash
python3 <skill-dir>/scripts/frontend_standard.py check --root <repo root>
```

### Case 1: the file exists
Read it (the script's `path` tells you which name was found). If `is_link_pointer` is true, the
file only points at a central source; open and read that source instead of treating the pointer
text as the standard. Otherwise the file holds the standard directly. Either way, use it as the
project's design system and proceed; do not ask anything.

### Case 2: the file is missing — ask in two stages, in order

**Stage A: do they have the file or a link to it?** Ask, and wait:
> I don't see a `FRONTEND.md` (or `frontend-design.md`). Do you have the standard itself (a file,
> a link to a Git file, or any public URL), or is it something you have another way?

- **A link (URL, or a file in another repo you can reach):** try to read it.
  - **Readable:** record the link, not a copy of its content:
    ```bash
    python3 <skill-dir>/scripts/frontend_standard.py write --root <repo root> --source link --link <url>
    ```
    **Decision: store the link, re-read it every run, never snapshot its content.** A client's
    frontend standard is usually shared across every one of their apps from one place, so keeping
    `FRONTEND.md` a pointer means every app stays aligned when the source changes, instead of
    drifting from a copy frozen on the day it was first read. Apply what you read from the link the
    same way you would apply a standard stated directly.
  - **Not readable** (private repo, needs auth, offline): say so, and ask the user to paste the
    content instead. Once pasted, treat it as Stage B's "they have something" case below.
- **A file they hand you directly** (not a fetchable link): treat its content the same as pasted
  references in Stage B.
- **Neither:** go to Stage B.

**Stage B: do they have references instead?** Ask, and wait:
> Do you have screenshots, written instructions, or documents I should use instead?

- **They have something:** write exactly what they give you (described screenshots, pasted
  instructions, document contents) into a content file, then:
  ```bash
  python3 <skill-dir>/scripts/frontend_standard.py write --root <repo root> --source references --content-file <path>
  ```
  Then proceed using that file.
- **They have nothing:** ask, and wait:
  > Can I go and find it, by scanning the existing code for your current UI standard?
  - **Yes:** scan the project the way Mode 1 step 2 does (tokens, theme config, components,
    repeated patterns). **Before saving, show the user a short summary** of what you found, marking
    every inferred item as such, and leaving out anything you could not find rather than guessing
    it. Only after they approve:
    ```bash
    python3 <skill-dir>/scripts/frontend_standard.py write --root <repo root> --source scan --content-file <path> --approved
    ```
    The script refuses a scan write without `--approved`, so a partly-inferred standard is never
    saved silently. Proceed using the saved file.
  - **No:** proceed with Mode 1/2 using `guidelines.md`'s defaults only, and say in your report that
    no project standard was found or recorded. This is the condition under which Mode 1 step 2's
    reference-led fallback applies.

Once `FRONTEND.md` (or `frontend-design.md`) exists, read it at the start of every later run. Do
not ask again while it is present; if the user wants it changed, they can edit the file or ask you
to update it (pass `--force` to replace it).

## Hard rules

1. **Follow the project's own design system first.** Before designing or fixing, read `FRONTEND.md`
   (Step 0), then look for the project's tokens, theme config, components and style guide, and use
   them. Do not impose a new palette, typeface or component set on an existing product. When there is
   no design system anywhere, make one deliberate set of choices with the method and define them as
   tokens, and offer to save them to `FRONTEND.md`.
2. **Our guidelines are the floor, the method is the craft.** Apply `guidelines.md` and `layout.md`
   for behaviour, structure and accessibility. Apply the method for the visual character. They do
   not conflict: one is about how it works and how it is built, the other about how it looks and
   reads.
3. **Tokens, not literals.** No raw color values in components. Every color works in light and dark.
4. **Reuse before you build.** Use an existing component or pattern when one fits. Do not create a
   second way to do something the product already does.
5. **Do not copy drift.** If existing code breaks these guidelines (raw colors, a drawer that closes
   on backdrop click), follow the guideline, not the old code, in what you write.
6. **Stay in scope.** In a fix, change only what the issue needs. List other problems you noticed
   instead of fixing them. **Refinement preserves, redesign replaces:** a fix or refinement keeps
   the incumbent identity, behavior and copy outside what it touches; a redesign (Mode 1 on an
   existing screen) treats the old look as evidence, not a baseline to partially keep. Do not split
   the difference by polishing pieces of a look you were asked to replace.
7. **Check your work.** Follow `references/verification.md`: both themes, the sizes it ships at,
   keyboard focus, contrast, an automated audit where the environment allows it. Say what you could
   not check.

## Mode 1: design a new screen

1. **Understand the job.** One sentence each: who uses the screen, what they need to do, what it
   handles. If the request is unclear, ask one focused question rather than guessing.
2. **Find the design system.** Start from `FRONTEND.md` (Step 0), then locate the project's tokens,
   components and existing similar screens, and note what to reuse. If Step 0 ended with no standard
   recorded (for example, the user declined the scan) and there is no design system in the code
   either, say so, plan to define tokens, and use the reference-led method in
   `references/component-architecture.md` to ground the choice in evidence rather than inventing
   from scratch.
3. **Place it.** Choose the page container, the view (table or board), and the overlay type from
   `layout.md`. Edit an existing record is a drawer, create or confirm is a modal.
4. **Plan before code.** Write the short plan the method asks for: the tokens (color, type, layout)
   taken from the project or defined fresh, an ASCII wireframe, the text hierarchy, and the states
   (empty, loading, error, success). Review it against the brief, and revise anything that reads like
   a generic default. Keep what the project already decided.
5. **Build.** Compose from existing components and tokens, following `references/component-architecture.md`
   for structure and state. Write real, specific copy, not placeholder text (`guidelines.md` §8).
6. **Critique.** Remove decoration that carries no information. Run `references/checklist.md` and
   `references/verification.md`. Fix what fails, then report what you built, what you reused, and
   anything new you introduced and why.

## Mode 2: fix a UI issue

1. **Reproduce.** Identify the screen, theme, viewport and state where it goes wrong. If you cannot
   run it, reason from the code and say so.
2. **Name the cause.** Check `FRONTEND.md` first, then find which guideline or design-system rule it
   breaks (a hardcoded color, a missing dark state, text under the minimum size, low contrast, a
   missing Cancel, a drawer that closes on backdrop click, a broken stacking order). If nothing is
   broken, treat it as a design question for that part and use Mode 1.
3. **Make the smallest fix** that restores the rule. Prefer swapping a token or class over
   restructuring markup.
4. **Re-check** with the "For a fix" part of `references/checklist.md`.
5. **Report** the cause, the change, the rule it restores, and related problems you saw but left.

## Output

Be brief. For a new screen: the plan, the files changed, what was reused, anything new. For a fix:
cause, change, rule, how you checked. Report checks you could not run as not run.
