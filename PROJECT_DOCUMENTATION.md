# WorthWatching — Project Documentation

**Mastering Agentic AI Bootcamp — Week 1 Submission**
**Author:** Vignesh
**Repository:** https://github.com/Vignesh412/worthwatching-app

**Demo video:** _add link here once recorded (see `DEMO_SCRIPT.md`)_
**Screenshots:** _add to a `/screenshots` folder and reference below once captured_

---

## 1. Overview

WorthWatching is a Streamlit app that tells you which of your subscriptions are actually worth paying for — using real observed usage, not guesswork. It joins subscription cost against tracked usage data (CSV or an OCR'd Screen Time screenshot) and turns that into a decision: keep, cancel, or switch to a cheaper plan — each backed by a documented, deterministic scoring formula and an explanation you can inspect.

## 2. Problem Statement

Most people can list every subscription they pay for, but not the one they've actually stopped using. The cost is visible on a bank statement; the usage isn't. There's no tool that puts the two side by side and gives a straight answer. WorthWatching exists to close that gap — and to do it honestly: it says "still learning" when it doesn't have enough evidence yet, rather than manufacturing false confidence.

## 3. Features

### Onboarding
- Animated splash screen with the app's name and logo, captures the user's name.
- Conversational, one-app-at-a-time subscription intake (not a spreadsheet-style form) — apps are picked first, then cost/category/billing-cycle are collected sequentially with Back/Next navigation.
- Usage data via CSV upload, or via OCR'd Screen Time screenshot (pytesseract, fully local, no API key) — including fuzzy app-name matching and duration parsing.

### The Recommendation Engine
- A deterministic, documented scoring formula computes a `CANCEL` / `SWITCH` / `KEEP` decision, a potential annual saving, and a confidence percentage for every paid subscription. See [Section 5](#5-the-recommendation-engine) for the exact formula.
- `SWITCH` recommendations are backed by real Google News RSS coverage mentioning a specific cheaper plan — not a guess.

### WorthWatching Score
- A three-ring visual (matching the app's logo/brand motif) that changes meaning depending on how much evidence exists:
  - **Under 4 weeks tracked:** rings represent evidence collected — usage-days ring, cost-confidence ring, decision-confidence ring — with the center showing a plain day count.
  - **4+ weeks tracked:** rings represent Usage / Value / Price-stability, with the center showing an actual 0–100 score and a status label (Healthy / Needs review / Wasting money).

### Overview (verdict-first)
- The landing screen states the conclusion before the analytics: "Your subscriptions look healthy," "You're wasting about ₹X/year," or an explicit "We're still learning your usage" — with supporting charts (spend by category, weekly usage trend) below it, not above it.

### Action Plan
- A scenario simulator offers three named, pre-computed strategies — **Easy wins**, **Smart savings** ★ (recommended), **Max savings** — each with a real projected annual saving.
- Each subscription is a quiet, whitespace-heavy card: one soft badge (`REVIEW` / `GOOD FIT` / `LEARNING`), one key number, with the full evidence (usage minutes, trend, renewal timing, engine confidence, relevant pricing news) behind a "Why?" expander.
- A running, animated savings counter as cancellations are checked/unchecked.
- A downloadable, shareable HTML recap card.

### Ask WorthWatching (chatbot)
- Collapsed to a compact, one-line trigger by default — expands on demand rather than occupying permanent screen space.
- Opens with a proactive summary of the user's actual situation (not a blank prompt box).
- Quick-question chips change depending on the engine's current confidence state (insufficient evidence vs. a confident candidate vs. steady).
- Every answer about a specific app is grounded in that app's real engine output — the chatbot explains and explores the deterministic decision, it never invents a different one.
- Supports comparative and hypothetical questions ("Compare Netflix vs Hotstar," "What if I cancel both?").
- Optional, user-supplied Anthropic API key unlocks AI-polished verdict wording and a free-text fallback for questions outside the grounded question set — the app is fully functional without one.

## 4. Design Philosophy

The project went through a deliberate pivot mid-build, from "here's an analysis of your subscriptions" to "your subscriptions are handled":

1. **Verdict before analytics.** State the conclusion first; charts support it, they don't lead it.
2. **Honest uncertainty.** When there isn't enough evidence, the app says so explicitly rather than forcing a number it can't back up. This was a specific bug fix — the ring visualization once showed 100% on one metric while the app simultaneously said "not enough usage data yet," a contradiction that undermines trust.
3. **Progressive disclosure.** Default views show one number and one decision; confidence percentages, evidence bullets, and news sources are opt-in.
4. **The engine decides, the AI explains.** The recommendation engine is deterministic and never touches an LLM. The chatbot is a conversational layer over its output, structurally unable to contradict it.
5. **Quiet by default.** A smarter chatbot should take up less space, not more — it's available on demand, not permanently on screen.

## 5. The Recommendation Engine

For each paid subscription, four signals are scored on a 0–1 scale from actual tracked data and combined with fixed weights:

```
cancel_score = 0.35 · usage_score + 0.30 · cost_efficiency + 0.20 · trend + 0.15 · evidence_confidence
```

| Signal | What it measures | How it's computed |
|---|---|---|
| `usage_score` | How idle the app is | max(idle weeks ÷ weeks tracked, a low-average-hours-per-week penalty) |
| `cost_efficiency` | Cost per hour actually watched | capped at ₹500/hr |
| `trend` | Recent usage direction | consecutive weeks of declining usage, from real weekly minutes |
| `evidence_confidence` | How much data backs the call | 35% under 2 weeks tracked, 65% at 2–3 weeks, 100% at 4+ weeks |

**Decision rule:** `cancel_score ≥ 0.55` → `CANCEL` (or `SWITCH`, if recent news coverage mentions a specific cheaper plan and usage is low). Otherwise → `KEEP`.

**Confidence:** the same `cancel_score` becomes the displayed confidence percentage (inverted for a `KEEP` call), clamped to 35–96% — the engine never claims 0% or 100% certainty.

This single formula and threshold drives every surface in the product — the Action Plan badges, the WorthWatching Score, and every chatbot answer — so the app can never disagree with itself.

## 6. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| App framework | Streamlit | Rapid UI iteration for a data-driven single-page app |
| Data / scoring | pandas | Joins subscription + usage data, drives the scoring engine |
| Charts | Plotly | Weekly usage trend, spend-by-category |
| OCR | pytesseract + Pillow | Local, no-API-key screenshot parsing for Screen Time data (iOS has no native export) |
| Optional AI | Anthropic API (`claude-3-5-haiku`) | User-supplied key only; polishes verdict wording and answers free-text questions outside the grounded set |

## 7. Setup & Run

```bash
git clone https://github.com/Vignesh412/worthwatching-app
cd worthwatching-app
pip install -r requirements.txt

# Optional — only needed for the Screen Time screenshot OCR path:
brew install tesseract        # macOS
# or: sudo apt install tesseract-ocr   # Linux

streamlit run app.py
```

No API key is required for the core product — the recommendation engine, WorthWatching Score, Action Plan, and rule-based chatbot all work fully offline.

## 8. Project Structure

```
app.py                    — the entire application
logo.png                   — app icon / splash logo (three-ring motif)
logo_favicon.png            — browser tab favicon
subscriptions.csv            — sample subscription data
screen_time.csv               — sample usage data
requirements.txt               — Python dependencies
.streamlit/config.toml          — theme + toolbar config
README.md                        — project overview (shorter form of this document)
DEMO_SCRIPT.md                    — recording script for the demo video
prompts.md                         — original prompt sequence used to bootstrap the project
```

## 9. Build Process & Key Learnings

This project was built iteratively through AI-assisted (vibe-coded) development, starting from the prompt sequence documented in `prompts.md`. A representative sample of real decisions and fixes made along the way:

**Product / design**
- Caught the WorthWatching Score rings showing 100% on one metric while the app simultaneously said "not enough usage data yet" — a visual contradiction. Fixed by making the same rings represent *evidence collected* until there's enough of it, then switch to representing the *actual score*.
- Deliberately softened internal engine language (`CANCEL`/`SWITCH`/`KEEP`) into consumer-facing badges (`REVIEW`/`GOOD FIT`/`LEARNING`) without ever letting the two disagree.
- Made the chatbot collapse to a compact trigger rather than a permanent panel — a smarter chatbot should take up less space, not more.

**Engineering**
- A flat `monthly_cost_inr` field silently produced 12×-inflated annual totals for India's common yearly-billed subscriptions (Amazon Prime, Hotstar) until an explicit `billing_cycle` field was added and all costs normalized to a monthly-equivalent rate before any downstream math.
- Cost-per-hour required an explicit divide-by-zero guard for zero-usage apps (shown as "no usage" rather than crashing or displaying `inf`).
- OCR needed a regex fix for misreading the digit "0" as the letter "O" in durations, plus fuzzy string matching (`difflib`) for app-name misreads.
- Streamlit silently drops session-state values tied to widgets that stop rendering across reruns — this caused a real bug where a user's name reverted to blank after the splash screen disappeared, fixed by copying the value into a stable, non-widget-tied key at capture time.
- Every meaningful change was regression-tested with `streamlit.testing.v1.AppTest` — real widget interactions, asserting zero exceptions across every dashboard state — before shipping.

## 10. Known Limitations & Roadmap

- **No persistence.** State lives in the Streamlit session only. A production version would need accounts and a database to support features like a running "saved since joining" total.
- **iOS has no native Screen Time export** — CSV upload or screenshot OCR are the two supported input paths.
- **Price-hike news** comes from Google News RSS, scanned for a cheaper-plan mention — a best-effort signal, not a licensed pricing feed.
- **The chatbot is read-only by design** in this version — it explains and explores the engine's decisions but does not yet mutate subscription data or execute actions from chat. A deliberate scope decision for this submission.
