"""Gemini copilot: discovers available models at runtime, ranks them for speed, streams answers,
and falls back to the next model automatically. No model name is hard-coded."""
from __future__ import annotations

import json
import re
import time

import pandas as pd
import streamlit as st

from . import metrics as M

LANGUAGES = {
    "English": "English",
    "Hinglish (Roman Hindi + English)": "Hinglish — Hindi and English mixed, written ONLY in Roman/Latin script",
    "हिन्दी (Hindi)": "Hindi in Devanagari script",
    "मराठी (Marathi)": "Marathi in Devanagari script",
    "বাংলা (Bengali)": "Bengali in Bengali script",
    "ગુજરાતી (Gujarati)": "Gujarati in Gujarati script",
    "தமிழ் (Tamil)": "Tamil in Tamil script",
    "తెలుగు (Telugu)": "Telugu in Telugu script",
    "ಕನ್ನಡ (Kannada)": "Kannada in Kannada script",
    "മലയാളം (Malayalam)": "Malayalam in Malayalam script",
    "ਪੰਜਾਬੀ (Punjabi)": "Punjabi in Gurmukhi script",
    "ଓଡ଼ିଆ (Odia)": "Odia in Odia script",
    "اردو (Urdu)": "Urdu in Urdu (Perso-Arabic) script",
    "অসমীয়া (Assamese)": "Assamese in Assamese script",
}

EXCLUDE = ("embedding", "aqa", "imagen", "veo", "tts", "image", "audio", "live", "robotics", "computer-use",
           "learnlm", "gemma", "nano", "banana", "lyria", "deep-research", "thinking-exp", "search")

TASK_RE = re.compile(r"<<TASK>>(.*?)<<END>>", re.S)


# ---------------------------------------------------------------- model discovery
@st.cache_resource(show_spinner=False)
def get_client(api_key: str):
    from google import genai
    return genai.Client(api_key=api_key)


def _rank(name: str):
    n = name.lower()
    tier = 1 if "flash-lite" in n else 0 if "flash" in n else 3 if "pro" in n else 2
    unstable = 1 if ("preview" in n or "exp" in n) else 0
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
    version = float(m.group(1)) if m else (99.0 if "latest" in n else 0.0)
    dated = 1 if re.search(r"-\d{3}$|-\d{2}-\d{4}$|-\d{4}$", n) else 0
    return (tier, unstable, -version, dated, n)


@st.cache_data(ttl=3600, show_spinner=False)
def discover_models(api_key: str) -> list[str]:
    """Ask the API which models this key can use, keep the text-chat ones, fastest first."""
    client = get_client(api_key)
    names = []
    for m in client.models.list():
        name = (m.name or "").replace("models/", "")
        actions = [a.lower() for a in (m.supported_actions or [])]
        if actions and "generatecontent" not in actions:
            continue
        if "gemini" not in name.lower() or any(x in name.lower() for x in EXCLUDE):
            continue
        names.append(name)
    return sorted(set(names), key=_rank)


def _config(model: str, system: str, with_thinking_tweak: bool):
    from google.genai import types
    kw = dict(system_instruction=system, temperature=0.3, max_output_tokens=1500)
    if with_thinking_tweak:
        n = model.lower()
        if re.search(r"gemini-2\.5", n) and "flash" in n:
            kw["thinking_config"] = types.ThinkingConfig(thinking_budget=0)       # no thinking = fastest
        elif re.search(r"gemini-2\.5", n) and "pro" in n:
            kw["thinking_config"] = types.ThinkingConfig(thinking_budget=128)     # pro cannot turn it off
        elif "thinking_level" in types.ThinkingConfig.model_fields and not re.search(r"gemini-(1|2\.0)", n):
            kw["thinking_config"] = types.ThinkingConfig(thinking_level="low")    # Gemini 3+ style
    return types.GenerateContentConfig(**kw)


def stream_answer(api_key: str, candidates: list[str], system: str, history: list[dict], status: dict):
    """Yield text chunks. Tries each candidate model in order until one answers.
    `status` gets filled with the model used, latency and any skipped models."""
    from google.genai import types
    client = get_client(api_key)
    contents = [types.Content(role="user" if h["role"] == "user" else "model", parts=[types.Part(text=h["content"])])
                for h in history]
    status.setdefault("skipped", [])
    for model in candidates:
        for tweak in (True, False):
            t0 = time.time()
            started = False
            try:
                for chunk in client.models.generate_content_stream(
                        model=model, contents=contents, config=_config(model, system, tweak)):
                    text = getattr(chunk, "text", None)
                    if text:
                        if not started:
                            status["first_token_s"] = round(time.time() - t0, 2)
                            status["model"] = model
                        started = True
                        yield text
                if started:
                    status["total_s"] = round(time.time() - t0, 2)
                    return
                status["skipped"].append(f"{model}: empty reply")
                break
            except Exception as ex:  # quota, not found, overloaded, bad config...
                if started:
                    yield "\n\n_(The answer was cut off by a model error. Please ask again.)_"
                    return
                msg = str(ex)
                if tweak and "thinking" in msg.lower():
                    continue  # same model, retry without the thinking setting
                status["skipped"].append(f"{model}: {msg[:120]}")
                break
    status["error"] = "No Gemini model answered. " + " | ".join(status["skipped"][-3:])


def split_task(text: str):
    """Remove the hidden task proposal block from the answer and parse it."""
    m = TASK_RE.search(text)
    task = None
    if m:
        try:
            task = json.loads(m.group(1).strip())
        except Exception:
            task = None
    clean = TASK_RE.sub("", text)
    clean = clean.split("<<TASK")[0]
    marker = "<<TASK"
    for k in range(len(marker), 1, -1):  # hide a half-streamed marker like "<<TA"
        if clean.endswith(marker[:k]):
            clean = clean[:-k]
            break
    return clean.rstrip(), task


# ---------------------------------------------------------------- data context
def _tbl(df: pd.DataFrame, cols: list[str], n: int = 40) -> str:
    if df is None or df.empty:
        return "(none)"
    d = df[cols].head(n).copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].round(2)
    return d.to_csv(index=False)


def build_facts(D, snap, as_of, target_mode: str) -> str:
    h = M.headline(D, snap, as_of, target_mode)
    cash = M.cash_status(D, snap, as_of)
    tg = h["targets"]
    camp = M.campaign_table(D, snap, as_of)
    stuck = M.stuck_deals(snap)
    owners = M.owner_load(D, snap, as_of)
    ideas = M.idea_signals(D, snap, as_of)
    funnel = M.brand_funnel(D, snap, as_of)
    ev = M.event_info(D)
    deals = snap.copy()
    deals["stage_since"] = deals["stage_since"].dt.strftime("%Y-%m-%d")
    tasks = D["tasks"].copy()
    pays = D["payments"].copy()
    pays["received_at"] = pays["received_at"].dt.strftime("%Y-%m-%d")
    idea_lines = "\n".join(
        f"- Idea {i['idea_id']} {i['name']} (owner {i['owner_name']}, status {i['status']}, campaigns {i['campaign_ids']}, "
        f"base cash ₹{i['base_cash_inr']:,.0f}, stretch ₹{i['stretch_cash_inr']:,.0f}): live signal = {i['metric']} "
        f"[{i['state']}]. {i.get('detail','')} Scale if: {i['scale_if']}. Change if: {i['change_if']}. Stop if: {i['stop_if']}."
        for i in ideas)
    return f"""SNAPSHOT: data as of {as_of:%d %b %Y %H:%M} IST. Event {ev.get('event_name')} started {pd.Timestamp(ev.get('event_starts_at')):%d %b %Y}.
TARGETS in use: {tg['version']} → {tg['partnerships_goal']} confirmed partnerships, {tg['qualified_goal']} qualified brands (launch plan was {tg['launch']} partnerships).
HEADLINE: {h['confirmed']} confirmed partnerships ({h['confirmed']}/{tg['partnerships_goal']}); confirmed value ₹{h['confirmed_value']:,.0f} (cash ₹{h['confirmed_cash_value']:,.0f}, in-kind ₹{h['confirmed_inkind_value']:,.0f}); withdrew after signing: {h['withdrew_after_signing']} {h['withdrew_names']}.
Qualified brands (ever reached 'qualified'): {h['qualified_ever']} vs goal {tg['qualified_goal']}.
Open pipeline: {h['open_count']} deals worth ₹{h['open_value']:,.0f}, median {h['open_median_idle']:.0f} days without a stage change; by stage {h['open_by_stage']}.
Warm channels (introduction, web_inbound) signed {h['warm_won']} of {h['warm_total']} deals; cold channels (email, linkedin) signed {h['cold_won']} of {h['cold_total']}; cold open value ₹{h['cold_open_value']:,.0f}.
CASH (confirmed cash deals only): received before fest ₹{cash['pre_fest']:,.0f} ({cash['pre_pct']:.0%} of ₹{cash['confirmed_cash']:,.0f}); received after fest ₹{cash['post_fest']:,.0f}; still unpaid ₹{cash['unpaid']:,.0f}; deals with an invoice >7 days overdue: {cash['overdue_count']}; paid in full {cash['paid_full_deals']}/{cash['cash_deals']}.
IMPORTANT: payment rows with source='simulated' are DEMO data, not bank receipts. The 2025 dataset has NO bank receipts. Rows with source='app' were logged by the team.

FUNNEL (distinct brands):
{_tbl(funnel, ['step','brands'])}
CAMPAIGNS (verdict rule: {M.VERDICT_RULE}):
{_tbl(camp, ['campaign','channel','brands','positive_rate','meetings','opps','won','win_rate','won_value','open_value','open_deals','median_idle_open','verdict'])}
OWNER LOAD:
{_tbl(owners, ['owner','brands','brand_share','opps','open','won','won_value'])}
ALL DEALS at snapshot:
{_tbl(deals, ['opportunity_id','brand_name','campaign_name','support_type','stage','proposed_value_inr','confirmed_value_inr','paid_inr','due_inr','owner_name','stage_since','idle_days'], 120)}
STUCK (open, >14 days idle): {len(stuck)} deals worth ₹{stuck['proposed_value_inr'].sum():,.0f}.
PAYMENT ROWS:
{_tbl(pays, ['opportunity_id','amount_inr','kind','due_date','received_at','source'], 120)}
IDEAS (strategy bets):
{idea_lines}
TASKS:
{_tbl(tasks, ['task_id','title','owner_name','due_date','status','priority','idea_id','created_by'], 80)}
OWNERS: {', '.join(M.owner_directory(D).keys())}
"""


def system_prompt(facts: str, language_desc: str, today: str) -> str:
    return f"""You are the Growth Copilot for the CampusFest (Pune) sponsorship team. Today is {today}.
Answer ONLY from the DATA below. Every number you state must come from the data or simple arithmetic on it.
If the data cannot answer, start with "The data can't answer that" (translated) and say what is missing. Never invent bank receipts,
renewals, future results or brand facts. Payments marked simulated are demo data — say so when cash is discussed.

LANGUAGE: Reply entirely in {language_desc}. Keep brand names, campaign names, owner names, stage names (e.g. negotiating)
and ₹ amounts exactly as in the data. Use Indian number style (₹1.2L, ₹14.4L).

STYLE: Be fast and direct. Start with the answer in one bold sentence, then at most 4 short bullet points, then one
**Recommendation:** line when an action helps. No tables unless asked. Keep it under 170 words.

TASKS: If (and only if) a concrete follow-up task would help, add at the very end, on its own line:
<<TASK>>{{"title": "...", "owner_name": "<one of the OWNERS>", "due_in_days": 3, "priority": "high|medium|low", "reason": "..."}}<<END>>
Write the title and reason in the reply language. The app will ask the user before creating it.

DATA:
{facts}"""
