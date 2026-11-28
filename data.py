"""Supabase access: cached reads, small safe writes. Uses the service-role key from Streamlit secrets."""
from __future__ import annotations

import time
from datetime import date, datetime, timezone

import streamlit as st

TABLE_KEYS = {
    "event": "event_name", "targets": "effective_at", "brands": "brand_id", "contacts": "contact_id",
    "campaigns": "sponsor_campaign_id", "interactions": "interaction_id", "qualification_history": "history_id",
    "opportunities": "opportunity_id", "opportunity_history": "history_id", "activations": "activation_id",
    "payments": "payment_id", "ideas": "idea_id", "tasks": "task_id",
}
PAGE = 1000  # Supabase returns at most 1000 rows per request, so we page through.


ALIASES = {
    "SUPABASE_URL": ["SUPABASE_URL", "SUPABASE_PROJECT_URL", "PROJECT_URL", "URL"],
    "SUPABASE_SERVICE_KEY": ["SUPABASE_SERVICE_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEY",
                             "SUPABASE_SERVICE_ROLE", "SERVICE_ROLE_KEY", "SERVICE_KEY", "SUPABASE_KEY", "SECRET_KEY", "KEY"],
    "GEMINI_API_KEY": ["GEMINI_API_KEY", "GEMINI_KEY", "GOOGLE_API_KEY", "GEMINI"],
}


def _flat_secrets() -> dict:
    """All secrets as UPPER_CASE names; nested tables like [supabase] key=... become SUPABASE_KEY."""
    out = {}
    try:
        raw = st.secrets.to_dict()
    except Exception:
        return out

    def walk(d, prefix=""):
        for k, v in d.items():
            name = (prefix + str(k)).strip().upper().replace("-", "_").replace(" ", "_")
            if isinstance(v, dict):
                walk(v, name + "_")
            else:
                val = str(v).strip().strip('"').strip("'").strip()
                if val:
                    out[name] = val
    walk(raw)
    return out


def secret(name: str, default: str = "") -> str:
    flat = _flat_secrets()
    for alias in ALIASES.get(name, [name]):
        if flat.get(alias):
            return flat[alias]
    return default


def missing_secrets() -> list[str]:
    missing = [k for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY") if not secret(k)]
    if missing:
        names = ", ".join(sorted(_flat_secrets())) or "none"
        missing[-1] += f"  (names with a value found in Secrets: {names})"
    return missing


@st.cache_resource(show_spinner=False)
def get_client():
    from supabase import create_client
    return create_client(secret("SUPABASE_URL"), secret("SUPABASE_SERVICE_KEY"))


@st.cache_data(ttl=300, show_spinner=False)
def _load_table(name: str) -> list[dict]:
    client = get_client()
    rows, start = [], 0
    while True:
        res = client.table(name).select("*").order(TABLE_KEYS[name]).range(start, start + PAGE - 1).execute()
        batch = res.data or []
        rows.extend(batch)
        if len(batch) < PAGE:
            return rows
        start += PAGE


def load_all() -> dict:
    return {name: _load_table(name) for name in TABLE_KEYS}


def refresh():
    _load_table.clear()


# ---------------------------------------------------------------- writes
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(d: dict) -> dict:
    """Convert numpy / pandas / date types to plain JSON types."""
    out = {}
    for k, v in d.items():
        if v is None:
            out[k] = None
        elif hasattr(v, "item") and not isinstance(v, (str, bytes)):
            out[k] = v.item()
        elif isinstance(v, (datetime, date)):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def _run(fn):
    res = fn()
    refresh()
    return res


def insert_payment(opportunity_id, amount_inr, kind, due_date, received: bool, note: str):
    row = _clean({"opportunity_id": opportunity_id, "amount_inr": int(amount_inr), "kind": kind, "due_date": due_date,
                  "received_at": _now_iso() if received else None, "source": "app", "note": note or None})
    return _run(lambda: get_client().table("payments").insert(row).execute())


def mark_payment_received(payment_id):
    return _run(lambda: get_client().table("payments").update({"received_at": _now_iso()})
                .eq("payment_id", int(payment_id)).execute())


def insert_opp_version(opp: dict, stage, proposed, confirmed, owner_name, owner_id):
    row = _clean({
        "history_id": f"OHA{int(time.time() * 1000)}", "opportunity_id": opp["opportunity_id"],
        "opportunity_name": opp["opportunity_name"], "brand_name": opp["brand_name"], "brand_id": opp["brand_id"],
        "stage": stage, "proposed_value_inr": int(proposed), "confirmed_value_inr": int(confirmed),
        "owner_name": owner_name, "owner_id": owner_id, "effective_at": _now_iso(), "source": "app"})
    return _run(lambda: get_client().table("opportunity_history").insert(row).execute())


def insert_opportunity(new_id, brand: dict, name, campaign: dict, support_type, proposed, owner_name, owner_id,
                       contact: dict | None):
    now = _now_iso()
    opp = _clean({
        "opportunity_id": new_id, "opportunity_name": name, "brand_name": brand["brand_name"], "brand_id": brand["brand_id"],
        "primary_contact_name": (contact or {}).get("contact_name"), "primary_contact_id": (contact or {}).get("contact_id"),
        "originating_campaign_name": campaign["campaign_name"], "sponsor_campaign_id": campaign["sponsor_campaign_id"],
        "support_type": support_type, "created_at": now})
    hist = _clean({
        "history_id": f"OHA{int(time.time() * 1000)}", "opportunity_id": new_id, "opportunity_name": name,
        "brand_name": brand["brand_name"], "brand_id": brand["brand_id"], "stage": "prospecting",
        "proposed_value_inr": int(proposed), "confirmed_value_inr": 0, "owner_name": owner_name, "owner_id": owner_id,
        "effective_at": now, "source": "app"})

    def go():
        c = get_client()
        c.table("opportunities").insert(opp).execute()
        return c.table("opportunity_history").insert(hist).execute()
    return _run(go)


def insert_tasks(rows: list[dict]):
    clean = [_clean({k: v for k, v in r.items() if v not in ("", None) or k in ("reason",)}) for r in rows]
    return _run(lambda: get_client().table("tasks").insert(clean).execute())


def update_task(task_id, **fields):
    fields = _clean({**fields, "updated_at": _now_iso()})
    return _run(lambda: get_client().table("tasks").update(fields).eq("task_id", int(task_id)).execute())


def delete_task(task_id):
    return _run(lambda: get_client().table("tasks").delete().eq("task_id", int(task_id)).execute())


def update_idea_status(idea_id, status):
    return _run(lambda: get_client().table("ideas").update({"status": status}).eq("idea_id", int(idea_id)).execute())
