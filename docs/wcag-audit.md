# WCAG 2.2 AA self-audit of our own interface

Trello card: "[Test] WCAG 2.2 self-audit of our own app + fixes". The tool checks documents for
accessibility, so its own interface has to hold up too (W3C, 2023).

Date: 26 November 2026. Production build (`npm run build`, then `npm start`), backend with
`LLM_PROVIDER=fake`, one synthetic document (`consent_form.pdf`) reviewed so every page has content.

## Pages checked

| Page | Path |
|---|---|
| Upload | `/` |
| Findings for one document | `/documents/<id>` |
| Review dashboard (approve, edit, reject) | `/documents/<id>/review` |
| Audit log | `/audit` |

## Method

1. **Automated rules.** axe-core 4 (Deque, open source) run in a Chromium browser with the
   WCAG 2.0, 2.1 and 2.2 A and AA rule sets plus best practices, in both light and dark mode.
2. **Keyboard-only pass.** Tab through every page and record each element that takes focus,
   its accessible name, whether a focus indicator is visible, and its size.
3. **Reflow (1.4.10).** Set the window to 320 px wide and check that nothing scrolls sideways.
4. **Heading structure.** List the h1 to h3 headings on each page.

## Results

| Check | Upload | Findings | Review | Audit log |
|---|---|---|---|---|
| axe-core rules failed (light / dark) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| axe-core rules passed | 38 | 34 | 42 | 41 |
| Every control reachable by Tab | Yes | Yes | Yes | Yes |
| Focus indicator visible on every control | Yes | Yes | Yes | Yes |
| Sideways scrolling at 320 px | None | None | None | None |
| One h1, headings in order | Yes | Yes | Yes | Yes |

Details from the keyboard pass:

- The first Tab stop on every page is a "Skip to main content" link (2.4.1 Bypass Blocks).
- Form fields have visible labels: "PDF document" on the upload page and "Reviewer name (use a
  fictional name)" on the review page (1.3.1, 3.3.2).
- Review buttons name the finding they act on, such as "Approve finding 1", so a screen reader
  user hears which finding each button changes (2.4.6).
- Buttons are 44 px tall, above the 24 px minimum target size (2.5.8).
- The audit table's scroll area can take focus, so keyboard users can scroll it (2.1.1).

## Issues found and fixed

None of the checks above failed, so no fixes were needed in this pass. The accessibility work was
done while building each page (labels, skip link, focus styles, button names), which is why the
audit came back clean.

The only issues seen were in the Next.js development overlay (`npm run dev`). It adds focusable
elements and a heading to every page, but it does not exist in the production build, which is
what was audited.

## Not covered by this audit

Automated tools find only part of WCAG, so a clean result is not a claim that the interface is
fully accessible.

- **Screen-reader spot check.** Still to do by a team member: VoiceOver (macOS, Cmd+F5) through
  upload, review and the audit log, checking that the progress bar and error messages are read out.
- **Zoom to 200%** and text spacing (1.4.4, 1.4.12): not tested.
- **Real users.** No one with a disability tested the interface. This is a self-audit only.

## How to repeat it

From a scratch folder outside the repo, so nothing is added to the project:

    npm init -y && npm i playwright-core axe-core

Then load each page with Playwright, inject `axe.min.js`, and run
`axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] } })`.

## Reference

W3C. (2023). *Web Content Accessibility Guidelines (WCAG) 2.2*. https://www.w3.org/TR/WCAG22/
