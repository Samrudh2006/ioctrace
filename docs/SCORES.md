# Lighthouse scores

Measured with Lighthouse 12 (mobile emulation, Moto G, 4x CPU throttle, simulated slow 4G), headless Chrome, cold load. One run per page; the numbers are a single sample, not an average. Every row is dated and names the build it measured, because a score without a date is a claim about the past presented as the present.

Page: https://samrudh2006.github.io/ioctrace/

| measured on | performance | accessibility | best practices | SEO | CLS |
|---|---|---|---|---|---|
| 2026-12-30, build 1.1.167 | 100 | 100 | - | - | 0.016 |
| 2026-12-30, build 1.1.163 | 99 | 100 | 100 | 100 | 0.014 |
| 2026-12-30, build 1.1.162 | 99 | 96 | 100 | 100 | 0.016 |

The 1.1.167 row is the live page after the pictures were quantised: performance 100, LCP 1.3s, TBT 0ms,
CLS 0.016. That run asked only for performance and accessibility, so best practices and SEO are "-" rather
than a number nobody measured - the row says what was run.

The 1.1.163 row is the live page after the list fix: accessibility is back to 100, LCP 2.0s, Total
Blocking Time 0ms, CLS 0.014, First Contentful Paint 1.4s, Speed Index 1.4s.

The 1.1.162 row is why that fix exists. Accessibility was 96, and Lighthouse named the cause:
"Lists do not contain only `<li>` elements and script supporting elements" - the mechanisms list held a bare
`<figure>` as a direct child, written there by the page renderer, so every release since carried it. The
figure is wrapped in an `<li>` in this release (1.1.163) and `scripts/check_list_markup.py` now fails on any
list whose direct children are not list items. The same page served locally after that fix scores 100 for
accessibility; the whole run is re-measured on the live page on the next pass and this table gets its row.

Largest Contentful Paint 1.9s, Total Blocking Time 70ms, Cumulative Layout Shift 0.016, First Contentful
Paint 1.0s, Speed Index 1.0s (build 1.1.162, before the fix).

The command, so anyone can repeat it:

```
npx lighthouse@12 https://samrudh2006.github.io/ioctrace/ \
  --only-categories=performance,accessibility,best-practices,seo \
  --output=json --output-path=/tmp/lh.json \
  --chrome-flags="--headless=new --no-sandbox --disable-gpu" --quiet
```

## The console page

The console is the page a visitor lands on to run something, and it had never been measured.

| measured on | performance | accessibility | best practices | SEO | CLS |
|---|---|---|---|---|---|
| 2026-12-30, build 1.1.164 | 100 | 100 | 100 | 100 | 0.014 |

Same command with `console.html` on the end of the URL. One cold run, mobile emulation, so the same caveats
below apply.

## What these numbers do not claim

- A single cold run. Re-running moves each score by a point or two; treat a one-point difference as noise, not a change.
- Mobile emulation only. Desktop scores are higher and are not shown here.
- Lighthouse measures the page, not the tool. A 100 here says the page loads fast and is marked up correctly. It says nothing about whether the analyser behind it is right, which is what the measured tables on the page are for.
