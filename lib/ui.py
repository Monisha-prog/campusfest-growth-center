"""Visual layer: CSS that mirrors the mockups, plus small HTML card helpers."""
from __future__ import annotations

import html

import streamlit as st

NAVY = "#1f3a68"
NAVY_DARK = "#17305a"
TEAL = "#2bb6c9"
MINT = "#6fdcb4"
CORAL = "#f59a7e"
AMBER = "#f2c14e"
INK = "#14213d"
MUTED = "#6b7a90"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea {{ font-family: 'Inter', sans-serif; }}
.stApp {{ background: radial-gradient(1200px 600px at 100% 0%, #e3f1f8 0%, transparent 60%),
                     radial-gradient(900px 500px at 0% 100%, #e6f6ef 0%, transparent 55%), #eef2f7; }}
.block-container {{ padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1500px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3 {{ color: {INK}; letter-spacing: -0.02em; }}
div[class*="st-key-card"] {{ background: rgba(255,255,255,.92); border-radius: 22px; padding: 18px 20px;
   box-shadow: 0 6px 24px rgba(31,58,104,.06); border: 1px solid rgba(31,58,104,.05); }}
div[class*="st-key-soft"] {{ background: #e8f0fa; border-radius: 22px; padding: 16px 18px; }}
div[class*="st-key-nav"] button {{ font-weight: 600; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ border-radius: 999px; font-weight: 600; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{ background: {NAVY}; border-color: {NAVY}; }}
.stTextInput input {{ border-radius: 999px; }}
div[data-baseweb="select"] > div {{ border-radius: 14px; }}

.cf-brand {{ display:flex; align-items:center; gap:10px; font-weight:700; color:{NAVY}; font-size:1.15rem; }}
.cf-logo {{ width:30px; height:30px; border-radius:9px; background: linear-gradient(135deg,{TEAL},{NAVY}); }}
.cf-title {{ font-size: 2.1rem; font-weight: 600; color:{INK}; margin: .2rem 0 0; letter-spacing:-.03em; }}
.cf-sub {{ color:{MUTED}; font-size:.92rem; margin-bottom:.6rem; }}
.cf-section {{ font-size:.74rem; font-weight:700; color:{MUTED}; letter-spacing:.08em; text-transform:uppercase; margin:.6rem 0 .3rem; }}

.cf-card {{ background: rgba(255,255,255,.92); border-radius: 22px; padding: 18px 20px; box-shadow: 0 6px 24px rgba(31,58,104,.06);
           border: 1px solid rgba(31,58,104,.05); height: 100%; }}
.cf-card.navy {{ background: linear-gradient(160deg,{NAVY},#2b4f8c); color:#fff; }}
.cf-card .lbl {{ font-size: .98rem; font-weight: 500; color: {INK}; }}
.cf-card.navy .lbl, .cf-card.navy .sub {{ color: #dbe6ff; }}
.cf-card .val {{ font-size: 2.2rem; font-weight: 600; color:{INK}; margin: 6px 0 4px; letter-spacing:-.02em; }}
.cf-card.navy .val {{ color:#fff; }}
.cf-card .sub {{ font-size: .82rem; color:{MUTED}; }}
.row {{ display:flex; justify-content:space-between; align-items:center; gap:8px; }}
.sub {{ font-size: .82rem; color:{MUTED}; }}
.val {{ color:{INK}; letter-spacing:-.02em; }}
.deal > * {{ min-width: 0; }}
.deal .nm, .deal .sm {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

.pill {{ display:inline-block; padding: 2px 10px; border-radius:999px; font-size:.75rem; font-weight:600; white-space:nowrap; }}
.pill.navy {{ background:{NAVY}; color:#fff; }} .pill.blue {{ background:#e3ecfb; color:{NAVY}; }}
.pill.green {{ background:#dcf6ea; color:#14805a; }} .pill.amber {{ background:#fdf1cf; color:#9a6a00; }}
.pill.red {{ background:#fde3da; color:#c2462a; }} .pill.grey {{ background:#edf0f5; color:{MUTED}; }}
.pill.teal {{ background:#d9f4f7; color:#137a88; }}

.bar {{ height: 30px; background:#eef2f7; border-radius: 10px; overflow:hidden; }}
.bar.thin {{ height: 10px; border-radius: 99px; }}
.bar > span {{ display:block; height:100%; border-radius: inherit;
   background: repeating-linear-gradient(135deg,{TEAL} 0 12px,{MINT} 12px 24px); }}
.bar.coral > span {{ background: repeating-linear-gradient(135deg,{CORAL} 0 10px,#f8b9a5 10px 20px); }}
.bar.solid > span {{ background: {NAVY}; }}

.stage-row {{ display:grid; grid-template-columns: 95px 1fr 24px; align-items:center; gap:10px; font-size:.86rem; color:{MUTED}; margin:6px 0; }}
.stage-row b {{ color:{INK}; text-align:right; }}

.insight {{ background: linear-gradient(90deg,#f3fbff,#e8f8f1); border-radius:22px; padding:16px 22px; border:1px solid #d7eef1;
            font-size:.95rem; color:{INK}; }}
.deal {{ display:grid; grid-template-columns: 36px 1.4fr 1.1fr .8fr .7fr .9fr; align-items:center; gap:10px; background:#fff;
         border-radius:16px; padding:10px 14px; margin-bottom:8px; border:1px solid #edf1f6; font-size:.9rem; }}
.deal.focus {{ background:{NAVY}; color:#fff; }}
.deal .nm {{ font-weight:600; color:{INK}; }} .deal.focus .nm {{ color:#fff; }}
.deal .sm {{ font-size:.75rem; color:{MUTED}; }}
.avatar {{ width:32px; height:32px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:.72rem;
           font-weight:700; color:#fff; background: linear-gradient(135deg,{TEAL},#1c7f9a); }}
.money {{ font-weight:600; text-align:right; }}
.kpi-navy {{ background: linear-gradient(160deg,{NAVY},#2b4f8c); color:#fff; border-radius:20px; padding:16px 20px; margin-bottom:10px; }}
.kpi-navy .v {{ font-size:1.7rem; font-weight:700; }} .kpi-navy .l {{ font-size:.85rem; color:#dbe6ff; }}
.task {{ background:#f7f9fc; border-radius:16px; padding:12px 14px; border:1px solid #edf1f6; margin-bottom:6px; }}
.task.focus {{ border:2px solid {TEAL}; }}
.task .t {{ font-weight:600; color:{INK}; }} .task .m {{ font-size:.78rem; color:{MUTED}; margin:2px 0 6px; }}
.idea {{ background:#fff; border-radius:20px; padding:16px; border:1px solid #edf1f6; height:100%; }}
.idea .n {{ font-weight:600; color:{INK}; }} .idea .num {{ display:inline-flex; width:22px; height:22px; border-radius:50%; background:{NAVY};
           color:#fff; font-size:.72rem; align-items:center; justify-content:center; margin-right:6px; }}
.idea .m {{ font-size:.86rem; color:{INK}; margin:10px 0; min-height:2.6em; }}
.idea .s {{ font-size:.78rem; color:{MUTED}; }}
.search-hit {{ font-size:.88rem; }}
.side-navy {{ background: linear-gradient(160deg,{NAVY},#2b4f8c); color:#fff; border-radius:22px; padding:18px 20px; font-size:.88rem; line-height:1.9; }}
.side-navy b {{ font-size:1.05rem; }}
.src {{ display:inline-block; background:#e3ecfb; color:{NAVY}; border-radius:999px; padding:1px 10px; font-size:.72rem; margin:4px 4px 0 0; }}
.src.ok {{ background:#dcf6ea; color:#14805a; }}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def e(x) -> str:
    return html.escape("" if x is None else str(x))


def pill(text, kind="blue") -> str:
    return f'<span class="pill {kind}">{e(text)}</span>'


def bar(frac, kind="", thin=False) -> str:
    w = max(0.0, min(float(frac or 0), 1.0)) * 100
    return f'<div class="bar {kind} {"thin" if thin else ""}"><span style="width:{w:.1f}%"></span></div>'


def card(label, value, sub="", navy=False, right_html="", extra_html="") -> str:
    return (f'<div class="cf-card {"navy" if navy else ""}"><div class="row"><div class="lbl">{e(label)}</div>{right_html}</div>'
            f'<div class="val">{e(value)}</div><div class="sub">{sub}</div>{extra_html}</div>')


def html_block(s: str):
    st.markdown(s, unsafe_allow_html=True)


def initials(name: str) -> str:
    parts = [p for p in str(name).split() if p]
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else "")).upper() if parts else "?"


STAGE_PILL = {"prospecting": "grey", "contacted": "blue", "proposal_sent": "blue", "negotiating": "amber",
              "partner_confirmed": "green", "lost": "red", "withdrawn": "red"}
VERDICT_PILL = {"Scale": "green", "Fix": "amber", "Stop": "red", "Too early": "grey"}
IDEA_PILL = {"planned": "grey", "running": "amber", "scaling": "green", "changing": "amber", "stopped": "red"}
SIGNAL = {"met": ("Signal met", "green"), "below": ("Below line", "amber"), "stop": ("Stop line hit", "red"),
          "no_data": ("Track via tasks", "grey")}
