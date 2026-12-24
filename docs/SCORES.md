# Scores

Measured 2026-12-24, on the live URL https://samrudh2006.github.io/ioctrace/ (commit a1d73a3).

## Lighthouse 12, headless Chrome

| Category | Score | Failing audit |
| --- | --- | --- |
| Accessibility | 100 | none |
| Best practices | 100 | none |
| SEO | 100 | none |

First run of this page scored accessibility 89 with two failing audits, and both were real:

1. `color-contrast` - the night theme's muted text was `rgba(239,233,221,.48)` over `#101114`, which is
   4.34:1. Below 4.5:1 is unreadable for anyone with reduced contrast sensitivity, and it hit every table
   header, note and timeline caption. Raised to `.62`, which measures 6.0:1.
2. `heading-order` - the pipeline timeline used `<h5>` directly under an `<h2>`, so a screen reader's
   outline jumped from level 2 to level 5. The timeline and bento headings are now styled paragraphs, not
   headings, which is what they always were visually.

Re-run after both fixes: 100 / 100 / 100.

## Sitepeel AI-slop score

Not yet run. The tool is https://sitepeel.dev/free-tools/ai-slop-checker/ and it needs a browser session
rather than a URL parameter, so it is the next step for this page.
