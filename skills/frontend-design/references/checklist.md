# Review checklist

Run this before handing back a new screen, and against an existing screen when fixing an issue.
Report what you checked and what failed.

## Design system and tokens (`guidelines.md`)

- [ ] Used the project's existing tokens, components and patterns. Anything new is justified in one
      line.
- [ ] No raw color values or palette names in components. Colors are tokens with roles.
- [ ] Every color has a light and a dark state. Both themes were checked.
- [ ] Success, warning, error and info use their semantic roles, and meaning is not carried by color
      alone.

## Type and accessibility (`guidelines.md`, `verification.md`)

- [ ] Body text is 16px or larger, labels and metadata 14px or larger, nothing under 12px.
- [ ] Text contrast 4.5:1 (3:1 for large text), and controls and focus rings 3:1, in every theme and
      state, checked against the real rendered background.
- [ ] Visible keyboard focus on every control, a sensible tab order, accessible names on icon-only
      buttons, labels on fields, alerts announced. Tabbed through manually, not assumed.
- [ ] Dialogs trap and return focus. Tap targets are 44px or more on small screens.
- [ ] Any new animation answers a user action and respects reduced motion (checked by toggling it).
- [ ] An automated audit (`npx @axe-core/cli` or `pa11y`, per `verification.md`) ran where the
      environment allows it, with no unresolved Critical or Serious findings.
- [ ] Copy is sentence case and active, buttons say what they do, errors say how to fix, empty states
      invite an action. No fabricated data, filler labels, themed replacements for standard copy, or
      unicode-glyph icons (`guidelines.md` §8).

## Structure (`layout.md`)

- [ ] Fits the app shell: the right page container, one standard page padding, a title entry for
      the route.
- [ ] Lists use the shared search toolbar and a table or board, not a new view type. Applied filters
      are visible.
- [ ] Long text uses a line clamp where context matters. Less important table columns hide as the
      screen narrows.
- [ ] Editing an existing record is a drawer, creating or confirming is a modal.
- [ ] Drawers: pinned header and footer, only the body scrolls, a header close button plus a
      separate footer Cancel, a Save, inline delete confirmation, does not close on backdrop click.
- [ ] Stacking uses a `zIndex` prop applied inline, children at +10, no hardcoded stacking classes.
- [ ] Forms use the shared field style, a shared date component, labelled fields and errors beside
      the field.
- [ ] One feedback pattern is used (inline alert or the project's toast), with semantic roles.
- [ ] Works down to a phone width. Screenshotted (or reasoned through, if not runnable) at 1440,
      1024, 768 and 390px per `verification.md`.

## Component structure (`component-architecture.md`)

- [ ] New components are colocated (implementation, tests, hook, types together), following the
      project's existing structure where it has one.
- [ ] Composition over configuration: no component with a long, still-growing prop list where
      children would do.
- [ ] Data fetching and loading/error/empty-state handling are separated from presentation.
- [ ] State lives at the simplest level that covers its sharing need; no prop drilled through more
      than about three uninvolved components.

## For a fix

- [ ] The change is the smallest that resolves the issue and names the rule it restores.
- [ ] Nothing unrelated was restyled. Problems noticed but not touched are listed.
- [ ] Re-checked in light and dark, at a narrow width, and with the keyboard.
