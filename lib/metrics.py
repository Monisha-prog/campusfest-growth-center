"""All dashboard numbers are calculated here from the raw tables (pure pandas, no Streamlit).

Every function takes the prepared table dict `D` and a snapshot timestamp `as_of`
(timezone-aware, Asia/Kolkata) so any past date can be replayed exactly.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

IST = "Asia/Kolkata"
OPEN_STAGES = ["prospecting", "contacted", "proposal_sent", "negotiating"]
WON = "partner_confirmed"
LOST_STAGES = ["lost", "withdrawn"]
ALL_STAGES = OPEN_STAGES + [WON] + LOST_STAGES
PROPOSAL_OR_LATER = ["proposal_sent", "negotiating", WON]
WARM_CHANNELS = {"introduction", "web_inbound"}
POSITIVE_OUTCOMES = {"positive", "introduced", "interest_submitted", "scheduled", "attended"}
RESPONSE_EVENTS = {"replied", "introduction_received", "web_inbound", "meeting_booked", "meeting_held", "opt_out"}

COLUMNS = {
    "event": ["event_name", "history_start", "history_end", "event_starts_at", "event_ends_at", "timezone", "currency", "fictional"],
    "targets": ["effective_at", "qualified_brands_goal", "confirmed_partnerships_goal", "target_version"],
    "brands": ["brand_id", "brand_name", "industry", "owner_name", "owner_id", "created_at"],
    "contacts": ["contact_id", "contact_name", "job_title", "brand_name", "brand_id", "created_at"],
    "campaigns": ["sponsor_campaign_id", "campaign_name", "channel", "objective", "audience", "owner_name", "owner_id",
                  "planned_start_at", "planned_end_at", "created_at"],
    "interactions": ["interaction_id", "brand_name", "contact_name", "campaign_name", "channel", "event_type", "outcome", "summary",
                     "occurred_at", "attempt_id", "origin_interaction_id", "brand_id", "contact_id", "sponsor_campaign_id", "owner_id"],
    "qualification_history": ["history_id", "brand_name", "qualification_status", "reason", "source_campaign_name", "effective_at",
                              "brand_id", "sponsor_campaign_id"],
    "opportunities": ["opportunity_id", "opportunity_name", "brand_name", "primary_contact_name", "originating_campaign_name",
                      "support_type", "created_at", "brand_id", "primary_contact_id", "sponsor_campaign_id"],
    "opportunity_history": ["history_id", "opportunity_name", "brand_name", "stage", "proposed_value_inr", "confirmed_value_inr",
                            "owner_name", "effective_at", "opportunity_id", "brand_id", "owner_id", "source"],
    "activations": ["activation_id", "brand_name", "opportunity_name", "attendee_campaign_name", "activation_note", "linked_at",
                    "brand_id", "opportunity_id", "attendee_campaign_id"],
    "payments": ["payment_id", "opportunity_id", "amount_inr", "kind", "due_date", "received_at", "source", "note", "created_at"],
    "ideas": ["idea_id", "name", "campaign_ids", "owner_name", "budget_inr", "base_cash_inr", "stretch_cash_inr", "score", "status",
              "leading_signal", "scale_if", "change_if", "stop_if"],
    "tasks": ["task_id", "title", "owner_name", "due_date", "status", "priority", "idea_id", "opportunity_id",
              "sponsor_campaign_id", "created_by", "reason", "created_at", "updated_at"],
}
TS_COLS = {
    "event": ["history_start", "history_end", "event_starts_at", "event_ends_at"],
    "targets": ["effective_at"],
    "brands": ["created_at"], "contacts": ["created_at"],
    "campaigns": ["planned_start_at", "planned_end_at", "created_at"],
    "interactions": ["occurred_at"], "qualification_history": ["effective_at"],
    "opportunities": ["created_at"], "opportunity_history": ["effective_at"],
    "activations": ["linked_at"], "payments": ["received_at", "created_at"],
    "tasks": ["created_at", "updated_at"],
}
DATE_COLS = {"payments": ["due_date"], "tasks": ["due_date"]}
NUM_COLS = {
    "opportunity_history": ["proposed_value_inr", "confirmed_value_inr"],
    "payments": ["amount_inr"],
    "ideas": ["budget_inr", "base_cash_inr", "stretch_cash_inr", "score"],
    "targets": ["qualified_brands_goal", "confirmed_partnerships_goal"],
}


# ---------------------------------------------------------------- preparation
def prepare(raw: dict) -> dict:
    """Give every table its expected columns and proper datetime / number types."""
    D = {}
    for name, cols in COLUMNS.items():
        df = raw.get(name)
        df = pd.DataFrame(df) if df is not None else pd.DataFrame()
        for c in cols:
            if c not in df.columns:
                df[c] = None
        df = df.copy()
        for c in TS_COLS.get(name, []):
            df[c] = pd.to_datetime(df[c], utc=True, errors="coerce", format="mixed").dt.tz_convert(IST)
        for c in DATE_COLS.get(name, []):
            df[c] = pd.to_datetime(df[c], errors="coerce", format="mixed").dt.date
        for c in NUM_COLS.get(name, []):
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
        D[name] = df
    if "source" in D["opportunity_history"]:
        D["opportunity_history"]["source"] = D["opportunity_history"]["source"].fillna("dataset")
    return D


def end_of_day(d) -> pd.Timestamp:
    ts = pd.Timestamp(d)
    if ts.tzinfo is None:
        ts = ts.tz_localize(IST)
    return ts.normalize() + pd.Timedelta(hours=23, minutes=59, seconds=59)


def event_info(D) -> dict:
    ev = D["event"]
    if ev.empty:
        return {"event_name": "CampusFest", "event_starts_at": pd.Timestamp("2025-04-12 10:00", tz=IST),
                "history_start": pd.Timestamp("2025-01-15", tz=IST), "history_end": pd.Timestamp("2025-04-20", tz=IST)}
    return ev.iloc[0].to_dict()


def targets_for(D, as_of, mode: str = "revised") -> dict:
    t = D["targets"].sort_values("effective_at")
    if t.empty:
        return {"qualified_goal": 0, "partnerships_goal": 0, "version": "No targets", "launch": 0, "revised": 0, "effective_at": None}
    if mode == "launch":
        row = t.iloc[0]
    elif mode == "revised":
        row = t.iloc[-1]
    else:  # as of the snapshot date
        past = t[t["effective_at"] <= as_of]
        row = past.iloc[-1] if len(past) else t.iloc[0]
    return {
        "qualified_goal": int(row["qualified_brands_goal"]),
        "partnerships_goal": int(row["confirmed_partnerships_goal"]),
        "version": row["target_version"],
        "effective_at": row["effective_at"],
        "launch": int(t.iloc[0]["confirmed_partnerships_goal"]),
        "revised": int(t.iloc[-1]["confirmed_partnerships_goal"]),
        "launch_qualified": int(t.iloc[0]["qualified_brands_goal"]),
    }


def owner_directory(D) -> dict:
    """owner_name -> owner_id, collected from every table that has both."""
    pairs = {}
    for tname in ["brands", "campaigns", "opportunity_history"]:
        df = D[tname][["owner_name", "owner_id"]].dropna()
        for n, i in df.drop_duplicates().itertuples(index=False):
            pairs.setdefault(n, i)
    for n in D["ideas"]["owner_name"].dropna().unique():
        pairs.setdefault(n, None)
    return dict(sorted(pairs.items()))


# ---------------------------------------------------------------- snapshots
def opp_snapshot(D, as_of) -> pd.DataFrame:
    """Latest full-state version of every opportunity on or before `as_of` (mirrors SQL opp_snapshot)."""
    o = D["opportunities"]
    h = D["opportunity_history"]
    h = h[h["effective_at"] <= as_of].sort_values(["opportunity_id", "effective_at", "history_id"])
    cols = list(o.columns) + ["stage", "proposed_value_inr", "confirmed_value_inr", "owner_name", "version_at", "source",
                              "stage_since", "won_at", "idle_days", "channel", "campaign_name", "warm", "is_open",
                              "paid_inr", "due_inr"]
    if h.empty or o.empty:
        return pd.DataFrame(columns=cols)
    last = h.groupby("opportunity_id", sort=False).tail(1).set_index("opportunity_id")
    since = {}
    for oid, g in h.groupby("opportunity_id", sort=False):
        stages, ts = g["stage"].tolist(), g["effective_at"].tolist()
        i = len(stages) - 1
        while i > 0 and stages[i - 1] == stages[-1]:
            i -= 1
        since[oid] = ts[i]
    won_at = h[h["stage"] == WON].groupby("opportunity_id")["effective_at"].min()

    snap = o[o["created_at"] <= as_of].merge(
        last[["stage", "proposed_value_inr", "confirmed_value_inr", "owner_name", "effective_at", "source"]]
        .rename(columns={"effective_at": "version_at"}),
        left_on="opportunity_id", right_index=True, how="inner")
    snap["stage_since"] = snap["opportunity_id"].map(since)
    snap["won_at"] = snap["opportunity_id"].map(won_at)
    snap["idle_days"] = ((as_of - snap["stage_since"]).dt.total_seconds() // 86400).astype(int)
    camp = D["campaigns"].set_index("sponsor_campaign_id")
    snap["channel"] = snap["sponsor_campaign_id"].map(camp["channel"])
    snap["campaign_name"] = snap["sponsor_campaign_id"].map(camp["campaign_name"]).fillna(snap["originating_campaign_name"])
    snap["warm"] = snap["channel"].isin(WARM_CHANNELS)
    snap["is_open"] = snap["stage"].isin(OPEN_STAGES)
    paid = received_payments(D, as_of).groupby("opportunity_id")["amount_inr"].sum()
    snap["paid_inr"] = snap["opportunity_id"].map(paid).fillna(0)
    is_cash_won = (snap["stage"] == WON) & (snap["support_type"] == "cash")
    snap["due_inr"] = np.where(is_cash_won, (snap["confirmed_value_inr"] - snap["paid_inr"]).clip(lower=0), 0)
    return snap.reset_index(drop=True)


def qual_snapshot(D, as_of) -> pd.DataFrame:
    q = D["qualification_history"]
    q = q[q["effective_at"] <= as_of].sort_values(["brand_id", "effective_at"])
    return q.groupby("brand_id").tail(1).reset_index(drop=True)


def received_payments(D, as_of) -> pd.DataFrame:
    p = D["payments"]
    return p[p["received_at"].notna() & (p["received_at"] <= as_of)]


# ---------------------------------------------------------------- headline KPIs
def cash_status(D, snap, as_of) -> dict:
    ev_start = event_info(D)["event_starts_at"]
    won_cash = snap[(snap["stage"] == WON) & (snap["support_type"] == "cash")]
    ids = set(won_cash["opportunity_id"])
    p_all = D["payments"]
    p = p_all[p_all["opportunity_id"].isin(ids)]
    rec = p[p["received_at"].notna() & (p["received_at"] <= as_of)]
    pre = float(rec.loc[rec["received_at"] < ev_start, "amount_inr"].sum())
    post = float(rec.loc[rec["received_at"] >= ev_start, "amount_inr"].sum())
    confirmed_cash = float(won_cash["confirmed_value_inr"].sum())
    unpaid = float(won_cash["due_inr"].sum())
    pending = p[p["received_at"].isna() | (p["received_at"] > as_of)]
    cutoff = (as_of - pd.Timedelta(days=7)).date()
    overdue = pending[pending["due_date"].map(lambda d: d is not None and d == d and d < cutoff).astype(bool)]
    paid_full = int(((won_cash["paid_inr"] >= won_cash["confirmed_value_inr"]) & (won_cash["confirmed_value_inr"] > 0)).sum())
    return {
        "pre_fest": pre, "post_fest": post, "confirmed_cash": confirmed_cash, "unpaid": unpaid,
        "pre_pct": pre / confirmed_cash if confirmed_cash else 0.0,
        "overdue_rows": overdue, "overdue_count": int(overdue["opportunity_id"].nunique()),
        "simulated": bool((p_all["source"] == "simulated").any()),
        "app_rows": int((p_all["source"] == "app").sum()),
        "paid_full_deals": paid_full, "cash_deals": len(won_cash),
    }


def headline(D, snap, as_of, target_mode="revised") -> dict:
    tg = targets_for(D, as_of, target_mode)
    won = snap[snap["stage"] == WON]
    lost_after_signing = snap[snap["stage"].isin(LOST_STAGES) & snap["won_at"].notna()]
    open_ = snap[snap["is_open"]]
    q = D["qualification_history"]
    q = q[q["effective_at"] <= as_of]
    qualified_ever = q.loc[q["qualification_status"] == "qualified", "brand_id"].nunique()
    qcur = qual_snapshot(D, as_of)
    qualified_now = int((qcur["qualification_status"] == "qualified").sum())
    warm, cold = snap[snap["warm"]], snap[~snap["warm"]]
    return {
        "targets": tg,
        "confirmed": len(won),
        "confirmed_value": float(won["confirmed_value_inr"].sum()),
        "confirmed_cash_value": float(won.loc[won["support_type"] == "cash", "confirmed_value_inr"].sum()),
        "confirmed_inkind_value": float(won.loc[won["support_type"] != "cash", "confirmed_value_inr"].sum()),
        "withdrew_after_signing": len(lost_after_signing),
        "withdrew_names": lost_after_signing["brand_name"].tolist(),
        "qualified_ever": int(qualified_ever), "qualified_now": qualified_now,
        "open_count": len(open_), "open_value": float(open_["proposed_value_inr"].sum()),
        "open_median_idle": float(open_["idle_days"].median()) if len(open_) else 0.0,
        "open_by_stage": {s: int((open_["stage"] == s).sum()) for s in OPEN_STAGES},
        "warm_won": int((warm["stage"] == WON).sum()), "warm_total": len(warm),
        "cold_won": int((cold["stage"] == WON).sum()), "cold_total": len(cold),
        "cold_open_value": float(cold.loc[cold["is_open"], "proposed_value_inr"].sum()),
        "open_value_total": float(open_["proposed_value_inr"].sum()),
        "cold_campaigns": sorted(cold["campaign_name"].dropna().unique().tolist()),
    }


def brand_funnel(D, snap, as_of) -> pd.DataFrame:
    brands = D["brands"][D["brands"]["created_at"] <= as_of]
    I = D["interactions"][D["interactions"]["occurred_at"] <= as_of]
    q = D["qualification_history"][D["qualification_history"]["effective_at"] <= as_of]
    h = D["opportunity_history"][D["opportunity_history"]["effective_at"] <= as_of]
    won = snap[snap["stage"] == WON]
    cash_won = won[won["support_type"] == "cash"]
    paid_full = cash_won[(cash_won["paid_inr"] >= cash_won["confirmed_value_inr"]) & (cash_won["confirmed_value_inr"] > 0)]
    rows = [
        ("Researched", len(brands)),
        ("Responded", I.loc[I["event_type"].isin(RESPONSE_EVENTS), "brand_id"].nunique()),
        ("Meeting", I.loc[I["event_type"] == "meeting_held", "brand_id"].nunique()),
        ("Qualified", q.loc[q["qualification_status"] == "qualified", "brand_id"].nunique()),
        ("Proposal", h.loc[h["stage"].isin(PROPOSAL_OR_LATER), "brand_id"].nunique()),
        ("Confirmed", won["brand_id"].nunique()),
        ("Paid in full", paid_full["brand_id"].nunique()),
    ]
    df = pd.DataFrame(rows, columns=["step", "brands"])
    df["conv"] = (df["brands"] / df["brands"].shift(1)).replace([np.inf], np.nan)
    return df


def value_funnel(D, snap, as_of) -> pd.DataFrame:
    h = D["opportunity_history"][D["opportunity_history"]["effective_at"] <= as_of]
    reached = h[h["stage"].isin(PROPOSAL_OR_LATER)]["opportunity_id"].unique()
    won = snap[snap["stage"] == WON]
    rows = [
        ("All deals (proposed)", snap["proposed_value_inr"].sum()),
        ("Proposal sent", snap[snap["opportunity_id"].isin(reached)]["proposed_value_inr"].sum()),
        ("Confirmed", won["confirmed_value_inr"].sum()),
        ("Cash received", won["paid_inr"].sum()),
    ]
    return pd.DataFrame(rows, columns=["step", "value"])


def confirmed_timeseries(D, as_of) -> pd.DataFrame:
    h = D["opportunity_history"].sort_values(["opportunity_id", "effective_at", "history_id"])
    start = event_info(D)["history_start"]
    start = pd.Timestamp(start).tz_convert(IST).normalize() if pd.notna(start) else h["effective_at"].min().normalize()
    days = pd.date_range(start, as_of.normalize(), freq="D", tz=IST)
    if len(days) > 400:  # keep the chart light for long "live" ranges
        days = pd.date_range(start, as_of.normalize(), periods=400, tz=IST)
    out = []
    for d in days:
        e = d + pd.Timedelta(hours=23, minutes=59, seconds=59)
        last = h[h["effective_at"] <= e].groupby("opportunity_id").tail(1)
        out.append((d, int((last["stage"] == WON).sum())))
    return pd.DataFrame(out, columns=["date", "confirmed"])


# ---------------------------------------------------------------- diagnosis
VERDICT_RULE = "Scale: win rate ≥ 60% · Fix: 20–59%, or < 20% with fewer than 8 deals (too early) · Stop: < 20% with 8+ deals"


def campaign_table(D, snap, as_of) -> pd.DataFrame:
    I = D["interactions"][D["interactions"]["occurred_at"] <= as_of]
    rows = []
    for c in D["campaigns"].sort_values("sponsor_campaign_id").itertuples():
        Ic = I[I["sponsor_campaign_id"] == c.sponsor_campaign_id]
        n_brands = Ic["brand_id"].nunique()
        positive = Ic.loc[Ic["outcome"].isin(POSITIVE_OUTCOMES), "brand_id"].nunique()
        meetings = Ic.loc[Ic["event_type"] == "meeting_held", "brand_id"].nunique()
        S = snap[snap["sponsor_campaign_id"] == c.sponsor_campaign_id]
        opps, won = len(S), int((S["stage"] == WON).sum())
        win = won / opps if opps else 0.0
        if opps == 0:
            verdict = "Too early"
        elif win >= 0.6:
            verdict = "Scale"
        elif win >= 0.2 or opps < 8:
            verdict = "Fix"
        else:
            verdict = "Stop"
        rows.append({
            "campaign_id": c.sponsor_campaign_id, "campaign": c.campaign_name, "channel": c.channel,
            "warm": c.channel in WARM_CHANNELS, "owner": c.owner_name,
            "brands": n_brands, "positive_rate": positive / n_brands if n_brands else 0.0,
            "meetings": meetings, "opps": opps, "won": won, "win_rate": win,
            "won_value": float(S.loc[S["stage"] == WON, "confirmed_value_inr"].sum()),
            "open_value": float(S.loc[S["is_open"], "proposed_value_inr"].sum()),
            "open_deals": int(S["is_open"].sum()),
            "median_idle_open": float(S.loc[S["is_open"], "idle_days"].median()) if S["is_open"].any() else 0.0,
            "verdict": verdict,
        })
    return pd.DataFrame(rows).sort_values(["win_rate", "won_value"], ascending=False).reset_index(drop=True)


def stuck_deals(snap, min_idle=14) -> pd.DataFrame:
    s = snap[snap["is_open"] & (snap["idle_days"] > min_idle)]
    return s.sort_values("idle_days", ascending=False).reset_index(drop=True)


def owner_load(D, snap, as_of) -> pd.DataFrame:
    brands = D["brands"][D["brands"]["created_at"] <= as_of]
    names = sorted(set(brands["owner_name"].dropna()) | set(snap["owner_name"].dropna()))
    total = max(len(brands), 1)
    rows = []
    for n in names:
        b = int((brands["owner_name"] == n).sum())
        S = snap[snap["owner_name"] == n]
        rows.append({"owner": n, "brands": b, "brand_share": b / total, "opps": len(S),
                     "open": int(S["is_open"].sum()), "won": int((S["stage"] == WON).sum()),
                     "won_value": float(S.loc[S["stage"] == WON, "confirmed_value_inr"].sum())})
    return pd.DataFrame(rows).sort_values("brands", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------- ideas
def _weeks(start, end) -> float:
    return max((end - start).total_seconds() / (7 * 86400), 1.0)


def idea_signals(D, snap, as_of) -> list[dict]:
    I = D["interactions"][D["interactions"]["occurred_at"] <= as_of]
    camp = D["campaigns"].set_index("sponsor_campaign_id")
    tasks = D["tasks"]
    q = D["qualification_history"][D["qualification_history"]["effective_at"] <= as_of]
    qualified_brands = set(q.loc[q["qualification_status"] == "qualified", "brand_id"])
    out = []
    for idea in D["ideas"].sort_values("idea_id").to_dict("records"):
        iid = int(idea["idea_id"])
        cids = idea.get("campaign_ids") or []
        if isinstance(cids, str):
            cids = [x for x in re.split(r"[{},\s]+", cids) if x]
        T = tasks[tasks["idea_id"] == iid]
        res = {"metric": "No measurable signal in the data yet", "progress": 0.0, "state": "no_data", "detail": ""}

        def window(cid):
            if cid not in camp.index:
                return 1.0
            s, e = camp.loc[cid, "planned_start_at"], camp.loc[cid, "planned_end_at"]
            return _weeks(s, min(e, as_of)) if pd.notna(s) and pd.notna(e) else 1.0

        if iid == 1:
            n_won = int((snap["stage"] == WON).sum())
            done, tot = int((T["status"] == "done").sum()), len(T)
            res.update(metric=f"{n_won} partners to renew · {done}/{tot} renewal tasks done",
                       progress=done / tot if tot else 0.0, state="no_data",
                       detail="The 2025 dataset has no renewal meetings yet; progress is tracked through idea-1 tasks.")
        elif cids and iid == 2:
            cid = cids[0]
            Ic = I[I["sponsor_campaign_id"] == cid]
            intros = Ic.loc[Ic["event_type"] == "introduction_received", "brand_id"].nunique()
            met = Ic.loc[Ic["event_type"] == "meeting_held", "brand_id"].nunique()
            per_wk = intros / window(cid)
            conv = met / intros if intros else 0.0
            state = "met" if per_wk >= 5 and conv >= 0.6 else ("stop" if per_wk < 2 else "below")
            res.update(metric=f"{per_wk:.1f} intros/wk · {conv:.0%} became meetings (target ≥5/wk, ≥60%)",
                       progress=min(per_wk / 5, 1), state=state)
        elif cids and iid == 3:
            Ic = I[I["sponsor_campaign_id"].isin(cids)]
            refs = set(Ic.loc[Ic["event_type"] == "introduction_received", "brand_id"])
            share = len(refs & qualified_brands) / len(refs) if refs else 0.0
            won = int(((snap["sponsor_campaign_id"].isin(cids)) & (snap["stage"] == WON)).sum())
            state = "met" if share >= 0.6 else ("stop" if won == 0 and len(refs) >= 5 else "below")
            res.update(metric=f"{share:.0%} of {len(refs)} referrals qualified · {won} signed (target ≥60%)",
                       progress=min(share / 0.6, 1), state=state)
        elif cids and iid == 4:
            S = snap[snap["sponsor_campaign_id"].isin(cids)]
            avg = float(S["proposed_value_inr"].mean()) if len(S) else 0.0
            forms = I[(I["sponsor_campaign_id"].isin(cids)) & (I["event_type"] == "web_inbound")]["brand_id"].nunique()
            per_wk = forms / window(cids[0])
            state = "met" if avg >= 110000 and per_wk >= 3 else "below"
            res.update(metric=f"Avg proposal ₹{avg/1e5:.2f}L · {per_wk:.1f} forms/wk (target ₹1.1L, ≥3/wk)",
                       progress=min(avg / 110000, 1), state=state)
        elif cids and iid == 5:
            Ic = I[I["sponsor_campaign_id"].isin(cids)]
            contacted = Ic.loc[Ic["event_type"] == "outreach_sent", "brand_id"].nunique()
            pos = Ic.loc[Ic["outcome"] == "positive", "brand_id"].nunique()
            rate = pos / contacted if contacted else 0.0
            h = D["opportunity_history"][D["opportunity_history"]["effective_at"] <= as_of]
            S_ids = snap.loc[snap["sponsor_campaign_id"].isin(cids), "opportunity_id"]
            props = h[h["opportunity_id"].isin(S_ids) & h["stage"].isin(PROPOSAL_OR_LATER)]["opportunity_id"].nunique()
            won = int(((snap["sponsor_campaign_id"].isin(cids)) & (snap["stage"] == WON)).sum())
            n_deals = int(snap["sponsor_campaign_id"].isin(cids).sum())
            state = "met" if rate >= 0.08 else ("stop" if rate < 0.04 or props == 0 else "below")
            res.update(metric=f"{rate:.1%} positive replies ({pos}/{contacted}) · {props} proposals (stop <4%)",
                       progress=min(rate / 0.08, 1), state=state,
                       detail=f"Leading signal only: {won} of {n_deals} deals from these campaigns signed.")
        out.append({**idea, **res, "campaign_ids": cids,
                    "tasks_total": len(T), "tasks_done": int((T["status"] == "done").sum())})
    return out


# ---------------------------------------------------------------- formatting helpers
def inr_short(x) -> str:
    x = float(x or 0)
    if abs(x) >= 1e7:
        return f"₹{x/1e7:.2f}Cr"
    if abs(x) >= 1e5:
        return f"₹{x/1e5:.1f}L"
    if abs(x) >= 1e3:
        return f"₹{x/1e3:.0f}k"
    return f"₹{x:,.0f}"


def inr_full(x) -> str:
    """Indian digit grouping: 1,25,000."""
    n = int(round(float(x or 0)))
    neg, s = n < 0, str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = ",".join([head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1])
        s = head + "," + tail
    return ("-₹" if neg else "₹") + s


def pct(x, digits=0) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x*100:.{digits}f}%"
