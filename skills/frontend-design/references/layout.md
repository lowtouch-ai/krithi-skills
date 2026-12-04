# Layout and component conventions

Structural and behavioural conventions for application screens (dashboards, admin and workflow
tools). They are about how screens are organized and how they behave, not how they look. Numbers
are good defaults. If the project already has components or patterns for any of these, **reuse
those instead** and keep their numbers.

## 1. App shell

- One fixed shell: a navigation area, a top bar, and a main region that scrolls on its own.
  Navigation and top bar stay put while the page content moves.
- Keep a single, fixed navigation pattern. Do not mix a collapsing sidebar, a hover-expanding rail
  and a hamburger menu in one product. Pick one and keep it stable between pages.
- Icon-only navigation shows a tooltip on hover and keyboard focus, and has accessible names.
- Show pending feedback on a navigation click (a spinner on the clicked item), and ignore repeat
  clicks while the route is changing, so a double click cannot start two navigations.
- The top bar shows the page title and global actions. **Every route has a title entry.** A route
  that is missing one will show a generic fallback.
- Pages that fill the screen size themselves from the top bar height, not from guesses.

## 2. Page containers (pick one)

| Pattern | Use when |
|---|---|
| Scrollable page | The whole page scrolls (overview, tables, reports). Standard padding, stacked sections with consistent vertical spacing. |
| Fixed-height page | The page owns its own scroll regions (boards, settings with tabs). Flex column sized to the viewport; inner regions scroll. |

Use one standard page padding everywhere.

## 3. Views for lists of records

- **Table** for browsing and scanning records. **Board (Kanban)** for work that moves through
  stages. Do not introduce a third list view without a strong reason.
- Lists share one **search toolbar**: a prominent search field with a clear button when it has
  text, filters beside it, primary actions as buttons (icon plus label, label hidden on small
  screens), and a count line below showing the result count and applied filters.
- Filters make their applied state visible (a changed style when not at default), so a user can see
  at a glance that a list is filtered.

### Tables

- Header cells aligned with their content, with consistent cell padding.
- Hide less important columns progressively as the screen narrows, rather than shrinking text.
  A narrow trailing column holds row actions, with no header label.
- Empty state: a centered icon and a short message that says what to do next.
- Paginate known totals with a **"Load more (N remaining)"** control.

### Boards

- Fixed-width columns that scroll horizontally and never wrap. Cards use a smaller radius than
  columns, and show a bounded number of lines of title text.
- **Clamp long text to a few lines (`line-clamp`), do not truncate to a single line** where the
  context matters.
- Per-column "Load more" uses plain states: loading, a retry message on failure, and load more.
  A column can fail independently of the board, so it needs its own retry state.

## 4. Drawers (edit an existing record)

A side panel that slides in over the page. It is not a navigation.

- Structure: a **pinned header** (title and actions), a **scrolling body**, and a **pinned footer**
  (actions). Only the body scrolls. The footer stays at the bottom even when the content is short.
- **Does not close when the user clicks outside it.** Closing is always an explicit action, so work
  in progress is not lost.
- Full width on small screens, a fixed width from the small breakpoint up. Defaults: about 640px for
  light content, 760px for logs and history, 900px for full edit forms.
- **Required controls:**
  - A close button in the header, with an accessible name.
  - A **Cancel** button in the footer, separate from the close button. The close button never
    stands in for Cancel.
  - A **Save** button that submits the form.
  - If delete is offered, **confirm it inline in the footer** ("Delete this item? Cancel / Yes,
    delete") rather than opening another dialog. Use the `danger` role for the destructive button.
- **Stacking.** Give every drawer a `zIndex` prop with a default, applied as an inline style. A
  parent that opens a child passes `zIndex + 10`. Do not hardcode stacking classes in components, as
  that breaks nesting.

## 5. Drawer or modal

Decide by the operation, not by how big the form is:

| Operation | Container |
|---|---|
| Edit an existing record | **Drawer**, even if the form is short |
| Create a new record with a few fields | Modal |
| Confirm, delete, or a short input such as a rating | Modal |

## 6. Modals

- Centered dialog with a dimmed backdrop. It enters with a scale and fade, which tells it apart from
  a drawer at a glance.
- Does not close on a backdrop click. Has a close button in the header with an accessible name.
- Focus moves into the dialog on open, is trapped inside, and returns to the trigger on close.
- Keep it for creation and confirmation. Do not use a modal to edit an existing record.

## 7. Overlay tiers

Keep a small, fixed number of overlay tiers: menus and tooltips, then drawers, then modals, then a
full-screen workspace for large tasks (a two-panel review, for example, that leaves the navigation
usable). Do not add another tier. Define the stacking order once, and increment by a fixed step per
nesting level.

## 8. Forms

- One shared field style (radius, padding, text size, border, focus ring, disabled state) used by
  every field. Define it once per component or as a shared class.
- Consistent vertical rhythm between fields. Primary fields can be wider than secondary ones in a
  two-column row. Short related pairs (hour and minute) can share a row.
- Use a shared date component for every date field, not a raw date input, so formatting and
  keyboard behaviour match everywhere. Capture durations as separate hour and minute fields.
- Label every field, show errors next to the field, and keep the user's input when validation fails.
- Disable the submit button while saving and show progress.

## 9. Feedback and alerts

- Keep **one** feedback pattern per product. Use an inline alert block (`role="alert"`, rounded,
  bordered, a leading icon, short text) mapped to the semantic roles in `guidelines.md`, or a toast
  system if the project already has one. Do not mix both ad hoc, and do not add a new toast library
  to a product that has none without agreement.
- Confirm actions in the same words as the button that triggered them.

## 10. Page recipes

- **Overview or dashboard:** a scrollable page of stacked rows. A row of stat tiles on top
  (2 columns on small screens, 4 on large), a wide widget beside a feed, then paired smaller
  widgets. Use flex, not grid, for a row with a fixed height, so the height behaves.
- **Stat tile:** a surface with a label, a prominent value, an icon badge, and optional secondary
  text. Do not chop all content into identical tiles when a table or list reads better.
- **Settings:** a fixed-height page with a horizontal tab strip at the top and a scrolling content
  area. Not a second sidebar.
- **Reports:** a scrollable page with the selector and filters above the tabs (saved and generated),
  and the result rendered only when it exists. Printing needs its own print stylesheet that hides
  everything except the report.

## 11. Breakpoints

Use the framework's standard breakpoints and do not override them without a reason. Typical use:
small (drawers become panels, button labels appear), large (form grids go two-column, panels sit side
by side, more table columns), extra large (dashboard rows go side by side). Responsive behaviour is
needed at the table, drawer and form level at least. Navigation can stay desktop-first if the product
is.

## 12. Common gaps to avoid

Do not copy these from existing code, and do not fix them in passing:

1. A route with no page title entry.
2. Hand-rolled filter controls that differ from page to page. Prefer one shared component.
3. Alerts and delete buttons that use raw palette colors instead of semantic roles.
4. Hardcoded color values in global CSS.
5. Glow and entrance animations that ignore reduced motion.
6. A drawer without a Cancel, or one that closes when the backdrop is clicked.
