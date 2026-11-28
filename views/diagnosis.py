from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from lib import data, metrics as M, ui


def render(ctx, goto):
    D, snap, as_of = ctx["D"], ctx["snap"], ctx["as_of"]
    ss = st.session_state
    camp = M.campaign_table(D, snap, as_of)

    t1, t2 = st.columns([4, 1.3], vertical_alignment="bottom")
    t1.markdown('<div class="cf-title">Campaign Diagnosis</div><div class="cf-sub">Where sponsorship deals are won, stuck or lost</div>',
                unsafe_allow_html=True)
    options = ["All campaigns"] + camp["campaign"].tolist()
    if ss.get("diag_campaign") not in options:
        ss.diag_campaign = "All campaigns"
    pick = t2.selectbox("Campaign", options, key="diag_campaign", label_visibility="collapsed")

    view = camp if pick == "All campaigns" else camp[camp["campaign"] == pick]
    with st.container(key="card-camptable"):
        st.markdown(f"**Campaign performance** <span style='color:{ui.MUTED};font-size:.85rem'>· verdict: {M.VERDICT_RULE}</span>",
                    unsafe_allow_html=True)
        head = ("<div class='deal' style='background:transparent;border:none;font-size:.72rem;color:#6b7a90;"
                "grid-template-columns:2fr .8fr .6fr .8fr .7fr .5fr .5fr 1.5fr .8fr .8fr .7fr'>"
                "<span>CAMPAIGN</span><span>CHANNEL</span><span>BRANDS</span><span>POSITIVE REPLY</span><span>MEETINGS</span>"
                "<span>OPPS</span><span>WON</span><span>WIN RATE</span><span>WON ₹</span><span>OPEN ₹</span><span>VERDICT</span></div>")
        rows = "".join(
            f"<div class='deal' style='grid-template-columns:2fr .8fr .6fr .8fr .7fr .5fr .5fr 1.5fr .8fr .8fr .7fr'>"
            f"<span class='nm'>{ui.e(r.campaign)}</span><span class='sm'>{ui.e(r.channel)}</span><span>{r.brands}</span>"
            f"<span>{M.pct(r.positive_rate)}</span><span>{r.meetings}</span><span>{r.opps}</span><b>{r.won}</b>"
            f"<span style='display:flex;gap:8px;align-items:center'><span style='flex:1'>{ui.bar(r.win_rate, '' if r.win_rate else 'coral', thin=True)}</span>{M.pct(r.win_rate)}</span>"
            f"<span>{M.inr_short(r.won_value)}</span><span>{M.inr_short(r.open_value)}</span>"
            f"<span>{ui.pill(r.verdict, ui.VERDICT_PILL.get(r.verdict, 'grey'))}</span></div>"
            for r in view.itertuples())
        ui.html_block(head + rows)
        st.caption("Brands = distinct brands contacted in the campaign · Positive reply = brands with a positive reply, "
                   "intro, form or meeting · Win rate = confirmed ÷ deals from that campaign.")

    stuck = M.stuck_deals(snap)
    if pick != "All campaigns":
        stuck = stuck[stuck["campaign_name"] == pick]
    owners = M.owner_load(D, snap, as_of)

    st.write("")
    c1, c2, c3 = st.columns([1.5, 1.4, .95])
    with c1:
        with st.container(key="soft-stuck"):
            a, b = st.columns([4, 1], vertical_alignment="center")
            a.markdown("**Stuck deals · no stage change in more than 14 days**")
            b.markdown(ui.pill(f"{len(stuck)} open", "green"), unsafe_allow_html=True)
            show_all = st.toggle("Show all", key="stuck_all") if len(stuck) > 6 else False
            rows = stuck if show_all else stuck.head(6)
            ui.html_block("".join(
                f"<div class='deal' style='grid-template-columns:36px 1.5fr 1.1fr .7fr .7fr .9fr'>"
                f"<div class='avatar'>{ui.initials(r.brand_name)}</div>"
                f"<div><div class='nm'>{ui.e(r.brand_name)}</div><div class='sm'>{ui.e(r.campaign_name)}</div></div>"
                f"<div>{ui.pill(r.stage, ui.STAGE_PILL.get(r.stage, 'grey'))}</div><div class='money'>{M.inr_short(r.proposed_value_inr)}</div>"
                f"<div>{ui.pill(f'{r.idle_days} days', 'red')}</div><div class='sm' style='text-align:right'>{ui.e(r.owner_name)}</div></div>"
                for r in rows.itertuples()) or "<div class='sub'>No stuck deals at this snapshot 🎉</div>")
            top = stuck.head(5)
            if len(top) and st.button(f"Create follow-up tasks for top {len(top)} →", key="mk_followups"):
                rows_ = [{"title": f"Follow up {r.brand_name} ({r.stage}, {r.idle_days} days idle)",
                          "owner_name": r.owner_name, "due_date": date.today() + timedelta(days=3), "priority": "high",
                          "opportunity_id": r.opportunity_id, "sponsor_campaign_id": r.sponsor_campaign_id,
                          "status": "todo", "created_by": "user",
                          "reason": f"Stuck {r.idle_days} days in {r.stage}"} for r in top.itertuples()]
                try:
                    data.insert_tasks(rows_)
                    st.success(f"{len(rows_)} tasks added — see the Tasks & ideas page.")
                except Exception as ex:
                    st.error(f"Could not create tasks: {ex}")
    with c2:
        with st.container(key="card-owners"):
            st.markdown("**Owner load · capacity bottleneck**")
            st.caption("▮ brands owned  ▮ open deals  ▮ won")
            mx = max(owners["brands"].max() if len(owners) else 1, 1)
            ui.html_block("".join(
                f"<div style='margin:10px 0'><div class='row' style='font-size:.88rem'><b>{ui.e(r.owner)}</b>"
                f"<span class='sub'>{r.brands} brands · {r.opps} opps · {r.won} won</span></div>"
                f"<div class='bar thin' style='height:14px;display:flex'>"
                f"<span style='width:{r.brands / mx * 100:.0f}%;background:#b9d3ee;border-radius:0'></span>"
                f"<span style='width:{r.open / mx * 100:.0f}%;background:{ui.NAVY};border-radius:0'></span>"
                f"<span style='width:{r.won / mx * 100:.0f}%;background:{ui.MINT};border-radius:0'></span></div></div>"
                for r in owners.itertuples()))
            idle = owners[(owners["opps"] == 0) & (owners["brands"] > 0)]
            if len(idle):
                r = idle.iloc[0]
                ui.html_block(f"<div class='insight' style='background:#fdece6;border-color:#f8d5c8;font-size:.86rem'>"
                              f"{ui.e(r.owner)} owns <b>{M.pct(r.brand_share)} of brands</b> but no opportunities. "
                              f"Re-assign warm brands to closers, or move {ui.e(r.owner.split()[0])} to closing.</div>")
    with c3:
        stuck_all = M.stuck_deals(snap)
        h = M.headline(D, snap, as_of, ctx["target_mode"])
        for v, l in [(h["open_count"], "Open deals"), (M.inr_short(stuck_all["proposed_value_inr"].sum()), "Stuck value"),
                     (f'{h["open_median_idle"]:.0f} days', "Median idle time"),
                     (f'{h["cold_won"]} / {h["cold_total"]}', "Cold opps won")]:
            ui.html_block(f"<div class='kpi-navy'><div class='v'>{v}</div><div class='l'>{l}</div></div>")
