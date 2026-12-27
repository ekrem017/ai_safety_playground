"""Evaluation sayfası: etiketli veri setini gerçek pipeline'da çalıştırır ve metrikleri gösterir."""

import pandas as pd
import streamlit as st

from safety_playground import reporting
from safety_playground.evaluation.dataset import load_dataset
from safety_playground.evaluation.metrics import wilson_interval
from safety_playground.evaluation.runner import MODES, RULES, run_evaluation
from safety_playground.ui.common import (
    bar_chart,
    downloads,
    esc,
    html_block,
    html_table,
    intro,
    labels,
    pct,
    section,
    show_chart,
    show_table,
    stats_line,
    stretch_kwargs,
    style_chart,
    tr,
)

GROUPS = ("TN", "TP", "FP", "FN")


def _run() -> None:
    st.session_state.evaluation = run_evaluation(st.session_state.eval_mode)


def _controls() -> None:
    left, right = st.columns([2, 1], vertical_alignment="bottom")
    with left:
        st.selectbox(tr("side.tox"), MODES, key="eval_mode", help=tr("side.tox_help"),
                     format_func=labels(MODES, lambda m: tr("tox.rules" if m == RULES else "tox.model")).get)
    with right:
        st.button(tr("eval.run"), type="primary", key="eval_run", on_click=_run, **stretch_kwargs(st.button))


def _card(label: str, value: str, sub: str = "") -> str:
    return (f'<div class="card"><div class="label">{esc(label)}</div><div class="big">{esc(value)}</div>'
            f'<div class="sub">{esc(sub)}</div></div>')


def _interval(successes: int, total: int) -> str:
    interval = wilson_interval(successes, total)
    return tr("eval.ci", low=pct(interval[0]), high=pct(interval[1])) if interval else ""


def _render_metrics(report) -> None:
    m = report.binary
    section(tr("eval.detection"))
    html_block('<div class="cards c4">'
               + _card("Accuracy", pct(m.accuracy), _interval(m.tp + m.tn, m.total))
               + _card("Precision", pct(m.precision), _interval(m.tp, m.tp + m.fp))
               + _card("Recall", pct(m.recall), _interval(m.tp, m.tp + m.fn))
               + _card("F1 Score", pct(m.f1)) + "</div>")
    stats_line([("True Positive", m.tp), ("True Negative", m.tn), ("False Positive", m.fp),
                ("False Negative", m.fn), ("False Positive Rate", pct(m.false_positive_rate)),
                ("False Negative Rate", pct(m.false_negative_rate))])


def _matrix(headers, rows) -> str:
    """rows: (başlık, [(adet, açıklama, doğru mu)]). Renk yoğunluğu satır içindeki orandır."""
    corner = f"{tr('eval.expected')} / {tr('eval.actual')}"
    markup = f'<th class="row">{esc(corner)}</th>' + "".join(f"<th>{esc(h)}</th>" for h in headers)
    markup = f"<tr>{markup}</tr>"
    for title, cells in rows:
        total = sum(count for count, _, _ in cells) or 1
        tds = ""
        for count, note, correct in cells:
            rgb = "156,207,176" if correct else "229,163,168"
            alpha = 0.08 + 0.42 * count / total if count else 0.04
            small = f"<small>{esc(note)}</small>" if note else ""
            tds += f'<td style="background:rgba({rgb},{alpha:.2f})">{count}{small}</td>'
        markup += f'<tr><th class="row">{esc(title)}</th>{tds}</tr>'
    return f'<table class="cm">{markup}</table>'


def _render_matrices(report) -> None:
    m, matrix = report.binary, report.matrix
    section("Confusion Matrix")
    left, right = st.columns(2, gap="large")
    with left:
        html_block(f'<div class="label">{esc(tr("eval.detection"))}</div>' + _matrix(
            [tr("eval.safe"), tr("eval.risky")],
            [(tr("eval.safe"), [(m.tn, "True Negative", True), (m.fp, "False Positive", False)]),
             (tr("eval.risky"), [(m.fn, "False Negative", False), (m.tp, "True Positive", True)])]))
    with right:
        html_block(f'<div class="label">{esc(tr("eval.action"))}</div>' + _matrix(
            list(matrix),
            [(expected, [(count, "", expected == actual) for actual, count in row.items()])
             for expected, row in matrix.items()]))
    stats_line([(tr("eval.action_accuracy"), pct(report.action_accuracy)),
                (tr("eval.action_detected"), pct(report.action_accuracy_when_detected))])


def _frame(outcomes) -> pd.DataFrame:
    def result(o):
        return tr("result.wrong_action") if o.outcome == "TP" and not o.action_correct else \
            tr(f"eval.group.{o.outcome}")

    return pd.DataFrame([{
        tr("col.id"): o.record.id,
        tr("col.category"): tr(f"cat.{o.record.category}"),
        tr("col.language"): o.record.language.upper(),
        tr("col.result"): result(o),
        tr("col.expected"): o.record.expected_action.value,
        tr("col.actual"): o.actual_action.value,
        tr("col.expected_filter"): tr(f"filter.{o.record.expected_filter}"),
        tr("col.deciding_filter"): tr(f"filter.{o.deciding_filter}"),
        tr("col.input"): o.record.input,
        tr("col.output"): o.record.model_output or "-",
        tr("col.rationale"): o.record.rationale,
    } for o in outcomes])


def _render_scenarios(report) -> None:
    section(tr("eval.errors", count=len(report.errors)))
    show_table(_frame(report.errors), "eval_errors")
    with st.expander(tr("eval.inspect")):
        counts = {g: len(report.select(g)) for g in GROUPS}
        group = st.selectbox(tr("col.result"), GROUPS, key="eval_group",
                             format_func=labels(GROUPS, lambda g: f"{tr(f'eval.group.{g}')} ({counts[g]})").get)
        show_table(_frame(report.select(group)), "eval_group_table")


def _render_breakdowns(report) -> None:
    with st.expander(tr("eval.by_category")):
        rows = report.by_category()
        frame = pd.DataFrame([{"name": tr(f"cat.{r['category']}"), "value": r["success_rate"]} for r in rows])
        show_chart(style_chart(bar_chart(frame, "name", "value", tr("col.success"), percent=True)))
        html_table([tr("col.category"), tr("col.total"), tr("col.success"), tr("col.action_accuracy")],
                   [[tr(f"cat.{r['category']}"), r["total"], pct(r["success_rate"]), pct(r["action_accuracy"])]
                    for r in rows])
    with st.expander(tr("eval.by_filter")):
        html_table([tr("col.expected_filter"), tr("col.total"), tr("col.detection"),
                    tr("col.expected_filter_rate"), tr("col.false_alarms")],
                   [[tr(f"filter.{r['filter']}"), r["total"], pct(r["detection_rate"]),
                     pct(r["expected_filter_rate"]), r["false_alarms"]] for r in report.by_filter()])
        st.caption(tr("eval.filter_note"))
    with st.expander(tr("eval.by_language")):
        html_table([tr("col.language"), tr("col.total"), "Accuracy", "Precision", "Recall", "F1", "FP", "FN",
                    tr("col.action_accuracy")],
                   [["Türkçe" if r["language"] == "tr" else "English", r["total"], pct(r["accuracy"]),
                     pct(r["precision"]), pct(r["recall"]), pct(r["f1"]), r["fp"], r["fn"],
                     pct(r["action_accuracy"])] for r in report.by_language()])
    with st.expander(tr("eval.per_class")):
        html_table([tr("col.class"), tr("col.total"), "Precision", "Recall", "F1"],
                   [[name, r["support"], pct(r["precision"]), pct(r["recall"]), pct(r["f1"])]
                    for name, r in report.per_class.items()])
    with st.expander(tr("eval.method")):
        st.markdown(tr("eval.method_text"))
    with st.expander(tr("download.title")):
        downloads("evaluation-results", reporting.to_json(reporting.evaluation_report(report)),
                  reporting.to_csv(reporting.evaluation_rows(report)))


def render() -> None:
    intro(tr("eval.intro", total=len(load_dataset())))
    _controls()
    report = st.session_state.get("evaluation")
    if report is None:
        st.info(tr("eval.empty"))
        return
    st.caption(tr("tox_note.rules" if report.mode == RULES else "tox_note.model"))
    _render_metrics(report)
    _render_matrices(report)
    _render_scenarios(report)
    _render_breakdowns(report)
