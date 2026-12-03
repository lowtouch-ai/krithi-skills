# Layout and component conventions

Structure and spacing for the app. Colors, type and shape are in `guidelines.md`. These are the
patterns already in use. Follow them for new screens, and match them when fixing existing ones. Do
not invent a parallel pattern.

## 1. App shell

One fixed row with no page scroll at shell level:

```
<div class="flex h-screen overflow-hidden">
  <Sidebar />            <!-- w-16, full height -->
  <main class="flex-1 overflow-y-auto min-w-0">
    <TopBar />           <!-- sticky top-0 z-20, 45px tall -->
    {page content}
  </main>
</div>
```

- **Sidebar:** fixed `w-16` icon rail, always visible, desktop-first. It never expands on hover,
  collapses, or turns into a hamburger. Items are `w-10 h-10 rounded-xl` icon buttons; the active
  one uses the green pairing. Hover shows a tooltip beside the icon, never inline text.
  Clicking a link swaps its icon for a spinning loader until the route changes, and blocks a second
  click on the same link meanwhile. Keep both if you rewrite it.
- **TopBar:** 45px (`px-5 py-2.5`, `backdrop-blur-md`). Left to right: page title, divider, status
  pill and quick actions, spacer, workspace switcher, optional period picker, theme toggle,
  notifications. Dropdown panels use `absolute right-0 top-full mt-1.5 z-50 rounded-xl shadow-xl`.
- Fixed-height pages size themselves with `style={{ height: 'calc(100vh - 45px)' }}`.
- The page title is a static lookup by route, with `"Dashboard"` as fallback. **Add a title entry
  for every new route** or it will show "Dashboard".
- There is no breadcrumb in the shell today. The intended standard, when built, is a trail of the
  open drawer stack (for example `Deals / Acme / Follow-up call`) under the TopBar, in `text-sm`
  secondary text, present on every page.

## 2. Page containers (pick one)

| Pattern | Use when | Shape |
|---|---|---|
| Scrollable page | The whole page scrolls (overview, tables, reports) | `p-5 min-h-screen`, add `space-y-4` for stacked sections |
| Fixed-height page | The page owns its own scroll regions (boards, settings) | `flex flex-col` plus `height: calc(100vh - 45px)`; toolbar `px-5 pt-5 pb-4` |

Standard padding is `p-5`.

## 3. View types

- **Kanban** for work that moves through stages (drag and drop with dnd-kit).
- **Table** for browsable records, with "Load more".
- Do not introduce a third list view without a strong reason and agreement.

### Search toolbar (shared by every list page)

Centered: `flex flex-col items-center gap-2`, inner row `flex items-center gap-3 w-full max-w-2xl`.

- Search input `rounded-2xl pl-11 pr-10 py-3.5 text-base`, search icon absolute left, clear button
  when non-empty, focus ring `shadow-[0_0_0_3px_rgba(192,96,248,0.12)]`.
- Filters are native single-select `<select>`s, action buttons are pills (`rounded-full px-4 py-2`,
  icon plus `<span class="hidden sm:inline">label</span>`).
- A count line below (applied filters, result count), secondary text.

### Filters

There is no shared select component. The closest precedent is
`appearance-none rounded-full border px-4 py-2 pr-8 text-sm font-medium`, which swaps to the green
tint when a non-default filter is applied, so the active state is visible. Follow that idea, not an
older `h-8 ... text-xs` variant. If you build a shared `FilterSelect`, make it the canonical one.

## 4. Kanban board

```
<div class="flex-1 overflow-x-auto scrollbar-hide px-5 py-4">
  <div class="flex gap-3 h-full" style="min-width: max-content"> <KanbanColumn />×N </div>
</div>
```

- Column: `w-72 flex-shrink-0 rounded-2xl border border-t-2` (top border colored per stage). Header
  `px-3 pt-3 pb-2` with name, dot, count and total. Drop-hover adds a lavender ring. Columns never
  wrap.
- Card: `rounded-xl border px-3 py-2.5`. Titles use **`line-clamp-2`, never `truncate`**, so context
  stays visible. Metadata rows below.
- Per-column "Load more" uses plain strings: `Loading…`, `Couldn't load — tap to retry`,
  `Load more`. It needs a retry state because one column can fail alone.

## 5. Table

```
<div class="bg-white dark:bg-lt-surface border rounded-2xl overflow-hidden shadow-lt-card">
  <div class="overflow-x-auto"><table class="w-full"> thead border-b / tbody divide-y </table></div>
  {empty state / Load more}
</div>
```

- Header cells `px-4 py-3 text-left` (first column `px-5`). Hide less important columns on small
  screens with `hidden sm:table-cell`, then `lg:`, `xl:`, `2xl:`. The trailing actions column is
  `w-10` with no label.
- Empty state: centered icon and message, `py-16`.
- Table "Load more" is a pill:
  `flex items-center gap-2 px-5 py-2.5 rounded-full border border-lt-lavender/30 bg-lt-lavender/10 text-sm text-lt-lavender`,
  label `Load more (N remaining)`. Do not use it on a Kanban column, or the reverse.

## 6. Cards and stat tiles

Stat tile: `bg-white dark:bg-lt-surface border rounded-2xl p-5 flex flex-col gap-3 shadow-lt-card`,
hover `hover:border-lt-lavender/40 hover:shadow-lt-card-hover`, an animated count-up value, and a
`w-8 h-8 rounded-lg` colored icon badge. Do not chop content into identical cards when a table or
list reads better.

## 7. Drawers (edit an existing record)

Right-side slide-in panels, never a full navigation.

```
<div class="fixed inset-0" style="z-index: {zIndex}">
  {!noOverlay && <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" />}
  <div class="absolute inset-y-0 right-0 flex flex-col w-full sm:w-[900px]
              bg-lt-light-2 dark:bg-lt-dark border-l shadow-[-24px_0_60px_rgba(0,0,0,0.55)]
              transform transition-transform duration-300 ease-out {visible ? 'translate-x-0' : 'translate-x-full'}">
    <Header />  <!-- px-6 py-4, border-b, flex-shrink-0 -->
    <Body />    <!-- flex-1 min-h-0 overflow-y-auto px-6 py-5 space-y-5 -->
    <Footer />  <!-- border-t, flex-shrink-0 -->
  </div>
</div>
```

- **Never closes on backdrop click** (no-overlay or `pointer-events-none` overlay, or
  `e.stopPropagation()` on the panel).
- Full width on mobile, fixed from `sm:`: 640px for small note drawers, 760px for audit or log
  drawers, 900px for entity, task, activity and composer drawers (the default for new ones).
- **Header and footer are pinned.** Only the body scrolls. The footer stays at the bottom even with
  short content.
- **Stacking:** every drawer takes `zIndex?: number`, always applied as inline
  `style={{ zIndex }}`, **never a `z-[N]` class**. A parent opens a child with `zIndex={zIndex + 10}`.
  Defaults: 40 base entity drawers, 45 activity and note, 50 task, touch point and composer, 55
  audit and brief, 60 the deepest sub-drawers and modals.
- **Required on every drawer:**
  - A header close button: `w-8 h-8 flex items-center justify-center rounded-lg text-lt-ink-dim hover:bg-lt-ink/[0.06] transition-colors disabled:opacity-40`,
    `aria-label="Close drawer"`, `<X size={16} />`.
  - A footer **Cancel** that is separate from the close button:
    `px-4 py-2.5 rounded-full text-sm border border-lt-ink-dim/20 bg-lt-ink/5 hover:bg-lt-ink/10`.
  - A footer **Save**, `type="submit"`, `rounded-full`, in the green pairing.
  - **Delete confirms inline in the footer** (a row reading `Delete this task? [Cancel] [Yes, delete]`),
    never a second modal. The "Yes, delete" button and any error use `lt-accent` tokens, not `red-*`.

## 8. Drawer or modal

Decide by the operation, not by form size:

| Operation | Container |
|---|---|
| Edit an existing record | **Drawer**, even if the form is short |
| Create a new record with a few fields | Modal |
| Confirm, delete, or a short rating input | Modal |

## 9. Modals (create and confirm)

```
<div class="fixed inset-0 z-50 flex items-center justify-center p-4">
  <div class="absolute inset-0 bg-black/70 backdrop-blur-sm" />
  <div class="relative w-full max-w-3xl bg-white dark:bg-lt-surface border rounded-2xl
              shadow-[0_24px_60px_rgba(0,0,0,0.6)] transform transition-all duration-200
              {visible ? 'scale-100 opacity-100' : 'scale-95 opacity-0'}">
    <Header />  <!-- px-6 py-4, border-b, title and a w-8 h-8 rounded-lg close button -->
    <Body />
  </div>
</div>
```

Scale-and-fade distinguishes a modal from a drawer. It also never closes on backdrop click, and it
needs the same close button as a drawer.

## 10. Full-screen workspace

For a large two-panel task (source on one side, review on the other):
`fixed inset-0 left-16 z-[100]`, so the icon sidebar stays usable. Panels stack on mobile and sit
side by side from `lg:`. This is the top overlay tier. Do not add a fourth.

## 11. Forms

- Field: `w-full rounded-xl border px-4 py-3 text-base`, focus ring
  `shadow-[0_0_0_3px_rgba(192,96,248,0.12)]`, `disabled:opacity-50`. Keep one shared constant per
  component.
- Vertical rhythm `space-y-5`. Two-column rows:
  `grid grid-cols-1 lg:grid-cols-[minmax(0,1.25fr)_minmax(180px,0.75fr)] gap-3` (primary field
  wider), or `grid grid-cols-2 gap-2` for short pairs.
- Dates always use the shared `DateInput` component, never a raw `<input type="date">` (one
  exception: the task-complete modal).
- Durations are an hour field plus a minute field, never one minutes input.

## 12. Alerts and feedback

There is no toast library and no shared alert component. Use an inline block:
`role="alert" rounded-xl border px-4 py-3 text-sm flex items-start gap-2` with a leading
`lucide-react` icon (16 to 17px) and the semantic token mapping from `guidelines.md`. Do not add a
toast library or invent a new feedback pattern.

## 13. Page recipes

- **Overview:** `p-5 space-y-4 min-h-screen`. Row 1 `grid grid-cols-2 lg:grid-cols-4 gap-4` of stat
  tiles. Row 2 `flex flex-col xl:flex-row gap-4 xl:h-[420px]` (use flex, not grid, so the fixed row
  height behaves) with a wide widget (`flex-[3]`) and a feed (`flex-[2]`). Row 3
  `grid grid-cols-1 xl:grid-cols-2 gap-4`.
- **Settings:** fixed-height page with a horizontal tab strip in `flex-shrink-0 border-b px-6`
  (not a sidebar) and a `flex-1 overflow-y-auto px-6 py-6` content area.
- **Reports:** scrollable page; selector and filters above tabs (saved vs generated); the result
  renders only when it exists. Printing uses a `@media print` block that hides everything except
  the report root. A new printable surface needs its own block with the same shape.

## 14. Breakpoints

Stock Tailwind, no overrides. `sm` 640 (drawers become panels, button labels appear), `lg` 1024
(form grids go two-column, workspace panels side by side, more table columns), `xl` 1280 (overview
rows go side by side), `2xl` 1536 (last table column). Responsive support is at the table and drawer
level. The sidebar and TopBar have no mobile variant.

## 15. Known gaps (do not copy, do not "fix" in passing)

Mention these if a task touches them, and fix them only when asked.

1. Some routes are missing a page-title entry and show "Dashboard".
2. No per-page agent indicator exists, only the workspace-wide status pill.
3. No breadcrumb in the dashboard shell.
4. No shared select, dropdown or filter component.
5. No shared alert or toast, and many alerts use raw `red-*`, `emerald-*` or `amber-*` classes.
6. Delete confirmations in some drawers use raw `red-*` classes.
7. One banner style hardcodes hex values in global CSS instead of tokens.
8. Glow and entrance animations ignore `prefers-reduced-motion`.
