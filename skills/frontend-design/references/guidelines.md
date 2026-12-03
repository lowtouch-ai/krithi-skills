# Visual guidelines

Rules for color, type, shape, motion and accessibility in the app UI. Structure and spacing are in
`layout.md`. Where the project's own `tailwind.config.ts` and `app/globals.css` are available, they
are the final authority for token values; the table below mirrors them so the skill works without
those files.

## 1. Theme

- The app is **light-first** with a full dark theme (`darkMode: 'class'`), toggled by the user.
- **Every color usage needs both a light and a dark state.** There are no dark-only screens.
- Reference colors by token (`lt-*`) and never by hex in a component, so a palette change is a
  one-file edit.
- The palette has **no red, and nothing outside the table below.** Do not add `red-*`, `emerald-*`,
  `amber-*` or any other Tailwind color for new UI.

## 2. Color tokens

| Token | Hex | Use |
|---|---|---|
| `lt-light` | `#f4f2ff` | Light page background |
| `lt-light-2` | `#ffffff` | Light card or surface fill |
| `lt-dark` | `#041250` | Dark page background |
| `lt-surface` | `#0f1e66` | Dark card or surface fill |
| `lt-purple` | `#1a2878` | Dark secondary surface (nested panels, table header) |
| `lt-accent` (`lt-amber` is an old alias, do not use) | `#f031d0` | Primary accent (magenta): CTAs, active states, links, and **danger** |
| `lt-pink` | `#f580e8` | Lighter accent: hover and soft states |
| `lt-lavender` | `#c060f8` | Secondary accent (purple): icon gradients, tertiary highlights, **warning** |
| `lt-green` | `#7FFF00` | Success, positive states, callouts, focus rings (dark theme) |
| `lt-ink` | `#0a0d30` | Light-theme body text |
| `lt-ink-dim` | `#2a2858` | Light-theme secondary text |
| `lt-text` | `#f0e8ff` | Dark-theme body text |
| `lt-border-light` | `#e5e0f8` | Light-theme borders |
| `lt-border-dark` | `#1c2b85` | Dark-theme borders |

### Standard pairings (do not regress)

- Page: `bg-lt-light dark:bg-lt-dark`
- Card or surface: `bg-white dark:bg-lt-surface`
- Body text: `text-lt-ink dark:text-lt-text`
- Borders: `border-lt-border-light dark:border-white/[0.08]`

### The green pairing

`lt-green` fails text contrast on white. The app therefore uses `green-700` in the light theme and
`lt-green` in the dark theme, together, for the Save button, the active sidebar item, and the
status pill:

```
text-green-700 dark:text-lt-green  bg-green-700/10 dark:bg-lt-green/10  border-green-700/30 dark:border-lt-green/30
```

This is the one approved use of a non-`lt-*` color. Reuse it as is. Do not force `lt-green` into the
light theme, and do not apply the same trick to any other color.

### Semantic colors (alerts, callouts, destructive actions)

| Meaning | Use |
|---|---|
| Success | `lt-green` tokens, or the green pairing above in light theme |
| Warning | `bg-lt-lavender/10 border-lt-lavender/30 text-lt-lavender` |
| Error or destructive | `bg-lt-accent/10 border-lt-accent/30 text-lt-accent` |

Older screens use `red-*`, `emerald-*` and `amber-*`. That is drift. Do not copy it into new code.
When you touch an old alert, migrate it to this mapping.

## 3. Typography

- Font: **Poppins** (`font-sans`, set once on `<body>`; do not set it per component). Monospace:
  JetBrains Mono (`font-mono`). Do not introduce another family.
- Minimum sizes: **body 16px** (`text-base`), **labels, captions and metadata 14px** (`text-sm`).
  12px is acceptable only for legal or footer text. Do not shrink text to fit a design.
- If the text explains a feature, gives an instruction, or drives an action, it is 16px or larger.
  If it is decorative or supplementary, 14px is acceptable.
- Line height: 1.5 or more for body text, 1.6 for 14px text, 1.1 to 1.2 for large headlines.
- Weights: headlines bold (700), card headlines bold, button text bold, body regular (400),
  small text regular or medium (500).
- Line length: 50 to 75 characters. Body blocks max 700px.
- On small screens do not scale text proportionally. Headlines may shrink 30 to 40 percent, body at
  most 10 percent and never below 16px, small text not below 14px. Tap targets are at least
  44 by 44px.
- Some existing screens use `text-xs` for counts and metadata. That is below the minimum. Use
  `text-sm` in new work.

## 4. Contrast and accessibility (WCAG 2.1 AA, every component)

- Normal text under 24px: **4.5:1**. Large or bold text (18.67px bold or 24px): **3:1**.
- Interactive elements (focus rings, control borders): **3:1**.
- `lt-accent` and `lt-green` are bright. Check contrast against the actual background, in both
  themes, before using them as text. They are safe as fills, borders and icons more often than as
  text.
- Every control has a visible keyboard focus state. Icon-only buttons have an `aria-label`.
  Alerts use `role="alert"`.
- Respect `prefers-reduced-motion` for any new animation. Existing glow and entrance animations do
  not, which is a known gap; do not extend it.

## 5. Shape, elevation, icons

| Radius | Use |
|---|---|
| `rounded-full` | Pills, buttons, badges, avatars, toggles (the most common) |
| `rounded-2xl` | Cards, table wrappers, drawer and modal panels, Kanban columns |
| `rounded-xl` | Inputs, Kanban cards, small containers, alerts |
| `rounded-lg` | Icon-only buttons (close, and so on) |

Elevation grows with depth: `shadow-lt-card` (resting), `shadow-lt-card-hover` (hover),
`shadow-lt-dropdown` (menus), then the bespoke drawer and modal shadows in `layout.md`. The `lt-*`
shadows are navy-tinted. Do not replace them with generic gray shadows.

Icons: `lucide-react` only, sized by the `size` prop. 12 to 13px inline or in pills, 15 to 17px in
toolbars and search, 20px in navigation (`strokeWidth={1.75}`).

## 6. Motion

- Motion answers a user action (opening, moving, confirming). Do not add decorative entrance
  animations.
- Drawers slide in over 300ms `ease-out`. Modals scale and fade over 200ms. The theme toggle
  crossfades over 250ms.
- Existing named effects, reuse rather than reinvent: `deal-moved` (green glow, 3s), `task-moved`
  (violet glow, 3s), `task-status-changed` (blue glow, 2s), `stat-animate` (fade up 0.4s).
- Color-in-motion is an accent, never a substitute for text feedback.

## 7. Brand mark

- The logo is a raster asset (`/logo.png`), shown in the sidebar at 32 by 32px. Do not redraw it as
  inline SVG or text.
- In text form the name is "lowtouch" in white (or ink on light) and ".ai" in magenta.
- Print and PDF documents, marketing pages and article graphics follow a separate dark-only
  navy, magenta and green document style. It does not apply to app screens. Do not mix the two.

## 8. Copy

- Sentence case. Active voice. A button says what it does ("Save changes", not "Submit"), and the
  same action keeps the same name through the whole flow.
- Errors say what went wrong and how to fix it, and do not apologize. Empty states invite an action.
- No em dashes in new interface text. Use commas, periods, colons or parentheses. (The existing Kanban retry string contains one; leave it as is.)
