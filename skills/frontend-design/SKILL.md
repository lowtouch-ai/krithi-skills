---
name: frontend-design
description: Design new screens and fix UI issues in our app so they match the front-end design we already use, its tokens, components, and layout conventions, instead of generic design rules. Covers the app shell, page containers, Kanban and table views, drawers and modals, forms, alerts, light and dark themes, typography minimums and WCAG AA. Combines our design guidelines with the frontend-design method (plan, review, build, critique). Use when asked to design, build, restyle or review a screen, page, drawer, modal, form or component, or to fix a layout, spacing, color, contrast, theme or responsive problem in existing UI.
---

# Frontend design

Build screens that look like they already belong to the app. The visual identity is decided: use the
existing tokens, components and layout patterns. Use the design method only for how a screen is
organized, what it says, and how it is critiqued.

`<skill-dir>` is the folder containing this file. Read the files in `references/` as needed:

| File | Read it for |
|---|---|
| `references/guidelines.md` | Color tokens, theme rules, typography minimums, contrast, shape, motion, copy |
| `references/layout.md` | App shell, page containers, views, drawers, modals, forms, alerts, page recipes, known gaps |
| `references/design-method.md` | The full `frontend-design` method: principles, plan then critique process, writing |
| `references/checklist.md` | The review checklist for new screens and fixes |

## Hard rules

1. **The existing system wins.** Where `design-method.md` says to take aesthetic risk or avoid
   defaults, ignore that for palette, typeface, radius, shadow and page structure. Those are fixed by
   `guidelines.md` and `layout.md`.
2. **Tokens only.** No hex values, no new Tailwind colors, and no red. Every color works in light and
   dark.
3. **Reuse before you build.** Use an existing component or pattern when one fits. Do not create a
   second way to do something the app already does (a new list view, a new overlay type, a new alert
   style, a raw date input).
4. **Do not copy drift.** `layout.md` lists known gaps and older code that breaks the rules. Follow
   the rule, not the old code.
5. **Stay in scope.** In a fix, change only what the issue needs. List other problems you noticed
   instead of fixing them.
6. **Check your work.** Both themes, a narrow width, keyboard focus, contrast. Take a screenshot if
   the environment can run the app. Say what you could not check.

## Mode 1: design a new screen

1. **Understand the job.** One sentence each: who uses the screen, what they need to do, which entity
   it handles. If the request is unclear, ask one focused question rather than guessing.
2. **Place it in the shell.** Choose a scrollable or fixed-height page, add the route's page title,
   and choose the view (table or Kanban) from `layout.md`. Do not add a new view type.
3. **Choose containers by operation.** Edit an existing record is a drawer. Create or confirm is a
   modal. Use the drawer and modal requirements in `layout.md`.
4. **Write a short plan before code.** A compact outline in the shape the design method asks for,
   filled from our system rather than invented: the components you will reuse, an ASCII wireframe of
   the layout, the text hierarchy (which sizes and weights), and the states (empty, loading, error,
   success). Check the plan against `guidelines.md` and `layout.md` and name anything new.
5. **Build.** Compose from existing components and the documented class patterns. Write real,
   specific copy (see the writing section of the method), not placeholder text.
6. **Critique.** Remove anything decorative that does not carry information. Run
   `references/checklist.md`. Fix what fails, then report what you built, what you reused, and any
   new component or pattern you introduced and why.

## Mode 2: fix a UI issue

1. **Reproduce.** Identify the screen, the theme, the viewport and the state where it goes wrong.
   If you cannot run it, reason from the code and say so.
2. **Name the rule.** Find which guideline the screen breaks (a hardcoded color, a missing dark
   state, text under 14px, a `z-[N]` class, `truncate` on a Kanban title, a missing Cancel, a
   drawer that closes on backdrop click, low contrast). If none is broken, the problem may be a
   new design question: say so and treat it as Mode 1 for that part.
3. **Make the smallest fix** that restores the rule. Prefer swapping a class or token over
   restructuring markup.
4. **Re-check** with the "For a fix" part of `references/checklist.md`.
5. **Report** the cause, the change, the rule it restores, and any related gaps you saw but left
   alone.

## Output

Be brief. For a new screen: the plan, the files changed, what was reused, anything new. For a fix:
cause, change, rule, how you checked. Report checks you could not run as not run.
