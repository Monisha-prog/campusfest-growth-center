# CampusFest · Sponsorship Growth Center

Streamlit app on top of the Supabase database (schema.sql + seed files) with a multilingual Gemini copilot.

## Pages
- **Overview**: cash collected pre-fest, confirmed partnerships vs goal, qualified brands, open pipeline, funnel, goal chart
- **Diagnosis**: campaign performance with Scale / Fix / Stop verdicts, stuck deals (one click → follow-up tasks), owner load
- **Pipeline**: filter and export deals, edit a deal (saved as a new history version), log payments, add opportunities
- **Tasks & ideas**: live idea scorecard against the scale/change/stop lines, task board saved to Supabase
- **AI Copilot**: answers from live data in 14 languages (English, Hinglish, Hindi, Marathi, Bengali, Gujarati, Tamil,
  Telugu, Kannada, Malayalam, Punjabi, Odia, Urdu, Assamese); proposes tasks and asks before creating them
- **Search bar** (top): pages, features, campaigns, brands, deals, owners, ideas, tasks, or “Ask Copilot”

## Copilot model choice
No model name is fixed. On first use the app asks Gemini which models your key can use, keeps the text-chat ones,
and ranks them fastest first (Flash → Flash-Lite → Pro, stable before preview, newest first). If a model is busy,
out of quota or retired, it automatically moves to the next one. You can also pick a model from the dropdown.
Speed: answers stream word by word, “thinking” is turned off/low on Flash models, and the data summary is built
once per snapshot and reused.

## Snapshot
Default view is the end of the 2025 dataset (20 Apr 2025). Anything you save in the app is stamped with today's
time, so switch the Snapshot to **Live (now)** to see your edits. Past snapshots never change.

## Secrets (Streamlit Cloud → Settings → Secrets)
```toml
SUPABASE_URL = "https://YOUR-PROJECT-ID.supabase.co"
SUPABASE_SERVICE_KEY = "service_role secret key"
GEMINI_API_KEY = "Gemini API key"
```
Never commit these to GitHub.

## Run locally (optional)
```bash
pip install -r requirements.txt
# put the 3 secrets in .streamlit/secrets.toml
streamlit run app.py
```
Python 3.11 or 3.12.
