"""Global search: pages, features, campaigns, brands, deals, owners, ideas and tasks."""
from __future__ import annotations

from difflib import SequenceMatcher

import pandas as pd

FEATURES = [
    ("Overview", "Overview", "Headline KPIs, funnel and goal chart", "home summary kpi dashboard"),
    ("Cash collected pre-fest", "Overview", "Cash received before the fest", "cash money collected received"),
    ("Sponsor funnel", "Overview", "Brands → deals funnel", "funnel conversion researched responded qualified"),
    ("Confirmed partnerships vs goal", "Overview", "Progress chart against launch / revised goal", "goal target chart progress"),
    ("Diagnosis", "Diagnosis", "Where deals are won, stuck or lost", "diagnosis analysis"),
    ("Campaign performance", "Diagnosis", "Win rate and verdict per campaign", "campaign verdict scale fix stop win rate"),
    ("Stuck deals", "Diagnosis", "Open deals with no stage change for 14+ days", "stuck idle follow up"),
    ("Owner load", "Diagnosis", "Brands and deals per team member", "owner capacity bottleneck team workload"),
    ("Pipeline & cash", "Pipeline", "Edit deals and log payments", "pipeline deals edit"),
    ("Log a payment", "Pipeline", "Record cash received or invoiced", "payment receipt invoice log record"),
    ("Add opportunity", "Pipeline", "Create a new sponsorship deal", "new deal add opportunity create"),
    ("Export CSV", "Pipeline", "Download the deal list", "export download csv excel"),
    ("Tasks & ideas", "Tasks", "Idea scorecard and task board", "tasks ideas board kanban"),
    ("Idea scorecard", "Tasks", "Live check against scale / change / stop lines", "idea scorecard strategy bets"),
    ("New task", "Tasks", "Add a task to the board", "new task add todo"),
    ("AI Copilot", "Copilot", "Ask questions about the data in your language", "ai copilot chat gemini ask question language"),
]


def _score(q: str, text: str) -> float:
    t = text.lower()
    if not t:
        return 0.0
    if t == q:
        return 1.0
    if t.startswith(q):
        return 0.95
    if q in t:
        return 0.85
    toks = q.split()
    if toks and all(tok in t for tok in toks):
        return 0.8
    return SequenceMatcher(None, q, t[: max(len(q) + 6, 12)]).ratio() * 0.75


def search(query: str, D: dict, snap: pd.DataFrame, limit: int = 10) -> list[dict]:
    q = (query or "").strip().lower()
    if len(q) < 2:
        return []
    hits = []

    def add(kind, title, sub, page, keywords="", **focus):
        s = max(_score(q, title), _score(q, keywords) * 0.9)
        if s >= 0.55:
            hits.append({"kind": kind, "title": title, "sub": sub, "page": page, "score": s, "focus": focus})

    for title, page, sub, kw in FEATURES:
        add("Feature", title, sub, page, kw)
    for c in D["campaigns"].itertuples():
        add("Campaign", c.campaign_name, f"{c.channel} · owner {c.owner_name}", "Diagnosis",
            f"{c.sponsor_campaign_id} {c.channel}", campaign=c.campaign_name)
    opp_by_brand = snap.groupby("brand_id")["opportunity_id"].first().to_dict() if len(snap) else {}
    for o in snap.itertuples():
        add("Deal", f"{o.brand_name} · {o.opportunity_id}", f"{o.stage} · {o.campaign_name} · {o.owner_name}", "Pipeline",
            f"{o.opportunity_id} {o.opportunity_name}", opp=o.opportunity_id)
    for b in D["brands"].itertuples():
        if b.brand_id in opp_by_brand:
            continue  # the deal hit already covers this brand
        add("Brand", b.brand_name, f"{b.industry} · owner {b.owner_name} · no deal yet", "Brand",
            b.brand_id, brand=b.brand_id)
    for n in sorted(set(D["brands"]["owner_name"].dropna()) | set(snap.get("owner_name", pd.Series(dtype=str)).dropna())):
        add("Owner", n, "Open their deals in Pipeline", "Pipeline", "owner team", owner=n)
    for i in D["ideas"].itertuples():
        add("Idea", f"Idea {i.idea_id} · {i.name}", f"owner {i.owner_name} · {i.status}", "Tasks", str(i.leading_signal))
    for t in D["tasks"].itertuples():
        add("Task", t.title, f"{t.owner_name} · {t.status} · due {t.due_date}", "Tasks", str(t.reason or ""), task=t.task_id)

    hits.sort(key=lambda h: (-h["score"], h["kind"], h["title"]))
    out = hits[:limit]
    out.append({"kind": "Ask AI", "title": f"Ask Copilot: “{query.strip()}”", "sub": "Answer from live data, in your language",
                "page": "Copilot", "score": 0, "focus": {"ask": query.strip()}})
    return out
