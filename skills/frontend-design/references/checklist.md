# Review checklist

Run this before handing back a new screen, and against an existing screen when fixing an issue.
Each line names the rule and the file that owns it. Report what you checked and what failed.

## Color and theme (`guidelines.md`)

- [ ] Every color is an `lt-*` token (or the approved green pairing). No hex, no `red-*`,
      `emerald-*`, `amber-*`, no new Tailwind color.
- [ ] Every color has a light and a dark state. Both themes were checked.
- [ ] Destructive and error use `lt-accent`; warning uses `lt-lavender`; success uses the green tokens.
- [ ] Bright colors (`lt-accent`, `lt-green`) used as text were contrast-checked on their background.

## Type and accessibility (`guidelines.md`)

- [ ] Body text is 16px or larger, labels and metadata 14px or larger, nothing under 12px.
- [ ] Text contrast 4.5:1 (3:1 for large text); controls and focus rings 3:1.
- [ ] Visible keyboard focus on every control; icon-only buttons have `aria-label`; alerts have
      `role="alert"`; tap targets are 44px or more on small screens.
- [ ] Any new animation answers a user action and respects `prefers-reduced-motion`.
- [ ] Copy is sentence case, active voice, buttons say what they do, errors say how to fix.

## Structure (`layout.md`)

- [ ] Uses the app shell. A fixed-height page uses `calc(100vh - 45px)`, a scrollable page uses
      `p-5 min-h-screen`.
- [ ] A new route has a page-title entry.
- [ ] List pages use the shared search toolbar; the view is a table or Kanban, not a new type.
- [ ] Kanban titles use `line-clamp-2`; "Load more" uses the right variant for table or Kanban.
- [ ] Editing an existing record is a drawer; creating or confirming is a modal.
- [ ] Drawers: pinned header and footer, only the body scrolls, header close button plus separate
      footer Cancel, green Save, inline delete confirmation, never closes on backdrop click.
- [ ] Stacking uses a `zIndex` prop applied inline, children at `zIndex + 10`, no `z-[N]` class.
- [ ] Dates use `DateInput`. Durations are hour plus minute.
- [ ] Radius, shadow and icon sizes follow the conventions in `guidelines.md` section 5.
- [ ] Reused an existing component or pattern where one exists. Anything new is justified in one line.

## For a fix

- [ ] The change is the smallest that resolves the issue and names the rule it restores.
- [ ] Nothing unrelated was restyled. Known gaps that were noticed but not touched are listed.
- [ ] The fix was re-checked in light and dark, at a narrow width, and with the keyboard.
