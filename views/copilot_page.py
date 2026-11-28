from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from lib import copilot as C, data, metrics as M, ui

SUGGESTIONS = ["Where is the pipeline stuck?", "Are we on track for the partnership goal?",
               "Which idea should we stop?", "How much cash is still unpaid?"]
AUTO = "⚡ Auto · fastest available"


def _new_chat():
    st.session_state.chat = []


def _ask(q):
    st.session_state.pending_question = q


def _facts(ctx) -> str:
    """Build the data pack once per snapshot / data version, then reuse it (keeps answers fast)."""
    D = ctx["D"]
    version = (ctx["snap_label"], ctx["target_mode"], str(ctx["as_of"].floor("min")),
               len(D["opportunity_history"]), len(D["payments"]), len(D["tasks"]),
               str(D["tasks"]["updated_at"].max()), str(D["ideas"]["status"].tolist()))
    cache = st.session_state.setdefault("facts_cache", {})
    if version not in cache:
        cache.clear()
        cache[version] = C.build_facts(D, ctx["snap"], ctx["as_of"], ctx["target_mode"])
    return cache[version]


def _task_card(msg_idx: int, task: dict, owners: dict):
    ss = st.session_state
    with st.container(key=f"card-task-{msg_idx}"):
        st.markdown(f"**Proposed task** · {ui.e(task.get('reason', ''))}")
        with st.form(f"task_form_{msg_idx}"):
            title = st.text_input("Title", value=str(task.get("title", ""))[:200])
            a, b, c = st.columns(3)
            olist = list(owners)
            own = task.get("owner_name")
            owner = a.selectbox("Owner", olist, index=olist.index(own) if own in olist else 0)
            try:
                days = int(task.get("due_in_days", 3))
            except Exception:
                days = 3
            due = b.date_input("Due", value=date.today() + timedelta(days=max(days, 0)))
            pr = str(task.get("priority", "medium")).lower()
            prio = c.selectbox("Priority", ["high", "medium", "low"],
                               index=["high", "medium", "low"].index(pr) if pr in ("high", "medium", "low") else 1)
            x, y, _ = st.columns([1, 1, 3])
            create = x.form_submit_button("✓ Create task", type="primary")
            cancel = y.form_submit_button("Cancel")
        if create:
            try:
                data.insert_tasks([{"title": title.strip() or "Copilot follow-up", "owner_name": owner, "due_date": due,
                                    "priority": prio, "status": "todo", "created_by": "copilot",
                                    "reason": str(task.get("reason", ""))[:500]}])
                ss.chat[msg_idx]["task_state"] = "created"
                st.rerun()
            except Exception as ex:
                st.error(f"Could not create task: {ex}")
        if cancel:
            ss.chat[msg_idx]["task_state"] = "cancelled"
            st.rerun()


def render(ctx, goto):
    ss = st.session_state
    ss.setdefault("chat", [])
    D, snap = ctx["D"], ctx["snap"]
    api_key = data.secret("GEMINI_API_KEY")
    owners = M.owner_directory(D)

    t1, t2 = st.columns([5, 1], vertical_alignment="bottom")
    t1.markdown('<div class="cf-title">AI Growth Copilot</div><div class="cf-sub">Ask questions about live campaign data '
                '· in your language · powered by Gemini</div>', unsafe_allow_html=True)
    t2.button("New chat", on_click=_new_chat, width="stretch")

    if not api_key:
        st.warning("Add GEMINI_API_KEY in the app secrets to switch the copilot on.")
        return

    try:
        models = C.discover_models(api_key)
    except Exception as ex:
        st.error(f"Could not list Gemini models with this key: {str(ex)[:300]}")
        if st.button("Retry"):
            C.discover_models.clear()
            st.rerun()
        return
    if not models:
        st.error("This Gemini key has no text models available.")
        return

    a, b = st.columns([1.3, 1.6])
    lang = a.selectbox("🌐 Reply language", list(C.LANGUAGES), key="copilot_lang")
    pick = b.selectbox("🤖 Model", [AUTO] + models, key="copilot_model",
                       help="Auto lists the models your key can use and tries the fastest first, "
                            "moving to the next one if a model is busy or out of quota.")

    chips = st.columns(len(SUGGESTIONS))
    for col, s in zip(chips, SUGGESTIONS):
        col.button(s, on_click=_ask, args=(s,), width="stretch", key=f"chip_{s}")

    main, side = st.columns([3.2, 1])
    with side:
        h = M.headline(D, snap, ctx["as_of"], ctx["target_mode"])
        meta = ss.get("last_status", {})
        model_line = (f"🤖 {meta['model']} · first words in {meta.get('first_token_s', '–')}s"
                      if meta.get("model") else "🤖 model picked on first question")
        ui.html_block(
            f"<div class='side-navy'><b>Data in use</b><br>📅 {ui.e(ctx['snap_label'])}<br>🎯 {ui.e(ctx['target_label'])} "
            f"({h['targets']['partnerships_goal']} partners)<br>🗂 {len(D['campaigns'])} campaigns · {len(D['brands'])} brands<br>"
            f"💼 {len(snap)} opportunities · {h['open_count']} open<br>💳 {len(D['payments'])} payment rows"
            f"{' (incl. simulated)' if (D['payments']['source'] == 'simulated').any() else ''}<br>{ui.e(model_line)}</div>")
        st.write("")
        with st.container(key="card-how"):
            st.markdown("**How the copilot works**\n\n1. Numbers come from code on the live data, not guesses\n"
                        "2. Replies in the language you pick\n3. Asks before creating any task\n"
                        "4. Says when the data can't answer\n5. Auto-switches model if one is busy")

    with main:
        with st.container(key="card-chat"):
            box = st.container(height=520, border=False)
            with box:
                if not ss.chat:
                    st.caption("Ask anything about campaigns, deals, cash, ideas or tasks — e.g. "
                               "“Kaunsa campaign band karna chahiye?” or “पैसा कितना बाकी है?”")
                for idx, m in enumerate(ss.chat):
                    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "✨"):
                        st.markdown(m["content"])
                        if m.get("meta"):
                            st.markdown(f"<span class='src'>{ui.e(m['meta'])}</span><span class='src ok'>calculated from live data</span>",
                                        unsafe_allow_html=True)
                    if m.get("task") and m.get("task_state") is None:
                        _task_card(idx, m["task"], owners)
                    elif m.get("task_state") == "created":
                        st.success("Task created on the Tasks & ideas board.")

            question = st.chat_input("Ask about campaigns, deals, cash, tasks… (any language)")
            question = question or ss.pop("pending_question", None)
            if question:
                ss.chat.append({"role": "user", "content": question})
                with box:
                    with st.chat_message("user", avatar="🧑"):
                        st.markdown(question)
                    with st.chat_message("assistant", avatar="✨"):
                        ph = st.empty()
                        ph.markdown("_Thinking…_")
                        system = C.system_prompt(_facts(ctx), C.LANGUAGES[lang], date.today().strftime("%d %b %Y"))
                        if pick == AUTO:
                            last = ss.get("last_good_model")
                            cands = ([last] if last in models else []) + [m for m in models if m != last]
                        else:
                            cands = [pick] + [m for m in models if m != pick]
                        cands = cands[:6]
                        status: dict = {}
                        history = [{"role": m["role"], "content": m["content"]} for m in ss.chat[-8:]]
                        while history and history[0]["role"] != "user":
                            history.pop(0)  # Gemini expects the turns to start with the user
                        buf = ""
                        for chunk in C.stream_answer(api_key, cands, system, history, status):
                            buf += chunk
                            ph.markdown(C.split_task(buf)[0] + " ▌")
                        clean, task = C.split_task(buf)
                        if not clean:
                            clean = "⚠️ " + status.get("error", "No answer received. Please try again.")
                        ph.markdown(clean)
                if status.get("model"):
                    ss.last_good_model = status["model"]
                ss.last_status = status
                meta = (f"{status['model']} · {status.get('total_s', '–')}s · {ctx['snap_label']}"
                        if status.get("model") else "")
                ss.chat.append({"role": "assistant", "content": clean, "task": task, "task_state": None, "meta": meta})
                st.rerun()
