from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from lib import data, metrics as M, ui

STATUSES = ["todo", "doing", "blocked", "done"]
STATUS_LABEL = {"todo": "To do", "doing": "Doing", "blocked": "Blocked", "done": "Done"}
IDEA_STATUSES = ["planned", "running", "scaling", "changing", "stopped"]


def _set_task_status(task_id, key):
    try:
        data.update_task(task_id, status=st.session_state[key])
    except Exception as ex:
        st.session_state["task_error"] = str(ex)


def _set_idea_status(idea_id, key):
    try:
        data.update_idea_status(idea_id, st.session_state[key])
    except Exception as ex:
        st.session_state["task_error"] = str(ex)


def render(ctx, goto):
    D, snap, as_of = ctx["D"], ctx["snap"], ctx["as_of"]
    ss = st.session_state
    owners = M.owner_directory(D)
    if ss.get("task_error"):
        st.error("Save failed: " + ss.pop("task_error"))

    t1, t2, t3 = st.columns([4, 1, 1], vertical_alignment="bottom")
    t1.markdown('<div class="cf-title">Tasks & Ideas</div><div class="cf-sub">Run the five bets and track every action item</div>',
                unsafe_allow_html=True)
    opts = ["All"] + list(owners)
    if ss.get("task_owner") not in opts:
        ss.task_owner = "All"
    owner = t2.selectbox("Owner", opts, key="task_owner")
    with t3.popover("＋ New task", width="stretch"):
        with st.form("new_task", clear_on_submit=True):
            title = st.text_input("Title")
            a, b = st.columns(2)
            own = a.selectbox("Owner", list(owners))
            due = b.date_input("Due", value=date.today() + timedelta(days=7))
            a, b = st.columns(2)
            pr = a.selectbox("Priority", ["high", "medium", "low"], index=1)
            ideas = {f"Idea {i.idea_id} · {i.name}": int(i.idea_id) for i in D["ideas"].itertuples()}
            idea = b.selectbox("Idea", ["None"] + list(ideas))
            if st.form_submit_button("Add task", type="primary"):
                if not title.strip():
                    st.error("Title is required.")
                else:
                    try:
                        data.insert_tasks([{"title": title.strip(), "owner_name": own, "due_date": due, "priority": pr,
                                            "idea_id": ideas.get(idea), "status": "todo", "created_by": "user"}])
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Could not add: {ex}")

    ui.html_block('<div class="cf-section">Idea scorecard · live check against the scale / change / stop lines</div>')
    sig = M.idea_signals(D, snap, as_of)
    cols = st.columns(max(len(sig), 1))
    for col, i in zip(cols, sig):
        with col:
            label, kind = ui.SIGNAL[i["state"]]
            kind_bar = "coral" if i["state"] == "stop" else ""
            ui.html_block(
                f"<div class='idea'><div class='n'><span class='num'>{i['idea_id']}</span>{ui.e(i['name'])}</div>"
                f"<div class='s'>{ui.e(i['owner_name'])} · base {M.inr_short(i['base_cash_inr'])} · stretch {M.inr_short(i['stretch_cash_inr'])}</div>"
                f"<div class='m'>{ui.e(i['metric'])}</div>{ui.bar(i['progress'], kind_bar, thin=True)}"
                f"<div class='row' style='margin-top:8px'><span class='s'>{label}</span>{ui.pill(i['status'], ui.IDEA_PILL.get(i['status'], 'grey'))}</div>"
                f"<div class='s' style='margin-top:6px'>{ui.e(i.get('detail', ''))}</div></div>")
            with st.popover("Details & status", width="stretch"):
                st.markdown(f"**Leading signal:** {i['leading_signal']}\n\n**Scale if:** {i['scale_if']}\n\n"
                            f"**Change if:** {i['change_if']}\n\n**Stop if:** {i['stop_if']}\n\n"
                            f"Budget {M.inr_full(i['budget_inr'])} · tasks {i['tasks_done']}/{i['tasks_total']} done")
                k = f"idea_status_{i['idea_id']}"
                cur = i["status"] if i["status"] in IDEA_STATUSES else "running"
                st.selectbox("Status", IDEA_STATUSES, index=IDEA_STATUSES.index(cur), key=k,
                             on_change=_set_idea_status, args=(i["idea_id"], k))

    ui.html_block('<div class="cf-section">Task board · change a card\'s status from its menu · saved to Supabase instantly</div>')
    T = D["tasks"].copy()
    if owner != "All":
        T = T[T["owner_name"] == owner]
    T = T.sort_values(["due_date", "task_id"], na_position="last")
    focus = ss.get("focus_task")
    board = st.columns(4)
    for col, status in zip(board, STATUSES):
        sub = T[T["status"] == status]
        with col:
            with st.container(key=f"card-col-{status}"):
                st.markdown(f"**{STATUS_LABEL[status]}** {ui.pill(len(sub), 'blue')}", unsafe_allow_html=True)
                if sub.empty:
                    st.caption("Nothing here.")
                for t in sub.itertuples():
                    tags = []
                    if t.created_by == "copilot":
                        tags.append(ui.pill("🤖 copilot", "navy"))
                    if t.idea_id == t.idea_id and t.idea_id is not None:
                        tags.append(ui.pill(f"idea {int(t.idea_id)}", "blue"))
                    if t.priority == "high":
                        tags.append(ui.pill("high", "red"))
                    overdue = t.due_date is not None and t.due_date == t.due_date and status != "done" and t.due_date < date.today()
                    due_txt = f"due {t.due_date:%d %b %Y}" if t.due_date == t.due_date and t.due_date is not None else "no due date"
                    ui.html_block(
                        f"<div class='task {'focus' if t.task_id == focus else ''}'><div class='t'>{ui.e(t.title)}</div>"
                        f"<div class='m'>{ui.e(t.owner_name)} · {due_txt}{' · ⚠ overdue' if overdue else ''}</div>{' '.join(tags)}"
                        f"{'<div class=m style=margin-top:6px>' + ui.e(t.reason) + '</div>' if isinstance(t.reason, str) and t.reason else ''}</div>")
                    a, b = st.columns([3, 1], vertical_alignment="center")
                    k = f"task_status_{t.task_id}"
                    a.selectbox("Status", STATUSES, index=STATUSES.index(status), key=k, label_visibility="collapsed",
                                format_func=lambda s: STATUS_LABEL[s], on_change=_set_task_status, args=(t.task_id, k))
                    if b.button("🗑", key=f"del_{t.task_id}", help="Delete task"):
                        data.delete_task(t.task_id)
                        st.rerun()
    ss.focus_task = None
