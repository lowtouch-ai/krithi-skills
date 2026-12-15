# Verification

How to check work before handing it back. Concrete checks, not a vague "test it." Adapted from
patterns in `addyosmani/agent-skills` (accessibility-engineering, MIT) and `Leonxlnx/taste-skill`
(MIT); run what the environment supports and say what you could not run.

## 1. Look at the rendered result

Verify by looking at the actual rendered output at the sizes it ships at, not by reading the
markup. If the environment can run the app, take a screenshot at each of these widths (desktop,
laptop, tablet, phone): **1440px, 1024px, 768px, 390px**. Check both light and dark theme at each.
Batch the fixes: look once, fix what that look shows, look again, rather than re-checking after
every single change.

If the environment cannot run the app, say so explicitly and reason from the code instead; do not
claim a visual check you did not perform.

## 2. Automated accessibility audit

Only run this where the tools are already installed; do not install Node or a new global package
just for this check. Check first, without triggering a download:

```bash
npx --no-install @axe-core/cli@4.13.0 --version
npx --no-install pa11y@9.1.1 --version
```

If a check fails because the package is not installed or not cached, skip that tool and say so in
your report. If it succeeds, and the page can be served locally, run the pinned versions:

```bash
npx --no-install @axe-core/cli@4.13.0 <url> --exit
npx --no-install pa11y@9.1.1 <url>
```

Group findings by severity and act accordingly:

| Severity | Meaning | Action |
|---|---|---|
| Critical | Blocks screen-reader access entirely (missing alt text on an informative image, an empty button) | Fix before handing back |
| Serious | Makes content hard or impossible to use (low contrast, a missing label) | Fix before handing back |
| Moderate | Causes confusion or extra effort (a skipped heading level, redundant ARIA) | Fix if in scope, else list it |
| Minor | Cosmetic (a missing `lang` on an inner element) | List it, do not block on it |

Treat every reported violation as a candidate, not a verdict: inspect the element in the browser
and confirm it is real before fixing it or reporting it.

## 3. Manual pass

Automated tools are a smoke test, not proof. Always also do this manually, or say you could not:

- **Keyboard:** tab through every interactive element. Is the focus visible at each stop? Do
  Enter/Space activate buttons and links? Does Escape close menus, drawers and modals? Is the tab
  order the same as the visual order?
- **Reduced motion:** toggle `prefers-reduced-motion` (or the OS setting) and confirm animations
  are removed or reduced, not just slowed.
- **Zoom/reflow:** zoom to 200% and confirm content reflows without horizontal scrolling (outside
  tables and boards, which scroll on purpose) and without clipped or overlapping text.
- **Contrast on the real background:** check text and control contrast against the actual
  rendered background in each theme and state (hover, disabled, selected), not against the
  token's nominal value.

## 4. Report what you checked

State plainly which of the above you ran and which you could not (no runtime, no browser, no
network). A check you did not run is not a check that passed.
