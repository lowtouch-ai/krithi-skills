---
name: frontend-design
description: Design new screens and fix UI issues in web applications with distinctive, intentional visual design plus solid conventions for structure, behaviour and accessibility. Combines the standard frontend-design method (plan, review, build, critique, writing) with our guidelines for tokens, light and dark themes, type minimums, WCAG AA contrast, app shell, page containers, tables and boards, drawers and modals, forms and feedback. Brand-neutral: it follows the project's own design system and does not impose a palette or fonts. Use when asked to design, build, restyle or review a screen, page, drawer, modal, form or component, or to fix a layout, spacing, color, contrast, theme or responsive problem in existing UI.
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
| `references/design-method.md` | The full `frontend-design` method: principles, plan then critique, writing |
| `references/guidelines.md` | Tokens, light and dark themes, semantic color, type scale and minimums, contrast, shape, motion, copy |
| `references/layout.md` | App shell, page containers, tables and boards, drawers and modals, forms, feedback, page recipes |
| `references/checklist.md` | The review checklist for new screens and fixes |

## Hard rules

1. **Follow the project's own design system first.** Before designing or fixing, look for the
   project's tokens, theme config, components and style guide, and use them. Do not impose a new
   palette, typeface or component set on an existing product. When there is no design system, make
   one deliberate set of choices with the method and define them as tokens.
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
   instead of fixing them.
7. **Check your work.** Both themes, a narrow width, keyboard focus, contrast. Take a screenshot if
   the environment can run the app. Say what you could not check.

## Mode 1: design a new screen

1. **Understand the job.** One sentence each: who uses the screen, what they need to do, what it
   handles. If the request is unclear, ask one focused question rather than guessing.
2. **Find the design system.** Locate the project's tokens, components and existing similar
   screens, and note what to reuse. If there is none, say so and plan to define tokens.
3. **Place it.** Choose the page container, the view (table or board), and the overlay type from
   `layout.md`. Edit an existing record is a drawer, create or confirm is a modal.
4. **Plan before code.** Write the short plan the method asks for: the tokens (color, type, layout)
   taken from the project or defined fresh, an ASCII wireframe, the text hierarchy, and the states
   (empty, loading, error, success). Review it against the brief, and revise anything that reads like
   a generic default. Keep what the project already decided.
5. **Build.** Compose from existing components and tokens. Write real, specific copy, not
   placeholder text.
6. **Critique.** Remove decoration that carries no information. Run `references/checklist.md`. Fix
   what fails, then report what you built, what you reused, and anything new you introduced and why.

## Mode 2: fix a UI issue

1. **Reproduce.** Identify the screen, theme, viewport and state where it goes wrong. If you cannot
   run it, reason from the code and say so.
2. **Name the cause.** Find which guideline or design-system rule it breaks (a hardcoded color, a
   missing dark state, text under the minimum size, low contrast, a missing Cancel, a drawer that
   closes on backdrop click, a broken stacking order). If nothing is broken, treat it as a design
   question for that part and use Mode 1.
3. **Make the smallest fix** that restores the rule. Prefer swapping a token or class over
   restructuring markup.
4. **Re-check** with the "For a fix" part of `references/checklist.md`.
5. **Report** the cause, the change, the rule it restores, and related problems you saw but left.

## Output

Be brief. For a new screen: the plan, the files changed, what was reused, anything new. For a fix:
cause, change, rule, how you checked. Report checks you could not run as not run.
