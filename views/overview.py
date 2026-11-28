from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from lib import metrics as M, ui

FONT = dict(family="Inter, sans-serif", color=ui.INK)


def render(ctx, goto):
    D, snap, as_of = ctx["D"], ctx["snap"], ctx["as_of"]
    h = M.headline(D, snap, as_of, ctx["target_mode"])
    cash = M.cash_status(D, snap, as_of)
    tg = h["targets"]

    ui.html_block('<div class="cf-title">Sponsorship Overview</div>'
                  '<div class="cf-sub">Your current sponsorship summary and pipeline activity</div>')

    c1, c2, c3, c4 = st.columns([1, 1.35, 1, 1])
    with c1:
        badge = ui.pill(M.pct(cash["pre_pct"]), "green")
        sim = " · simulated" if cash["simulated"] else ""
        ui.html_block(ui.card("Cash collected pre-fest", M.inr_short(cash["pre_fest"]),
                              f'{badge} of confirmed cash{sim}', navy=True))
        st.write("")
        ui.html_block(ui.card("Confirmed value", M.inr_short(h["confirmed_value"]),
                              f'{M.inr_short(h["confirmed_cash_value"])} cash · {M.inr_short(h["confirmed_inkind_value"])} in-kind'))
    with c2:
        goal = tg["partnerships_goal"] or 1
        short = goal - h["confirmed"]
        pills = (ui.pill(f'Revised · {tg["revised"]}', "navy" if ctx["target_mode"] != "launch" else "blue") + " " +
                 ui.pill(f'Launch · {tg["launch"]}', "navy" if ctx["target_mode"] == "launch" else "blue"))
        status = ui.pill(f"{short} short", "red") if short > 0 else ui.pill("Goal met", "green")
        withdrew = (f'+{h["withdrew_after_signing"]} withdrew after signing' if h["withdrew_after_signing"] else "")
        ui.html_block(
            f'<div class="cf-card"><div class="lbl">Confirmed partnerships</div><div style="margin:8px 0">{pills}</div>'
            f'<div class="row"><div><span class="val">{h["confirmed"]}</span> <span class="sub">/ {goal}</span></div>{status}</div>'
            f'{ui.bar(h["confirmed"] / goal)}'
            f'<div class="row sub" style="margin-top:8px"><span>{M.pct(h["confirmed"] / goal)} of goal ({ui.e(tg["version"])})</span>'
            f'<span>{ui.e(withdrew)}</span></div></div>')
    with c3:
        with st.container(key="card-gauge"):
            st.markdown("**Qualified brands**")
            qg = tg["qualified_goal"] or 1
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=h["qualified_ever"],
                number=dict(font=dict(size=40, color=ui.INK)),
                gauge=dict(axis=dict(range=[0, max(qg, h["qualified_ever"]) * 1.1], visible=False),
                           bar=dict(color=ui.TEAL, thickness=.35), bgcolor="#eef2f7", borderwidth=0,
                           threshold=dict(line=dict(color=ui.NAVY, width=3), thickness=.8, value=qg))))
            fig.update_layout(height=150, margin=dict(l=10, r=10, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", font=FONT)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            ratio = h["qualified_ever"] / qg
            ui.html_block(f'<div class="sub" style="text-align:center">of {qg} qualified-brand goal · '
                          f'{ui.pill(M.pct(ratio), "green" if ratio >= 1 else "amber")}</div>')
    with c4:
        mx = max(h["open_by_stage"].values() or [1]) or 1
        rows = "".join(f'<div class="stage-row"><span>{s.replace("_", " ").title()}</span>{ui.bar(n / mx, "coral", thin=True)}<b>{n}</b></div>'
                       for s, n in h["open_by_stage"].items())
        idle_txt = "{} deals · median {:.0f} days idle".format(h["open_count"], h["open_median_idle"])
        ui.html_block(
            f'<div class="cf-card"><div class="lbl">Open pipeline</div><div class="val">{M.inr_short(h["open_value"])}</div>'
            f'{ui.pill(idle_txt, "red")}'
            f'<div style="margin-top:10px">{rows}</div></div>')

    st.write("")
    b1, b2 = st.columns([6, 1], vertical_alignment="center")
    with b1:
        cold = ", ".join(c.replace("Brand ", "").replace("Past Conversation ", "") for c in h["cold_campaigns"]) or "–"
        ui.html_block(
            f'<div class="insight">💡 <b>Warm channels signed {h["warm_won"]} of {h["warm_total"]} opportunities; '
            f'cold channels signed {h["cold_won"]} of {h["cold_total"]}.</b> {M.inr_short(h["cold_open_value"])} of the '
            f'{M.inr_short(h["open_value_total"])} open pipeline sits in cold campaigns ({ui.e(cold)}).</div>')
    with b2:
        st.button("Open Diagnosis →", type="primary", on_click=goto, args=("Diagnosis",), width="stretch")

    st.write("")
    f1, f2 = st.columns([1.55, 1])
    with f1:
        with st.container(key="card-funnel"):
            t1, t2 = st.columns([3, 1.3], vertical_alignment="center")
            t1.markdown("**Sponsor funnel · brands → deals**")
            mode = t2.segmented_control("Funnel mode", ["Brands", "Value ₹"], default="Brands", key="funnel_mode",
                                        label_visibility="collapsed", required=True)
            if mode == "Brands":
                fn = M.brand_funnel(D, snap, as_of)
                prop = fn.loc[fn.step == "Proposal", "brands"].iloc[0]
                conf = fn.loc[fn.step == "Confirmed", "brands"].iloc[0]
                k1, k2 = st.columns([1, 3.4], vertical_alignment="center")
                k1.markdown(f'<div class="val" style="font-size:2.6rem;font-weight:600">{M.pct(conf / prop if prop else 0)}</div>'
                            f'<div class="sub">of brands that got a proposal became confirmed partners</div>',
                            unsafe_allow_html=True)
                colors = [ui.TEAL] * 5 + [ui.NAVY, ui.AMBER]
                labels = [f"{v}<br><span style='font-size:11px;color:#6b7a90'>{'' if c != c else M.pct(c)}</span>"
                          for v, c in zip(fn.brands, fn.conv)]
                fig = go.Figure(go.Bar(x=fn.step, y=fn.brands, marker=dict(color=colors, opacity=.85,
                                       cornerradius=10), text=labels, textposition="outside", cliponaxis=False))
                fig.update_layout(height=300, margin=dict(l=0, r=0, t=30, b=0), yaxis=dict(visible=False),
                                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=FONT, bargap=.35)
                k2.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
                st.caption("Each step counts distinct brands; % = conversion from the previous step. "
                           "'Paid in full' covers cash deals only.")
            else:
                fv = M.value_funnel(D, snap, as_of)
                fig = go.Figure(go.Bar(x=fv.step, y=fv.value, text=[M.inr_short(v) for v in fv.value],
                                       textposition="outside", cliponaxis=False,
                                       marker=dict(color=[ui.TEAL, ui.TEAL, ui.NAVY, ui.AMBER], cornerradius=10)))
                fig.update_layout(height=320, margin=dict(l=0, r=0, t=30, b=0), yaxis=dict(visible=False),
                                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=FONT, bargap=.4)
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with f2:
        with st.container(key="card-goalchart"):
            st.markdown("**Confirmed partnerships vs goal**")
            ts = M.confirmed_timeseries(D, as_of)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=ts.date, y=ts.confirmed, mode="lines", line=dict(color=ui.TEAL, width=3),
                                     fill="tozeroy", fillcolor="rgba(43,182,201,.15)", name="Confirmed"))
            fig.add_hline(y=tg["revised"], line=dict(color=ui.NAVY, dash="dash"),
                          annotation_text=f"Revised goal {tg['revised']}", annotation_position="top left")
            fig.add_hline(y=tg["launch"], line=dict(color="#9aa7b8", dash="dot"),
                          annotation_text=f"Launch goal {tg['launch']}", annotation_position="bottom left")
            fig.update_layout(height=330, margin=dict(l=0, r=10, t=10, b=0), showlegend=False,
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=FONT,
                              yaxis=dict(range=[0, max(tg["revised"], ts.confirmed.max() if len(ts) else 0) * 1.15],
                                         gridcolor="#eef2f7"), xaxis=dict(showgrid=False))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
