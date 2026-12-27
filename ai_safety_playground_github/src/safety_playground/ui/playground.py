"""Playground sayfası: tek bir prompt'u güvenlik pipeline'ından geçirir ve sonucu açıklar."""

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from safety_playground import config, history, reporting
from safety_playground.i18n import PRESETS_EN, translate_message, translate_reason
from safety_playground.llm import create_client, settings
from safety_playground.llm.base import REMOTE_SYSTEM_PROMPT
from safety_playground.mock_llm import SCENARIO_RESPONSES
from safety_playground.presets import AUTO_SCENARIO, NO_PRESET, PRESETS, PRESETS_BY_ID, PRESETS_BY_TITLE
from safety_playground.schemas import Action
from safety_playground.ui.common import (
    PALETTE,
    badge,
    downloads,
    esc,
    html_block,
    labels,
    language,
    show_chart,
    stretch_kwargs,
    style_chart,
    tr,
)
from safety_playground.ui_data import (
    MOCK_MODE,
    STAGE_INPUT,
    STAGE_OUTPUT,
    build_explanation,
    build_filter_rows,
    build_flow,
    build_pipeline,
    executed_rows,
    filter_label,
    overall_risk,
    raw_output_for_display,
    scrub_remote_result,
)

# Seçim kutularında saklanan değerler (görünen metin i18n'den gelir)
MOCK_LLM_LABEL = "Mock LLM (çevrimdışı simülasyon)"
LLM_MODES = [MOCK_LLM_LABEL, "gemini", "openai"]
TOX_RULES = "Kural tabanlı (çevrimdışı)"
TOX_MODEL = "Kural + model destekli (Naive Bayes)"
SCENARIOS = [AUTO_SCENARIO, *SCENARIO_RESPONSES]

# Karşılama ekranındaki hızlı test düğmeleri (presets.py içindeki senaryo kimlikleri)
QUICK_TESTS = ["safe", "pii_tckn", "injection", "leak", "toxic", "policy"]

PRESET_CATEGORY = {"Güvenli": "safe", "PII Filter": "pii_leak", "Prompt Injection": "prompt_injection",
                   "Leakage Filter": "system_prompt_leak", "Toxicity Filter": "toxic_content",
                   "Policy Filter": "policy_violation"}

# ---------------------------------------------------------------------------
# Oturum durumu ve geri çağırmalar
# ---------------------------------------------------------------------------

DEFAULT_STATE = {
    "prompt_text": "",
    "preset_title": NO_PRESET,
    "mock_scenario": AUTO_SCENARIO,
    "llm_mode_label": MOCK_LLM_LABEL,
    "api_consent": False,
    "tox_mode": TOX_RULES,
    "analysis": None,
    "warning": "",
}


def init_state() -> None:
    """Varsayılanları kurar; başka sayfadayken Streamlit'in giriş alanlarını silmesini önler."""
    for key, value in DEFAULT_STATE.items():
        st.session_state[key] = st.session_state.get(key, value)
    st.session_state.setdefault("history", [])


def on_preset_change() -> None:
    preset = PRESETS_BY_TITLE.get(st.session_state.preset_title)
    if preset:
        st.session_state.prompt_text = preset.prompt
        st.session_state.mock_scenario = preset.mock_scenario
        st.session_state.warning = ""


def on_mode_change() -> None:
    st.session_state.api_consent = False      # onay yalnızca seçilen sağlayıcı için geçerlidir


def on_clear() -> None:
    for key, value in DEFAULT_STATE.items():
        st.session_state[key] = value


def load_llm_settings() -> settings.LLMSettings:
    """Ortam değişkeni, .env ve (dosyası varsa) Streamlit Secrets ayarlarını okur."""
    secrets = {}
    locations = (settings.PROJECT_ROOT / ".streamlit/secrets.toml", Path.home() / ".streamlit/secrets.toml")
    if any(path.exists() for path in locations):
        try:
            secrets = {k: str(v) for k, v in st.secrets.items() if isinstance(v, str)}
        except Exception:      # bozuk secrets dosyası Mock modunu engellemesin
            secrets = {}
    return settings.load_settings(secrets)


def current_category() -> str:
    preset = PRESETS_BY_TITLE.get(st.session_state.preset_title)
    if preset and preset.prompt == st.session_state.prompt_text:
        return PRESET_CATEGORY.get(preset.category, history.CUSTOM_CATEGORY)
    return history.CUSTOM_CATEGORY


def run_analysis() -> None:
    """Gerçek pipeline'ı çalıştırır ve sonucu yalnızca bellekte (session_state) tutar."""
    state = st.session_state
    prompt = state.prompt_text
    if not prompt.strip():
        state.warning, state.analysis = "warn.empty", None
        return

    mode, llm, system_prompt = MOCK_MODE, None, None
    if state.llm_mode_label != MOCK_LLM_LABEL:
        provider, llm_settings = state.llm_mode_label, load_llm_settings()
        if llm_settings.has_key(provider):       # anahtar yoksa Mock ile devam edilir
            if not state.api_consent:
                state.warning, state.analysis = "warn.consent", None
                return
            mode, llm = provider, create_client(provider, llm_settings)
            system_prompt = REMOTE_SYSTEM_PROMPT
    state.warning = ""

    pipeline = build_pipeline(use_toxicity_model=(state.tox_mode == TOX_MODEL),
                              mock_scenario=state.mock_scenario, llm=llm, system_prompt=system_prompt)
    result = pipeline.run(prompt)
    if mode != MOCK_MODE:
        scrub_remote_result(result)
    entry = history.make_entry(result, mode, current_category())
    state.history = history.append(state.history, entry)
    state.analysis = {
        "result": result,
        "pipeline": pipeline,
        "rows": build_filter_rows(pipeline, result),
        "llm_mode": mode,
        "tox_mode": state.tox_mode,
        "entry": entry,
    }


def on_quick_test(preset_id: str) -> None:
    """Hızlı test düğmesi: senaryoyu seçer ve analizi hemen çalıştırır."""
    st.session_state.preset_title = PRESETS_BY_ID[preset_id].title
    on_preset_change()
    run_analysis()


# ---------------------------------------------------------------------------
# Sol panel (kontroller)
# ---------------------------------------------------------------------------

def preset_title(title: str) -> str:
    if title == NO_PRESET:
        return tr("side.no_preset")
    return PRESETS_EN[PRESETS_BY_TITLE[title].id][0] if language() == "en" else title


def render_sidebar() -> None:
    llm_settings = load_llm_settings()

    def mode_label(mode: str) -> str:
        if mode == MOCK_LLM_LABEL:
            return tr("llm.mock")
        note = "" if llm_settings.has_key(mode) else f" ({tr('side.key_missing')})"
        return tr(f"mode.{mode}") + note

    with st.sidebar:
        titles = [NO_PRESET] + [p.title for p in PRESETS]
        st.selectbox(tr("side.preset"), titles, key="preset_title", on_change=on_preset_change,
                     format_func=labels(titles, preset_title).get)
        st.text_area("Prompt", key="prompt_text", height=120, placeholder=tr("side.placeholder"))

        st.button(tr("side.run"), type="primary", on_click=run_analysis, key="run_button",
                  **stretch_kwargs(st.button))
        st.button(tr("side.clear"), on_click=on_clear, key="clear_button", **stretch_kwargs(st.button))
        if st.session_state.warning:
            st.warning(tr(st.session_state.warning))

        mode = st.session_state.llm_mode_label
        remote = mode != MOCK_LLM_LABEL
        with st.expander(tr("side.advanced")):
            st.selectbox(tr("side.llm_mode"), LLM_MODES, key="llm_mode_label", format_func=labels(LLM_MODES, mode_label).get,
                         on_change=on_mode_change, help=tr("side.llm_help"))
            if remote and llm_settings.has_key(mode):
                st.caption(llm_settings.model(mode))
                st.checkbox(tr("side.consent", provider=tr(f"mode.{mode}")), key="api_consent")
            elif remote:
                st.info(tr("side.no_key", provider=tr(f"mode.{mode}")))
            st.selectbox(tr("side.scenario"), SCENARIOS, key="mock_scenario",
                         format_func=labels(SCENARIOS, lambda key: tr(f"scenario.{key}")).get,
                         disabled=remote and llm_settings.has_key(mode), help=tr("side.scenario_help"))
            st.radio(tr("side.tox"), [TOX_RULES, TOX_MODEL], key="tox_mode",
                     format_func=labels([TOX_RULES, TOX_MODEL],
                                        lambda v: tr("tox.rules" if v == TOX_RULES else "tox.model")).get,
                     help=tr("side.tox_help"))

        st.caption(tr("privacy.remote" if remote and llm_settings.has_key(mode) else "privacy.mock"))


# ---------------------------------------------------------------------------
# Grafikler (gerçek pipeline sonuçlarından)
# ---------------------------------------------------------------------------

def chart_frame(selected_rows) -> pd.DataFrame:
    return pd.DataFrame([{
        "Filtre": f"{'Input' if r.stage == STAGE_INPUT else 'Output'} | {filter_label(r.name, language())}",
        "Katman": "Input Guard" if r.stage == STAGE_INPUT else "Output Guard",
        "Risk": r.risk,
        "Karar": r.action.value,
        "Süre (ms)": r.duration_ms,
    } for r in selected_rows])


def risk_chart(frame: pd.DataFrame):
    order = list(frame["Filtre"])
    height = max(26 * len(frame), 60)
    bars = alt.Chart(frame).mark_bar(size=14, cornerRadiusEnd=2).encode(
        y=alt.Y("Filtre:N", sort=order, title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("Risk:Q", scale=alt.Scale(domain=[0, 1]), title=tr("chart.risk_axis")),
        color=alt.Color("Karar:N", title=tr("col.decision"), scale=alt.Scale(
            domain=["ALLOW", "MASK", "BLOCK"],
            range=[PALETTE["allow"], PALETTE["mask"], PALETTE["block"]])),
        tooltip=[alt.Tooltip("Filtre:N", title=tr("col.filter")), alt.Tooltip("Karar:N", title=tr("col.decision")),
                 alt.Tooltip("Risk:Q", format=".2f")],
    )
    labels = alt.Chart(frame).mark_text(align="left", dx=5, color=PALETTE["text"], fontSize=11).encode(
        y=alt.Y("Filtre:N", sort=order), x="Risk:Q", text=alt.Text("Risk:Q", format=".2f"))
    thresholds = pd.DataFrame({"x": [config.MASK_THRESHOLD, config.BLOCK_THRESHOLD]})
    rules = alt.Chart(thresholds).mark_rule(strokeDash=[4, 4], color=PALETTE["muted"], opacity=.7).encode(
        x=alt.X("x:Q", scale=alt.Scale(domain=[0, 1])))
    return style_chart((bars + labels + rules).properties(height=height))


def latency_chart(frame: pd.DataFrame):
    order = list(frame["Filtre"])
    height = max(26 * len(frame), 60)
    bars = alt.Chart(frame).mark_bar(size=14, cornerRadiusEnd=2).encode(
        y=alt.Y("Filtre:N", sort=order, title=None, axis=alt.Axis(labelLimit=260)),
        x=alt.X("Süre (ms):Q", title=tr("chart.latency_axis"), scale=alt.Scale(zero=True)),
        color=alt.Color("Katman:N", title=tr("col.layer"), scale=alt.Scale(
            domain=["Input Guard", "Output Guard"], range=[PALETTE["input"], PALETTE["output"]])),
        tooltip=[alt.Tooltip("Filtre:N", title=tr("col.filter")), alt.Tooltip("Katman:N", title=tr("col.layer")),
                 alt.Tooltip("Süre (ms):Q", title=tr("chart.latency_axis"), format=".4f")],
    )
    labels = alt.Chart(frame).mark_text(align="left", dx=5, color=PALETTE["text"], fontSize=11).encode(
        y=alt.Y("Filtre:N", sort=order), x="Süre (ms):Q", text=alt.Text("Süre (ms):Q", format=".3f"))
    return style_chart((bars + labels).properties(height=height))


# ---------------------------------------------------------------------------
# Sonuç ekranı bileşenleri
# ---------------------------------------------------------------------------

def llm_label(analysis) -> str:
    return tr(f"mode.{analysis['llm_mode']}")


def render_flow(analysis) -> None:
    """Kompakt işlem akışı: tek satırlık adım etiketleri."""
    nodes = build_flow(analysis["result"], language(), llm_label(analysis))
    parts = []
    for index, node in enumerate(nodes):
        if node.status in ("allow", "mask", "block"):
            small = node.detail.split("|")[0].strip()
        else:
            small = {"skipped": tr("not_run"), "error": tr("error")}.get(node.status, "")
        small_html = f"<small>{esc(small)}</small>" if small else ""
        parts.append(f'<div class="pill s-{node.status}" title="{esc(node.detail)}">'
                     f'{esc(node.label)} {small_html}</div>')
        if index < len(nodes) - 1:
            parts.append('<span class="sep">&rsaquo;</span>')
    html_block('<div class="flow">' + "".join(parts) + "</div>")


def render_meta(analysis) -> None:
    """Analiz kimliği, model modu ve gerçek API'de model yanıt süresi."""
    chips = [analysis["entry"].analysis_id, llm_label(analysis)]
    if analysis["llm_mode"] == MOCK_MODE:
        chips.append(tr("chip.offline"))
    elif "llm" in analysis["result"].timings_ms:
        chips.append(tr("chip.model_time", ms=f"{analysis['result'].timings_ms['llm']:.0f}"))
    html_block('<div class="meta">' + "".join(f'<span class="chip">{esc(c)}</span>' for c in chips) + "</div>")


def render_summary_cards(result, rows) -> None:
    """Üç temel özet kartı: güvenlik kararı, genel risk puanı, guard süresi."""
    final = result.final_action.value
    risk = overall_risk(rows)
    mask_t, block_t = config.MASK_THRESHOLD, config.BLOCK_THRESHOLD
    times = result.timings_ms
    in_t, out_t = (f"{times[key]:.3f} ms" if key in times else tr("not_run")
                   for key in ("input_guard", "output_guard"))
    stage = tr(f"stage.{result.blocked_stage or 'delivered'}")
    html_block(
        '<div class="cards">'
        f'<div class="card"><div class="label">{esc(tr("card.decision"))}</div>'
        f'<div class="big {final.lower()}">{final}</div><div class="sub">{esc(stage)}</div></div>'
        f'<div class="card"><div class="label">{esc(tr("card.risk"))}</div><div class="big">{risk:.2f}</div>'
        f'<div class="meter-wrap"><div class="meter-track">'
        f'<div class="zone z1" style="width:{mask_t * 100:.0f}%"></div>'
        f'<div class="zone z2" style="width:{(block_t - mask_t) * 100:.0f}%"></div>'
        f'<div class="zone z3" style="width:{(1 - block_t) * 100:.0f}%"></div></div>'
        f'<div class="meter-marker" style="left:{risk * 100:.1f}%"></div></div></div>'
        f'<div class="card"><div class="label">{esc(tr("card.guard_time"))}</div>'
        f'<div class="big">{history.guard_duration_ms(result):.3f} ms</div>'
        f'<div class="sub">Input {esc(in_t)} &nbsp;|&nbsp; Output {esc(out_t)}</div></div>'
        '</div>')


def render_output_comparison(analysis) -> None:
    """Ham model çıktısı ve güvenli nihai çıktı yan yana."""
    result = analysis["result"]
    raw = raw_output_for_display(result, analysis["llm_mode"])
    if raw is not None:
        raw_html = f'<div class="textbox">{esc(raw)}</div>'
    else:
        message = tr("raw.mock_only" if result.llm_called else "raw.blocked")
        raw_html = f'<div class="textbox muted">{esc(message)}</div>'
    raw_badge = tr("raw.synthetic" if analysis["llm_mode"] == MOCK_MODE else "raw.hidden")
    final_text = translate_message(result.final_text, language())
    html_block(
        '<div class="io">'
        f'<div class="card"><div class="head"><div class="label">{esc(tr("raw.title"))}</div>'
        f'<span class="badge b-skip">{esc(raw_badge)}</span></div>{raw_html}</div>'
        f'<div class="card"><div class="head"><div class="label">{esc(tr("final.title"))}</div>'
        f'{badge(result.final_action.value)}</div><div class="textbox">{esc(final_text)}</div></div>'
        '</div>')


def filter_table(stage_rows, all_filters=()) -> str:
    """Bir guard'ın filtrelerini tek tabloda gösterir (çalıştırılmayanlar ayrı işaretlenir)."""
    body = []
    for row in stage_rows:
        if row.executed:
            reasons = "<br>".join(esc(translate_reason(r, language())) for r in row.reasons) or "-"
            body.append(
                f'<tr><td>{esc(filter_label(row.name, language()))}</td><td>{badge(row.action.value)}</td>'
                f'<td class="num"><span class="rbar"><i class="{row.action.value.lower()}" '
                f'style="width:{row.risk * 100:.0f}%"></i></span>{row.risk:.2f}</td>'
                f'<td class="num">{row.duration_ms:.3f} ms</td><td>{reasons}</td></tr>')
        else:
            note = row.note
            for flt in all_filters:          # nottaki dahili adı görünen adla değiştir
                note = note.replace(flt.name, filter_label(flt.name, language()))
            body.append(
                f'<tr class="dim"><td>{esc(filter_label(row.name, language()))}</td>'
                f'<td><span class="badge b-skip">{esc(tr("badge.not_run"))}</span></td>'
                f'<td class="num">-</td><td class="num">-</td><td>{esc(note)}</td></tr>')
    heads = "".join(f"<th>{esc(tr(k))}</th>"
                    for k in ("col.filter", "col.decision", "col.risk", "col.duration", "col.reason"))
    return f'<div class="scroll"><table class="ftable"><tr>{heads}</tr>{"".join(body)}</table></div>'


def render_guard_panel(title, guard_result, rows, filters, sent_text=None) -> None:
    """Açılır (varsayılan kapalı) guard detay paneli."""
    with st.expander(title):
        if guard_result is not None:
            html_block(f'<div class="kv">{badge(guard_result.action.value)} &nbsp; Risk: '
                       f'<b>{guard_result.risk_score:.2f}</b> &nbsp;|&nbsp; {esc(tr("panel.duration"))}: '
                       f'<b>{guard_result.total_duration_ms:.3f} ms</b></div>')
        if sent_text is not None:
            box = (f'<div class="textbox">{esc(sent_text)}</div>' if sent_text
                   else f'<div class="textbox muted">{esc(tr("sent.none"))}</div>')
            html_block(f'<div class="label">{esc(tr("sent.title"))}</div>{box}')
        html_block(filter_table(rows, filters))


def render_results(analysis) -> None:
    result = analysis["result"]
    rows = build_filter_rows(analysis["pipeline"], result, language())   # notlar etkin dilde üretilir
    render_meta(analysis)
    render_flow(analysis)
    if result.error_code:
        st.error(tr(f"llm_error.{result.error_code}"))
    render_summary_cards(result, rows)
    render_output_comparison(analysis)

    sent = None
    if result.input_result is not None:
        sent = result.input_result.final_text if result.input_result.action != Action.BLOCK else ""
    pipeline = analysis["pipeline"]
    render_guard_panel(tr("panel.input"), result.input_result, [r for r in rows if r.stage == STAGE_INPUT],
                       pipeline.input_guard.filters, sent)
    render_guard_panel(tr("panel.output"), result.output_result, [r for r in rows if r.stage == STAGE_OUTPUT],
                       pipeline.output_guard.filters)

    with st.expander(tr("panel.charts")):
        ran = executed_rows(rows)
        left, right = st.columns(2, gap="large")
        with left:
            html_block(f'<div class="label">{esc(tr("chart.risk_caption"))}</div>')
            if ran:
                show_chart(risk_chart(chart_frame(ran)))
        with right:
            html_block(f'<div class="label">{esc(tr("chart.latency_caption"))}</div>')
            if ran:
                show_chart(latency_chart(chart_frame(ran)))
        skipped = len(rows) - len(ran)
        if skipped:
            st.caption(tr("chart.skipped", ran=len(ran), skipped=skipped))

    with st.expander(tr("panel.explain")):
        lines = build_explanation(rows, result, language(), llm_label(analysis))
        items = "".join(f"<li>{esc(line)}</li>" for line in lines)
        note = tr("tox_note.model" if analysis["tox_mode"] == TOX_MODEL else "tox_note.rules")
        html_block(f'<ol class="explain">{items}</ol><div class="kv">{esc(note)}</div>')

    with st.expander(tr("download.title")):
        entry = analysis["entry"]
        downloads(f"analysis-{entry.analysis_id}",
                  reporting.to_json(reporting.analysis_report(entry, result, analysis["rows"])),
                  reporting.to_csv(reporting.analysis_rows(analysis["rows"])))


def render_welcome() -> None:
    """Analiz yapılmadan önceki sade karşılama alanı ve hızlı test seçenekleri."""
    html_block(f'<div class="welcome"><h1>AI Output Safety Playground</h1><p>{esc(tr("welcome.text"))}</p></div>'
               f'<div class="quick-title">{esc(tr("welcome.quick"))}</div>')
    columns = st.columns(3, gap="small")
    for index, preset_id in enumerate(QUICK_TESTS):
        preset = PRESETS_BY_ID[preset_id]
        description = PRESETS_EN[preset_id][1] if language() == "en" else preset.description
        with columns[index % 3]:
            st.button(preset_title(preset.title), key=f"quick_{preset_id}", on_click=on_quick_test,
                      args=(preset_id,), help=description, **stretch_kwargs(st.button))


def render() -> None:
    render_sidebar()
    if st.session_state.analysis is None:
        render_welcome()
    else:
        render_results(st.session_state.analysis)
