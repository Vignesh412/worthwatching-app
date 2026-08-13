# Subscription Bloat Auditor — Vibe Coding Prompt Sequence

**Problem statement:** I subscribe to five streaming apps (Netflix, Amazon Prime,
Zee5, Hotstar, YouTube) but had no idea which ones I was actually paying for
vs. paying for and never opening. I wanted a tool that joins subscription
cost against real iPhone Screen Time usage to compute the true cost per hour
watched, and surfaces a ranked "cut list."

**Data:**
- `subscriptions.csv` — app, category, monthly cost (INR), billing start date
- `screen_time.csv` — weekly minutes used per app, manually logged from
  iPhone Settings → Screen Time → See All Activity (no native export exists,
  so this was hand-tabulated for 6 weeks across 5 apps)

## Prompt sequence used

1. "Build a Streamlit app that loads two CSVs — one with subscription name,
   category, and monthly cost, and one with weekly minutes-used per app from
   Screen Time. Merge them on app name."

2. "Compute total hours watched per app over the tracked period, and cost per
   hour watched (subscription cost prorated to the number of weeks tracked,
   divided by hours used). Handle apps with zero usage without crashing
   (infinite cost per hour)."

3. "Add a bar chart ranking apps by cost per hour watched, and a line chart
   showing weekly usage trend per app."

4. "Add a 'cut list' section: for each paid app, show annual cost and flag
   whether it had zero usage in every tracked week. Let me check boxes to
   simulate which ones I'd cancel and show a running annual savings total."

5. "Add a plain-English summary at the bottom that names the fully idle paid
   apps and total money spent on them, and compares against YouTube (free)
   usage as a baseline."

6. "Add sidebar file uploaders so the app works with any user's own CSVs
   instead of just the sample data, with a checkbox to fall back to sample
   data for demo purposes."

7. "iOS has no CSV export for Screen Time — add an option to upload a
   Screen Time screenshot instead. OCR it with pytesseract, extract
   app name + duration pairs, fuzzy-match the app names against my
   subscriptions list, and convert 'Xh Ym' text into minutes. Handle common
   OCR digit mistakes like reading '0' as the letter 'O'. No API key,
   fully local."

## Iterations / observations

- Initial version used a fixed 4-week assumption for prorating cost; had to
  generalize to `weeks_tracked` since screen time exports can cover any
  window.
- Realized cost-per-hour needs a guard for divide-by-zero when an app has no
  usage — instead of crashing, shows "no usage" in the table and omits the
  bar in the chart.
- Learned Screen Time has no CSV export on iOS — this was the biggest
  practical constraint, and manual logging of 5 apps over a few weeks was
  the fastest workaround. Documented this limitation in the app itself.
- Considered inferring "unused" purely from bank transaction data (tenure,
  price hikes, category redundancy) before realizing that's a weak proxy —
  actual Screen Time minutes is a far more honest and defensible usage
  signal, even if manually collected.
- Manual CSV logging of Screen Time worked but felt tedious, so added an
  OCR path (pytesseract, no API key) that reads a Screen Time screenshot
  directly. Had to add fuzzy string matching (difflib) to handle OCR
  misreads of app names, and a regex fix for OCR confusing the digit '0'
  with the letter 'O' in durations like "0m".
- Redesigned the whole flow into a 3-step wizard (subscriptions → usage →
  results) with an in-app editable table instead of requiring a CSV upfront,
  after feedback that dumping sample data + a sidebar felt unguided.
- Realized some subscriptions (Amazon Prime, Hotstar) are billed yearly in
  India, not monthly — a flat monthly_cost_inr field silently produced
  12x-inflated annual totals for those. Added a billing_cycle field
  (Monthly/Yearly) and normalized everything to a monthly-equivalent rate
  before the rest of the math, verified against hand-computed totals.
- Added a batch of further features once the core loop worked: renewal-date
  reminders (flags subscriptions billing again within 7 days), price-hike
  detection (optional previous-cost field, flags % increases), redundancy
  detection (multiple paid apps in the same category), an optional
  monthly-budget field to show subscriptions as a % of spending power, a
  rule-based one-line "verdict" per app with an optional AI-written version
  if the user supplies their own Anthropic API key (falls back cleanly if
  not, so the app works fully offline by default), a small rule-based Q&A
  widget for common questions, and a downloadable Markdown summary for
  sharing. All verified end-to-end with Streamlit's AppTest harness across
  the sample, CSV, and real-screenshot-OCR paths before shipping.
