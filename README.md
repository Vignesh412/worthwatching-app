# WorthWatching

**Is your subscription actually worth watching?**

WorthWatching joins what your subscriptions *cost* against what you actually
*use* them for, and tells you — with evidence, not a guess — which ones are
worth keeping. No bank-account linking, no guessing from billing dates alone:
it's built on real Screen Time usage.

## The problem

Five streaming subscriptions, one gnawing question: which of these am I
actually paying for and never opening? Billing-date heuristics can't answer
that — tenure and price don't tell you whether you watched anything. Actual
usage minutes do. The catch: iOS has no CSV export for Screen Time, so this
had to work from a screenshot too, not just a spreadsheet.

## How it works

Three steps, in order:

1. **What do you subscribe to?** — Add apps with cost and billing cycle
   (Monthly/Yearly), either one at a time in a conversational flow or in a
   spreadsheet-style table. A CSV upload works too.
2. **How much do you use them?** — Upload a Screen Time screenshot (OCR'd
   locally, no API key) or a CSV export, or fall back to sample data.
3. **See my results** — A dashboard built entirely from what you just gave
   it: cost per hour actually watched, a ranked action plan, and a
   confidence score that's honest about how much evidence it's working with.

## Features

- **Two ways to log usage** — hand-enter it, or upload a Screen Time
  screenshot. OCR (pytesseract) extracts app + duration pairs, fuzzy-matches
  the app names against your subscriptions (`difflib`), and parses `"1h 24m"`
  style durations — including a fix for OCR misreading a leading `0` as the
  letter `O`.
- **Billing-cycle-aware cost math** — Monthly and Yearly subscriptions both
  normalize to a monthly-equivalent rate before anything downstream (cost
  per hour, annual totals, savings scenarios) touches the number.
- **WorthWatching Score** — three concentric rings (usage evidence, cost
  confidence, decision confidence). Below ~4 weeks of tracked usage it
  refuses to render a fake overall number and instead shows exactly what
  evidence is still missing.
- **Action Plan** — every paid app gets a ranked, plain-English verdict
  (rule-based by default; an optional bring-your-own Anthropic API key
  sharpens the wording, never required). Three one-click strategies —
  *Easy wins*, *Smart savings*, *Max savings* — pre-check a savings scenario
  and animate a running annual-savings counter.
- **Price-hike & renewal awareness** — flags subscriptions renewing within
  7 days and cost increases (given an optional previous-cost field), and
  scans recent news for a cheaper plan mention before recommending an
  outright cancel.
- **Shareable recap card** — a one-week snapshot of total spend, idle
  subscriptions, and best-value app, downloadable as a self-contained HTML
  file.
- **Ask WorthWatching** — a sidebar chat that answers spending/usage
  questions from a rule-based engine by default (fully offline), with the
  same optional API key unlocking freer-form answers.

## Tech stack

- [Streamlit](https://streamlit.io/) — UI/app framework
- [pandas](https://pandas.pydata.org/) — data wrangling
- [Plotly](https://plotly.com/python/) — charts
- [pytesseract](https://github.com/madmaze/pytesseract) + [Pillow](https://python-pillow.org/) — local OCR for Screen Time screenshots
- [Anthropic API](https://docs.anthropic.com/) — optional, user-supplied key, for sharper verdicts/answers only

## Getting started

```bash
git clone <this-repo>
cd worthwatching_app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

The screenshot-OCR path also needs the Tesseract binary itself (not just the
Python wrapper):

```bash
brew install tesseract        # macOS
# or
sudo apt install tesseract-ocr  # Debian/Ubuntu
```

Then run it:

```bash
streamlit run app.py
```

and open the local URL Streamlit prints (typically `http://localhost:8501`).

## Bring your own data

Two sample CSVs ship in the repo so the app works out of the box:

- `subscriptions.csv` — `app, category, cost_inr, billing_cycle, last_billed_date, previous_cost_inr`
- `screen_time.csv` — weekly minutes used per app

Upload your own in the same shape from the onboarding wizard, or hand-enter
everything in the UI — no CSV required.

## Optional: sharper AI verdicts

The app is fully functional with zero API keys. If you want more naturally
worded verdicts and chat answers, paste your own Anthropic API key into the
expander on the Action Plan tab. Nothing is sent anywhere unless you provide
a key, and the key is never persisted beyond the session.

## Project structure

```
worthwatching_app/
├── app.py               # the whole app — UI, OCR, scoring, chat, everything
├── prompts.md            # the prompt sequence + iterations this was built with
├── requirements.txt
├── subscriptions.csv     # sample data
├── screen_time.csv       # sample data
├── logo.png / logo_favicon.png
└── .streamlit/config.toml  # theme
```

## Notes from building this

A few things that weren't obvious going in — see `prompts.md` for the full
prompt-by-prompt history:

- **iOS has no Screen Time CSV export.** That single constraint is why usage
  entry has two paths (manual + OCR) instead of one.
- **India-billed apps aren't all monthly.** Amazon Prime and Hotstar are
  typically billed yearly; an early version assumed every subscription was
  monthly and silently inflated their annual cost by 12x. Every cost now
  gets normalized through `billing_cycle` before any downstream math.
- **Zero-usage apps break "cost per hour" if you're not careful.** Division
  by zero doesn't crash the app — it renders as "no usage" and the app is
  simply omitted from the cost-per-hour chart instead of showing `inf`.
- **A confidence score is worse than no score if it's premature.** The
  WorthWatching Score intentionally won't compute an overall number until
  there's enough tracked usage — it shows progress toward that threshold
  instead of a number that looks authoritative before it's earned.
- **An unguided sidebar-and-sample-data landing page tested badly.** The
  whole intake flow was rebuilt into the current 3-step wizard after
  early feedback that dumping raw controls on the user felt directionless.
