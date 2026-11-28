# ClatBook: your free daily notebook for CLAT

A free static website for CLAT UG aspirants. Every evening it publishes the day's study notes: current affairs (India and World), GK facts, legal reasoning sets, an original reading passage with comprehension questions, words of the day and a 10-question practice. Weekly and monthly revision handouts, each with a revision test, follow.

**Cost: ₹0.** GitHub Actions runs it, Google Gemini's free tier writes it, and GitHub Pages hosts it.
No accounts, cookies or adverts. Readers' progress stays in their own browser.

## Where the content comes from

| Source | Used for | Why it is allowed |
|---|---|---|
| PIB English press releases (`pib.gov.in`) | India stories, GK, legal sets | Government of India releases; credited and linked on every story |
| Wikipedia "Current events" portal | World stories | CC BY-SA 4.0; credited, and our text uses the same licence |
| The Hindu, Al Jazeera, Reuters (via Google News) | "In the press" headline links only | Only the headline and a link are shown; their text is never copied or sent to the AI |

All notes, questions and the reading passage are written by Gemini **in its own words**. PIB lists only the current day's releases, so the site is generated in the evening (23:00 IST).

## How it runs

```
23:00 IST daily   PIB (today's releases) + Wikipedia (yesterday + today)
                   → Gemini: pick 12–14 exam-relevant items
                   → Gemini: stories, GK, legal sets, summary
                   → Gemini: reading passage, vocabulary, 10 MCQs
                   → data/days/<date>.json  (+ press headline links)
                   → Sunday: weekly handout · last day of month: monthly handout
                   → build static site (dist/) → GitHub Pages
23:45 IST         backup run (does nothing if the day already exists)
```

About 3 Gemini requests a day (+2 on handout days), and about 3–5 Actions minutes a day.

## Folder layout

```
main.py                 command line (daily, generate, handout, build, serve)
clatweb/config.py       settings: site name, exam date, sources, categories
clatweb/sources.py      PIB, Wikipedia and press-headline readers
clatweb/prompts.py      all Gemini prompts and response formats
clatweb/generate.py     daily notes → data/days/<date>.json
clatweb/handouts.py     weekly / monthly handouts → data/handouts/<id>.json
clatweb/build.py        builds the static site into dist/
clatweb/templates/      page templates (Jinja2)
clatweb/static/         style.css, app.js (progress, quizzes, search), favicon
data/                   the published notes (committed by the workflow)
.github/workflows/site.yml   schedule, build and deploy
```

## Run it on your PC

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env          # then put your Gemini key in .env
.venv\Scripts\python main.py generate     # today's notes (best after 9 pm IST)
.venv\Scripts\python main.py build
.venv\Scripts\python main.py serve        # open http://localhost:8000
```

Other commands:
- `main.py generate --force` redoes today's notes. `--reuse` rebuilds from the cached AI output without calling Gemini.
- `main.py handout weekly` writes this week's handout, and `main.py handout monthly` writes the monthly one. Add `--end 2026-11-30` for a chosen period and `--force` to overwrite.

## Put it online (one time, about 15 minutes)

1. **Create a GitHub repository** for this folder, for example `clat-prep-web`. A **public** repository gets free GitHub Pages and unlimited Actions minutes. The code holds no secrets.
   ```powershell
   git init; git add .; git commit -m "Public CLAT notes website"
   gh repo create clat-prep-web --public --source . --push
   ```
2. **Add the Gemini key:** go to the repository's **Settings → Secrets and variables → Actions → New repository secret**. Name it `GEMINI_API_KEY`; the same key the Notion agent uses works.
3. **Turn on Pages:** go to **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. **Optional variables** (same screen as step 2, **Variables** tab):

   | Variable | Example | Purpose |
   |---|---|---|
   | `SITE_NAME` | `ClatBook` | Name shown on the site |
   | `CONTACT_EMAIL` | an address you check | Shown on About, Terms and the footer, for corrections |
   | `EXAM_NAME`, `EXAM_DATE` | `CLAT 2028`, `2027-12-05` | The countdown. It hides itself once the date passes. |
   | `SITE_URL` | `https://yourdomain.in` | Only if you add your own domain |
5. **First run:** go to **Actions → Website → Run workflow → daily**. After about 5 minutes the site is at `https://<your-user>.github.io/clat-prep-web/`.

**Own domain (optional, about ₹800/yr):** buy one, add it under **Settings → Pages → Custom domain**, and set the `SITE_URL` variable to it.

## Daily checks
- **Actions** tab: a red ❌ means the day failed. GitHub emails you, and the site keeps showing the previous days. Run the workflow again by hand.
- **Fix a mistake:** edit the day's file in `data/days/` on GitHub and commit. Then go to **Actions → Website → Run workflow → build**.
- **Remove an item** after a complaint: delete it from the JSON file and rebuild the same way.

## Free-tier limits
- **Gemini free tier:** a few requests a day, well inside the daily quota. If Google changes the quota, the run fails and GitHub emails you.
- **GitHub Pages:** 1 GB site size and 100 GB bandwidth a month. That's enough for many thousands of daily readers.
