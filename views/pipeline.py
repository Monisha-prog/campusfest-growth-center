from __future__ import annotations

import re
from datetime import date, timedelta

import streamlit as st

from lib import data, metrics as M, ui

STAGE_FILTERS = ["All", "All open"] + M.ALL_STAGES


def _label(r) -> str:
    return f"{r.opportunity_id} · {r.brand_name}"


def render(ctx, goto):
    D, snap, as_of = ctx["D"], ctx["snap"], ctx["as_of"]
    ss = st.session_state
    owners = M.owner_directory(D)
    for k in ("f_stage", "f_campaign", "f_owner"):
        ss.setdefault(k, "All")

    t1, f1, f2, f3, f4 = st.columns([2.6, 1, 1.2, 1, .9], vertical_alignment="bottom")
    t1.markdown('<div class="cf-title">Pipeline & Cash</div><div class="cf-sub">Edit deals and log payments · analytics update on save</div>',
                unsafe_allow_html=True)
    stage = f1.selectbox("Stage", STAGE_FILTERS, key="f_stage")
    campaigns = ["All"] + sorted(snap["campaign_name"].dropna().unique().tolist())
    if ss.f_campaign not in campaigns:
        ss.f_campaign = "All"
    camp = f2.selectbox("Campaign", campaigns, key="f_campaign")
    owner_opts = ["All"] + list(owners)
    if ss.f_owner not in owner_opts:
        ss.f_owner = "All"
    owner = f3.selectbox("Owner", owner_opts, key="f_owner")

    deals = snap.copy()
    if stage == "All open":
        deals = deals[deals["is_open"]]
    elif stage != "All":
        deals = deals[deals["stage"] == stage]
    if camp != "All":
        deals = deals[deals["campaign_name"] == camp]
    if owner != "All":
        deals = deals[deals["owner_name"] == owner]
    order = {s: i for i, s in enumerate(["negotiating", "proposal_sent", "contacted", "prospecting", M.WON, "lost", "withdrawn"])}
    deals = deals.assign(_o=deals["stage"].map(order)).sort_values(["_o", "proposed_value_inr"], ascending=[True, False])

    export = deals[["opportunity_id", "brand_name", "opportunity_name", "campaign_name", "support_type", "stage",
                    "proposed_value_inr", "confirmed_value_inr", "paid_inr", "due_inr", "owner_name", "idle_days"]]
    f4.download_button("⬇ Export CSV", export.to_csv(index=False).encode(), file_name=f"deals_{as_of:%Y%m%d}.csv",
                       mime="text/csv", width="stretch")

    # ---------------------------------------------------------- cash + payment
    cash = M.cash_status(D, snap, as_of)
    c1, c2 = st.columns([2.2, 1])
    with c1:
        with st.container(key="card-cash"):
            st.markdown("**Cash status · confirmed cash deals**")
            a, b, c = st.columns(3)
            a.markdown(f"<div class='sub'>Collected pre-fest</div><div class='val' style='font-size:2rem;font-weight:600'>{M.inr_short(cash['pre_fest'])}</div>"
                       f"{ui.bar(cash['pre_pct'], thin=True)}<div class='sub'>{M.pct(cash['pre_pct'])} of {M.inr_short(cash['confirmed_cash'])} cash confirmed</div>",
                       unsafe_allow_html=True)
            post_frac = cash["post_fest"] / cash["confirmed_cash"] if cash["confirmed_cash"] else 0
            b.markdown(f"<div class='sub'>Paid after fest</div><div class='val' style='font-size:2rem;font-weight:600'>{M.inr_short(cash['post_fest'])}</div>"
                       f"{ui.bar(post_frac, thin=True)}<div class='sub'>counts after the event, not pre-fest</div>",
                       unsafe_allow_html=True)
            un_frac = cash["unpaid"] / cash["confirmed_cash"] if cash["confirmed_cash"] else 0
            c.markdown(f"<div class='sub'>Still unpaid</div><div class='val' style='font-size:2rem;font-weight:600'>{M.inr_short(cash['unpaid'])}</div>"
                       f"{ui.bar(un_frac, 'coral', thin=True)}<div class='sub'>{cash['overdue_count']} deal(s) with invoice &gt;7 days overdue → founder call</div>",
                       unsafe_allow_html=True)
            if cash["simulated"]:
                st.markdown(ui.pill("Payments include simulated demo data · log real receipts on the right", "amber"),
                            unsafe_allow_html=True)
    with c2:
        with st.container(key="card-logpay"):
            st.markdown("**Log a payment**")
            pay_opts = snap[snap["stage"] == M.WON].sort_values("due_inr", ascending=False)
            if pay_opts.empty:
                pay_opts = snap
            labels = {_label(r): r for r in pay_opts.itertuples()}
            sel = st.selectbox("Deal", list(labels), key="pay_deal")
            r = labels.get(sel)
            a, b = st.columns(2)
            amt = a.number_input("Amount ₹", min_value=1, step=500, key=f"pay_amt_{sel}",
                                 value=int(r.due_inr) if r is not None and r.due_inr > 0 else 10000)
            kind = b.selectbox("Type", ["balance", "advance", "full"], key="pay_kind")
            received = st.toggle("Money received today", value=True, key="pay_recv")
            due = st.date_input("Due date", value=date.today() + timedelta(days=7), key="pay_due", disabled=received)
            note = st.text_input("Note (optional)", key="pay_note", placeholder="UTR / bank ref")
            if st.button("Record payment", type="primary", key="pay_go", width="stretch"):
                try:
                    data.insert_payment(r.opportunity_id, amt, kind, date.today() if received else due, received, note)
                    st.success("Saved. Switch Snapshot to **Live (now)** to see it in the cash totals.")
                except Exception as ex:
                    st.error(f"Could not save: {ex}")

    # ---------------------------------------------------------- deals list + editor
    st.write("")
    l, r_ = st.columns([1.25, 1])
    with l:
        with st.container(key="soft-deals"):
            open_n = int(snap["is_open"].sum())
            neg_n = int((snap["stage"] == "negotiating").sum())
            won_n = int((snap["stage"] == M.WON).sum())
            st.markdown(f"**Deals** &nbsp; {ui.pill(f'All open · {open_n}', 'grey')} {ui.pill(f'Negotiating · {neg_n}', 'blue')} "
                        f"{ui.pill(f'Confirmed · {won_n}', 'green')} &nbsp; <span class='sub'>showing {len(deals)}</span>",
                        unsafe_allow_html=True)
            focus = ss.get("focus_opp")
            with st.container(height=560, border=False):
                ui.html_block("".join(
                    f"<div class='deal {'focus' if d.opportunity_id == focus else ''}' style='grid-template-columns:36px 1.4fr 1.2fr .9fr .8fr'>"
                    f"<div class='avatar'>{ui.initials(d.brand_name)}</div>"
                    f"<div><div class='nm'>{ui.e(d.brand_name)}</div><div class='sm'>{d.opportunity_id} · {ui.e(d.owner_name)}</div></div>"
                    f"<div>{ui.pill(d.stage, ui.STAGE_PILL.get(d.stage, 'grey'))}</div>"
                    f"<div class='money'>{M.inr_full(d.confirmed_value_inr if d.stage == M.WON else d.proposed_value_inr)}</div>"
                    f"<div class='sm' style='text-align:right'>"
                    f"{('paid' if d.due_inr == 0 else M.inr_short(d.due_inr) + ' due') if d.stage == M.WON and d.support_type == 'cash' else ('in-kind' if d.stage == M.WON else f'{d.idle_days} days')}</div></div>"
                    for d in deals.itertuples()) or "<div class='sub'>No deals match these filters.</div>")
    with r_:
        with st.container(key="card-editor"):
            labels = [_label(d) for d in deals.itertuples()]
            if not labels:
                st.info("No deal selected.")
            else:
                if focus:
                    fl = [x for x in labels if x.startswith(focus + " ")]
                    if fl:
                        ss.deal_sel = fl[0]
                    ss.focus_opp = None
                if ss.get("deal_sel") not in labels:
                    ss.deal_sel = labels[0]
                sel = st.selectbox("Opportunity", labels, key="deal_sel")
                d = deals[deals["opportunity_id"] == sel.split(" · ")[0]].iloc[0]
                ui.html_block(
                    f"<div class='row' style='justify-content:flex-start;gap:36px'>"
                    f"<div><div class='sub'>Opportunity</div><div class='val' style='font-size:1.7rem'># {d.opportunity_id}</div></div>"
                    f"<div><div class='sub'>Brand</div><div style='font-size:1.3rem;font-weight:600'>{ui.e(d.brand_name)}</div></div>"
                    f"<div><div class='sub'>Owner</div><div style='font-size:1.1rem;font-weight:600'>{ui.e(d.owner_name)}</div></div></div>"
                    f"<div class='sub' style='margin:6px 0 10px'>Campaign: <b>{ui.e(d.campaign_name)}</b> · {ui.e(d.support_type)} · "
                    f"stage since {d.stage_since:%d %b %Y} ({d.idle_days} days)</div>"
                    f"<div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px'>"
                    f"<div class='kpi-navy' style='background:#e3ecfb;color:{ui.INK}'><div class='v' style='font-size:1.3rem'>{M.inr_full(d.proposed_value_inr)}</div><div class='l' style='color:{ui.MUTED}'>Proposed</div></div>"
                    f"<div class='kpi-navy' style='background:#e3ecfb;color:{ui.INK}'><div class='v' style='font-size:1.3rem'>{M.inr_full(d.confirmed_value_inr)}</div><div class='l' style='color:{ui.MUTED}'>Confirmed</div></div>"
                    f"<div class='kpi-navy' style='background:#e3ecfb;color:{ui.INK}'><div class='v' style='font-size:1.3rem'>{M.inr_full(d.paid_inr)}</div><div class='l' style='color:{ui.MUTED}'>Paid so far</div></div></div>")
                with st.form(f"edit_{d.opportunity_id}"):
                    a, b = st.columns(2)
                    new_stage = a.selectbox("Stage", M.ALL_STAGES, index=M.ALL_STAGES.index(d.stage))
                    olist = list(owners)
                    new_owner = b.selectbox("Owner", olist, index=olist.index(d.owner_name) if d.owner_name in olist else 0)
                    a, b = st.columns(2)
                    prop = a.number_input("Proposed ₹", min_value=0, step=5000, value=int(d.proposed_value_inr))
                    conf = b.number_input("Confirmed ₹", min_value=0, step=5000, value=int(d.confirmed_value_inr))
                    if st.form_submit_button("💾 Save as new version", type="primary"):
                        if new_stage == M.WON and conf == 0:
                            st.error("A partner_confirmed deal needs a confirmed value.")
                        elif new_stage != M.WON and conf > 0:
                            st.error("Confirmed value should be 0 unless the stage is partner_confirmed.")
                        else:
                            try:
                                data.insert_opp_version(d.to_dict(), new_stage, prop, conf, new_owner, owners.get(new_owner))
                                st.success("Saved as a new history version. It appears in the **Live (now)** snapshot; "
                                           "past snapshots stay unchanged.")
                            except Exception as ex:
                                st.error(f"Could not save: {ex}")
                st.caption("Each save adds a new history version. Past snapshots stay unchanged.")
                pays = D["payments"][D["payments"]["opportunity_id"] == d.opportunity_id].sort_values("payment_id")
                if len(pays):
                    st.markdown("**Payments for this deal**")
                    for p in pays.itertuples():
                        got = p.received_at is not None and p.received_at == p.received_at
                        x, y = st.columns([4, 1.3], vertical_alignment="center")
                        x.markdown(f"<span class='sub'>{M.inr_full(p.amount_inr)} · {p.kind} · due {p.due_date} · "
                                   f"{'received ' + f'{p.received_at:%d %b %Y}' if got else 'not received'} · {p.source}</span>",
                                   unsafe_allow_html=True)
                        if not got and y.button("Mark received", key=f"recv_{p.payment_id}"):
                            data.mark_payment_received(p.payment_id)
                            st.rerun()

        with st.expander("＋ Add opportunity"):
            brands = D["brands"].sort_values("brand_name")
            with st.form("new_opp"):
                bname = st.selectbox("Brand", brands["brand_name"].tolist())
                cmap = {c.campaign_name: c for c in D["campaigns"].itertuples()}
                cname = st.selectbox("Originating campaign", list(cmap))
                a, b = st.columns(2)
                stype = a.selectbox("Support type", ["cash", "in_kind"])
                prop = b.number_input("Proposed ₹", min_value=0, step=5000, value=50000)
                olist = list(owners)
                own = st.selectbox("Owner", olist)
                title = st.text_input("Opportunity name (optional)", placeholder="<Brand> festival partnership")
                if st.form_submit_button("Create opportunity", type="primary"):
                    b_row = brands[brands["brand_name"] == bname].iloc[0].to_dict()
                    nums = [int(m.group(1)) for x in D["opportunities"]["opportunity_id"].dropna()
                            if (m := re.match(r"O(\d+)$", str(x)))]
                    new_id = f"O{(max(nums) if nums else 0) + 1:03d}"
                    cts = D["contacts"][D["contacts"]["brand_id"] == b_row["brand_id"]]
                    contact = cts.iloc[0].to_dict() if len(cts) else None
                    c = cmap[cname]
                    try:
                        data.insert_opportunity(new_id, b_row, title.strip() or f"{bname} festival partnership",
                                                {"campaign_name": c.campaign_name, "sponsor_campaign_id": c.sponsor_campaign_id},
                                                stype, prop, own, owners.get(own), contact)
                        st.success(f"Created {new_id}. Switch Snapshot to **Live (now)** to see it.")
                    except Exception as ex:
                        st.error(f"Could not create: {ex}")
