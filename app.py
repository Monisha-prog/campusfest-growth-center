"""CampusFest · Sponsorship Growth Center (Streamlit)."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from lib import data, metrics as M, ui
from lib.search import search

st.set_page_config(page_title="Sponsorship Growth Center", page_icon="📈", layout="wide",
                   initial_sidebar_state="collapsed")
ui.inject_css()

PAGES = ["Overview", "Diagnosis", "Pipeline", "Tasks", "Copilot"]
PAGE_LABELS = {"Overview": "Overview", "Diagnosis": "Diagnosis", "Pipeline": "Pipeline",
               "Tasks": "Tasks & ideas", "Copilot": "AI Copilot"}
SNAP_OPTS = ["Dataset end (20 Apr 2025)", "Live (now)", "Pick a date"]
TARGET_OPTS = {"Revised targets": "revised", "Launch targets": "launch", "Targets in force on date": "asof"}

ss = st.session_state
ss.setdefault("nav", "Overview")
ss.setdefault("q", "")

# ---------------------------------------------------------------- secrets check
if data.missing_secrets():
    ui.html_block('<div class="cf-brand"><div class="cf-logo"></div>Sponsorship Growth Center</div>')
    st.error("App secrets are missing: " + ", ".join(data.missing_secrets()))
    st.markdown("""On Streamlit Cloud open **⋮ → Settings → Secrets** and paste:
```toml
SUPABASE_URL = "https://YOUR-PROJECT.supabase.co"
SUPABASE_SERVICE_KEY = "your service_role secret key"
GEMINI_API_KEY = "your Gemini key"
```
Locally, put the same lines in `.streamlit/secrets.toml`.""")
    st.stop()

# ---------------------------------------------------------------- data
try:
    with st.spinner("Loading sponsorship data…"):
        D = M.prepare(data.load_all())
except Exception as ex:
    st.error(f"Could not read from Supabase: {ex}")
    st.info("Check that SUPABASE_URL and SUPABASE_SERVICE_KEY are correct and that schema.sql + seed files were run.")
    st.stop()

ev = M.event_info(D)

# ---------------------------------------------------------------- header
h1, h2, h3, h4 = st.columns([2.1, 3.6, 1.6, 1.6], vertical_alignment="center")
with h1:
    ui.html_block('<div class="cf-brand"><div class="cf-logo"></div>Sponsorship Growth Center</div>')
with h2:
    st.text_input("Search", key="q", label_visibility="collapsed",
                  placeholder="🔎  Search pages, campaigns, brands, deals, owners, tasks… (Enter)")
with h3:
    snap_choice = st.selectbox("Snapshot", SNAP_OPTS, key="snap_choice", label_visibility="collapsed")
with h4:
    tmode_label = st.selectbox("Targets", list(TARGET_OPTS), key="target_mode", label_visibility="collapsed")

if snap_choice == "Live (now)":
    as_of = pd.Timestamp.now(tz=M.IST)
    snap_label = f"Live · {as_of:%d %b %Y}"
elif snap_choice == "Pick a date":
    default = pd.Timestamp(ev["history_end"]).date() if pd.notna(ev.get("history_end")) else datetime.now().date()
    picked = st.date_input("Snapshot date", value=default, key="snap_date")
    as_of = M.end_of_day(picked)
    snap_label = f"Snapshot · {as_of:%d %b %Y}"
else:
    end = pd.Timestamp(ev["history_end"]) if pd.notna(ev.get("history_end")) else pd.Timestamp("2025-04-20", tz=M.IST)
    as_of = M.end_of_day(end.tz_convert(M.IST).date())
    snap_label = f"Snapshot · {as_of:%d %b %Y}"

target_mode = TARGET_OPTS[tmode_label]
snap = M.opp_snapshot(D, as_of)
ctx = {"D": D, "snap": snap, "as_of": as_of, "target_mode": target_mode, "snap_label": snap_label,
       "target_label": tmode_label, "event": ev}


# ---------------------------------------------------------------- navigation + search routing
def goto(page: str):
    ss.nav = page


def open_hit(hit: dict):
    f = hit["focus"]
    if hit["page"] == "Brand":
        ss.brand_dialog = f["brand"]
    else:
        ss.nav = hit["page"]
    if "opp" in f:
        ss.focus_opp = f["opp"]
        ss.f_stage, ss.f_campaign, ss.f_owner = "All", "All", "All"
        ss.pop("deal_sel", None)
    if "owner" in f:
        ss.f_stage, ss.f_campaign, ss.f_owner = "All", "All", f["owner"]
    if "campaign" in f:
        ss.diag_campaign = f["campaign"]
    if "task" in f:
        ss.focus_task = f["task"]
        ss.task_owner = "All"
    if "ask" in f:
        ss.pending_question = f["ask"]
    ss.q = ""


st.segmented_control("Pages", PAGES, key="nav", format_func=lambda p: PAGE_LABELS[p],
                     label_visibility="collapsed", required=True)

if ss.q.strip():
    hits = search(ss.q, D, snap)
    with st.container(key="card-search"):
        st.markdown(f"**Search results for “{ui.e(ss.q.strip())}”**")
        for i, hit in enumerate(hits):
            c1, c2 = st.columns([6, 1], vertical_alignment="center")
            c1.markdown(f'<div class="search-hit">{ui.pill(hit["kind"], "teal")} <b>{ui.e(hit["title"])}</b> '
                        f'<span style="color:{ui.MUTED}">· {ui.e(hit["sub"])}</span></div>', unsafe_allow_html=True)
            c2.button("Open →", key=f"hit_{i}", on_click=open_hit, args=(hit,), width="stretch")
        if len(hits) == 1:
            st.caption("No direct match — try a brand, campaign, owner or page name, or ask the Copilot.")


@st.dialog("Brand profile", width="large")
def brand_dialog(brand_id: str):
    b = D["brands"][D["brands"]["brand_id"] == brand_id]
    if b.empty:
        st.write("Brand not found.")
        return
    b = b.iloc[0]
    st.markdown(f"### {b.brand_name}")
    st.caption(f"{b.industry} · owner {b.owner_name} · added {b.created_at:%d %b %Y}")
    q = D["qualification_history"][(D["qualification_history"]["brand_id"] == brand_id)
                                   & (D["qualification_history"]["effective_at"] <= as_of)].sort_values("effective_at")
    st.markdown("**Qualification history**")
    st.dataframe(q[["effective_at", "qualification_status", "reason", "source_campaign_name"]], hide_index=True,
                 width="stretch")
    it = D["interactions"][(D["interactions"]["brand_id"] == brand_id)
                           & (D["interactions"]["occurred_at"] <= as_of)].sort_values("occurred_at")
    st.markdown(f"**Interactions ({len(it)})**")
    st.dataframe(it[["occurred_at", "contact_name", "campaign_name", "event_type", "outcome", "summary"]],
                 hide_index=True, width="stretch")
    st.caption("No sponsorship deal exists for this brand yet. Add one from Pipeline → Add opportunity.")


if ss.get("brand_dialog"):
    brand_dialog(ss.pop("brand_dialog"))

# ---------------------------------------------------------------- page
page = ss.nav or "Overview"
if page == "Overview":
    from views import overview as view
elif page == "Diagnosis":
    from views import diagnosis as view
elif page == "Pipeline":
    from views import pipeline as view
elif page == "Tasks":
    from views import tasks as view
else:
    from views import copilot_page as view
view.render(ctx, goto)

st.caption(f"{ev.get('event_name', 'CampusFest')} · {snap_label} · {ctx['target_label']} · "
           "data refreshes every 5 min or after any save")
