# Visual and accessibility guidelines

Brand-neutral rules that apply to any interface. They do not choose a palette, typeface or visual
style. That comes from the project's own design system, or, if there is none, from the design plan
made with `design-method.md`. These rules decide how that identity is applied: tokens, themes,
type scale, contrast, shape, motion and copy.

**If the project already has a design system** (a Tailwind config, a tokens file, a component
library, a style guide), read it first and follow it. Its colors, fonts and components win over
anything here.

## 1. Tokens, not literals

- Define colors, spacing, radii, shadows and fonts once, as named tokens (CSS variables, a Tailwind
  theme, a tokens file). Components reference tokens and never raw hex or pixel values for color.
  A palette change should then be a one-file edit.
- Use roles, not appearances, for names: `surface`, `text-muted`, `accent`, `danger`, not `blue-500`.
- Do not add a new color to a component. Add it to the palette first, with a role, or reuse one.

## 2. Light and dark themes

- If the product supports themes, **every color usage has both a light and a dark state.** There are
  no screens that work in only one. Check both before handing work back.
- Pair surface and text tokens so contrast holds in both themes. A bright accent that works as text
  on dark often fails on white. Use a darker variant of it in the light theme rather than reusing it.
- Switching theme should not flash the wrong colors on load.

## 3. Semantic color

Give meaning a role, and use that role everywhere:

| Meaning | Role |
|---|---|
| Success, positive | `success` |
| Warning, needs attention | `warning` |
| Error, destructive | `danger` |
| Information, neutral emphasis | `info` or the accent |

Meaning is never carried by color alone. Pair color with an icon, a label or text. Do not use raw
palette names (`red-500`, `green-400`) in components for these roles.

## 4. Typography

- A clear scale with named steps (for example caption, body, subheading, heading, display), defined
  once. Use one family or two that are clearly distinct.
- Minimum sizes: **body 16px**, **labels, captions and metadata 14px**. Use 12px only for legal or
  footer text. Do not shrink text to make a design fit. Reflow the layout instead.
- Text that explains something, gives an instruction or drives an action is 16px or larger.
- Line height: 1.5 or more for body, 1.6 for small text, 1.1 to 1.2 for large headlines.
- Weights: headings bold, body regular, small text regular or medium.
- Line length 50 to 75 characters, and body blocks no wider than about 700px.
- On small screens do not scale proportionally. Headlines can shrink a lot, body at most 10 percent
  and never below 16px, small text not below 14px. Tap targets are at least 44 by 44px.

## 5. Contrast and accessibility (WCAG 2.1 AA)

- Normal text: **4.5:1** against its background. Large text (24px, or 18.67px bold): **3:1**.
  Interactive elements (control borders, focus rings, icons that carry meaning): **3:1**.
- Check contrast on the real background in every theme and state (hover, disabled, selected).
- Every interactive element has a **visible keyboard focus** state and a sensible tab order.
- Icon-only buttons have an accessible name (`aria-label`). Form fields have labels. Images have
  alt text, or empty alt if decorative.
- Status messages use `role="alert"` or `aria-live`. Dialogs trap focus, return it on close, and have
  a labelled title.
- Respect `prefers-reduced-motion`.
- Layouts work responsively down to a phone width, and nothing needs horizontal scrolling except
  tables and boards that scroll on purpose.

## 6. Shape and elevation

- Use a small, fixed set of radii with a clear hierarchy, for example: full-round for pills,
  buttons and avatars; large for cards and panels; medium for inputs and small containers; small for
  icon buttons. Do not give every element the same radius.
- Elevation grows with depth: resting surface, hover, menus, then drawers and modals. Define the
  shadows as tokens. Do not use a different ad-hoc shadow on each card.
- Icons come from one set, in a small set of sizes (inline, toolbar, navigation), with a consistent
  stroke weight.

## 7. Motion

- Motion answers a user action (opening, moving, confirming) or draws attention to a real change.
  Do not add decorative entrance animations to every section or hover effects to every card.
- Typical timings: drawers and sheets 250 to 300ms ease-out, modals 150 to 200ms scale and fade,
  theme crossfade about 250ms.
- Color in motion (a glow on a moved item) is an accent, never the only feedback.
- Always provide a reduced-motion alternative.

## 8. Copy

- Sentence case and active voice. A button says what it does ("Save changes", not "Submit"), and the
  same action keeps the same name through the whole flow (the "Publish" button leads to a
  "Published" message).
- Name things by what users understand, not how the system is built.
- Errors say what went wrong and how to fix it, and do not apologize. Empty states invite an action.
- Avoid em dashes in interface text. Use commas, periods, colons or parentheses.
- **Content discipline.** Every string, number and label on screen either names real information or
  is authored copy that knows what it is (a headline, a button label, a form field name, sample data
  that reads as sample). Do not let content slop in under cover of a correct visual design:
  - **No fabrication posing as real data.** If a slot has no real content yet, leave it empty or use
    a placeholder that clearly reads as one. Do not invent plausible-looking data (emails, IDs,
    timestamps, metrics) to make a screen look populated.
  - **No filler labels.** A mono-caps subtitle or a kicker line that carries no information beyond
    decoration should be cut. If removing a string removes no information, it was filler.
  - **No themed replacement of standard UI copy.** Use the plain word for a standard action
    ("Next", "Remember me") rather than a branded or in-universe synonym that costs the user a
    beat to decode.
  - **No unicode glyphs as icon substitutes.** Use the project's real icon set, or no icon; a
    character like `▣` or `◊` standing in for an icon is not iconography.
