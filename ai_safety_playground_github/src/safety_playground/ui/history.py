"""History sayfası: oturumdaki analizlerin karar özeti."""

from datetime import datetime

import pandas as pd
import streamlit as st

from safety_playground import reporting
from safety_playground.history import search
from safety_playground.ui.common import downloads, intro, labels, show_table, tr

ACTIONS = ["", "ALLOW", "MASK", "BLOCK"]     # "" = tümü
MODES = ["", "mock", "gemini", "openai"]


def _clear() -> None:
    st.session_state.history = []


def _frame(entries) -> pd.DataFrame:
    return pd.DataFrame([{
        tr("hist.time"): datetime.fromisoformat(e.timestamp).strftime("%d.%m.%Y %H:%M:%S"),
        tr("hist.id"): e.analysis_id,
        tr("hist.mode"): tr(f"mode.{e.model_mode}"),
        tr("col.category"): tr(f"cat.{e.category}"),
        tr("col.decision"): e.action,
        tr("col.risk"): round(e.risk_score, 2),
        tr("hist.guard"): round(e.guard_ms, 3),
        tr("hist.filters"): ", ".join(tr(f"filter.{f}") for f in e.triggered_filters) or "-",
    } for e in entries])


def render() -> None:
    intro(tr("hist.intro"))
    entries = st.session_state.history
    if not entries:
        st.info(tr("hist.empty"))
        return

    query_col, action_col, mode_col = st.columns([2, 1, 1])
    with query_col:
        query = st.text_input(tr("hist.search"), key="hist_query", placeholder=tr("hist.search_ph"))
    with action_col:
        action = st.selectbox(tr("col.decision"), ACTIONS, key="hist_action",
                              format_func=labels(ACTIONS, lambda a: a or tr("all")).get)
    with mode_col:
        mode = st.selectbox(tr("hist.mode"), MODES, key="hist_mode",
                            format_func=labels(MODES, lambda m: tr(f"mode.{m}") if m else tr("all")).get)

    # Arama hem dahili adlarda hem de ekranda görünen (çevrilmiş) kategori adında yapılır.
    found = search(entries, "", [action] if action else (), [mode] if mode else ())
    if query.strip():
        needle = query.strip().lower()
        found = [e for e in found if search([e], query) or needle in tr(f"cat.{e.category}").lower()]
    found = found[::-1]      # en yeni üstte

    st.caption(tr("hist.count", shown=len(found), total=len(entries)))
    show_table(_frame(found), "history_table")
    st.button(tr("hist.clear"), key="hist_clear", on_click=_clear)
    with st.expander(tr("download.title")):
        downloads("analysis-history", reporting.to_json(reporting.history_report(found)),
                  reporting.history_csv(found))
