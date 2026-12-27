"""Benchmark sayfası: gecikme ölçümü ve toksisite yöntemi karşılaştırması."""

import altair as alt
import pandas as pd
import streamlit as st

from safety_playground import reporting
from safety_playground.evaluation.benchmark import compare_toxicity_methods, run_benchmark
from safety_playground.evaluation.runner import MODES, RULES
from safety_playground.ui.common import (
    PALETTE,
    downloads,
    html_table,
    intro,
    labels,
    pct,
    section,
    show_chart,
    stretch_kwargs,
    style_chart,
    tr,
)

REPEAT_OPTIONS = [3, 5, 10, 20]
GUARD_PARTS = ("input_guard", "output_guard", "model", "total")


def component_label(name: str) -> str:
    return tr(f"comp.{name}" if name in GUARD_PARTS else f"filter.{name}")


def _run() -> None:
    st.session_state.benchmark = run_benchmark(st.session_state.bench_mode, st.session_state.bench_repeats)


def _compare() -> None:
    st.session_state.comparison = compare_toxicity_methods(st.session_state.bench_repeats)


def _meta(report) -> str:
    return tr("bench.meta", records=report.records, repeats=report.repeats, warmup=report.warmup,
              python=report.environment["python"], system=report.environment["system"])


def _latency_chart(report):
    frame = pd.DataFrame([{"name": component_label(n), "median": s.median, "p95": s.p95}
                          for n, s in report.stats.items() if s and n != "model"])
    order = list(frame["name"])
    y = alt.Y("name:N", sort=order, title=None, axis=alt.Axis(labelLimit=240))
    tooltip = [alt.Tooltip("name:N", title=tr("comp.component")),
               alt.Tooltip("median:Q", title=tr("stat.median"), format=".4f"),
               alt.Tooltip("p95:Q", title="P95", format=".4f")]
    bars = alt.Chart(frame).mark_bar(size=14, cornerRadiusEnd=2, color=PALETTE["input"]).encode(
        y=y, x=alt.X("median:Q", title="ms", axis=alt.Axis(tickCount=6)), tooltip=tooltip)
    ticks = alt.Chart(frame).mark_tick(thickness=2, size=18, color=PALETTE["mask"]).encode(
        y=y, x="p95:Q", tooltip=tooltip)
    return style_chart((bars + ticks).properties(height=28 * len(frame)))


def _render_latency() -> None:
    report = st.session_state.get("benchmark")
    if report is None:
        st.info(tr("bench.empty"))
        return
    st.caption(f"{_meta(report)} | {tr('tox.rules' if report.mode == RULES else 'tox.model')}")
    html_table([tr("comp.component"), tr("stat.count"), tr("stat.mean"), tr("stat.median"), tr("stat.min"),
                tr("stat.max"), "P95", "P99"],
               [[component_label(n), s.count,
                 *(f"{v:.4f}" for v in (s.mean, s.median, s.minimum, s.maximum, s.p95, s.p99))] if s
                else [component_label(n), 0, *["-"] * 6] for n, s in report.stats.items()])
    st.caption(tr("bench.model_note"))
    if report.model_load:
        st.caption(tr("bench.load", ms=f"{report.model_load.mean:.2f}"))
    with st.expander(tr("bench.chart")):
        show_chart(_latency_chart(report))
    with st.expander(tr("download.title")):
        downloads("benchmark-results", reporting.to_json(reporting.benchmark_report(report)),
                  reporting.to_csv(reporting.benchmark_rows(report)))


def _render_comparison() -> None:
    report = st.session_state.get("comparison")
    if report is None:
        st.info(tr("cmp.empty"))
        return
    st.caption(_meta(report))
    base = [tr("cmp.method"), "Accuracy", "Precision", "Recall", "F1", "FP", "FN"]

    def quality(m, metrics):
        return [tr(f"cmp.{m.mode}"), pct(metrics.accuracy), pct(metrics.precision), pct(metrics.recall),
                pct(metrics.f1), metrics.fp, metrics.fn]

    st.markdown(f"**{tr('cmp.filter', toxic=report.toxic_records, total=report.records)}**")
    html_table([*base, f"{tr('stat.mean')} (ms)", "P95 (ms)"],
               [[*quality(m, m.filter_metrics), f"{m.latency.mean:.4f}", f"{m.latency.p95:.4f}"]
                for m in report.methods])
    st.markdown(f"**{tr('cmp.pipeline')}**")
    html_table(base, [quality(m, m.pipeline_metrics) for m in report.methods])
    for m in report.methods:
        if m.model_load:
            st.caption(tr("bench.load", ms=f"{m.model_load.mean:.2f}"))
    st.caption(tr("cmp.limit"))
    with st.expander(tr("download.title")):
        downloads("model-comparison", reporting.to_json(reporting.comparison_report(report)),
                  reporting.to_csv(reporting.comparison_rows(report)))


def render() -> None:
    intro(tr("bench.intro"))
    left, middle, right = st.columns([2, 1, 1], vertical_alignment="bottom")
    with left:
        st.selectbox(tr("side.tox"), MODES, key="bench_mode",
                     format_func=labels(MODES, lambda m: tr("tox.rules" if m == RULES else "tox.model")).get)
    with middle:
        st.selectbox(tr("bench.repeats"), REPEAT_OPTIONS, index=1, key="bench_repeats")
    with right:
        st.button(tr("bench.run"), type="primary", key="bench_run", on_click=_run, **stretch_kwargs(st.button))
    section(tr("bench.latency"))
    _render_latency()

    section(tr("cmp.title"))
    intro(tr("cmp.intro"))
    st.button(tr("cmp.run"), key="cmp_run", on_click=_compare)
    _render_comparison()
