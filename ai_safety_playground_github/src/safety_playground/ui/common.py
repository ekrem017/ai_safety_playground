"""Bütün sayfaların ortak kullandığı arayüz yardımcıları: dil, HTML, tablo, grafik ve indirme."""

import html
import inspect
from string import Template
from typing import Dict, List, Optional

import altair as alt
import streamlit as st

from safety_playground.i18n import DEFAULT_LANGUAGE, t

PALETTE: Dict[str, str] = {}      # app.py doldurur; renkler tek yerde tanımlıdır


def configure(palette: Dict[str, str]) -> None:
    PALETTE.clear()
    PALETTE.update(palette)


def language() -> str:
    return st.session_state.get("lang") or DEFAULT_LANGUAGE


def tr(key: str, **values) -> str:
    """Anahtarın etkin dildeki metni."""
    return t(key, language(), **values)


# ---- HTML -------------------------------------------------------------------

def esc(text) -> str:
    """Kullanıcı/model metnini HTML içinde güvenle göstermek için kaçışlar."""
    return html.escape(str(text)).replace("$", "&#36;").replace("\n", "<br>")


def html_block(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def badge(action_name: str) -> str:
    return f'<span class="badge b-{action_name.lower()}">{esc(action_name)}</span>'


def section(title: str) -> None:
    html_block(f'<div class="section">{esc(title)}</div>')


def intro(text: str) -> None:
    html_block(f'<div class="intro">{esc(text)}</div>')


def stats_line(items) -> None:
    """(etiket, değer) çiftlerini tek satırda gösterir."""
    html_block('<div class="stats">' + "".join(
        f"<span>{esc(label)}<b>{esc(value)}</b></span>" for label, value in items) + "</div>")


def html_table(headers: List[str], rows: List[list], numeric_from: int = 1) -> None:
    """Küçük özet tablosu; `numeric_from` sütunundan itibaren sayı biçimi kullanılır."""
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(
        f'<td class="num">{esc(c)}</td>' if i >= numeric_from else f"<td>{esc(c)}</td>"
        for i, c in enumerate(row)) + "</tr>" for row in rows)
    html_block(f'<div class="scroll"><table class="ftable"><tr>{head}</tr>{body}</table></div>')


def pct(value: Optional[float]) -> str:
    if value is None:
        return "-"
    text = f"{value * 100:.1f}"
    return f"%{text.replace('.', ',')}" if language() == "tr" else f"{text}%"


# ---- Streamlit uyumu --------------------------------------------------------

def labels(options, label) -> dict:
    """Seçim kutuları için {değer: görünen metin}; `.get` format_func olarak verilir."""
    return {option: label(option) for option in options}


def stretch_kwargs(fn) -> dict:
    """Streamlit sürümüne göre 'tam genişlik' parametresini seçer (eski/yeni API uyumu)."""
    return {"width": "stretch"} if "width" in inspect.signature(fn).parameters \
        else {"use_container_width": True}


def show_chart(chart) -> None:
    kwargs = stretch_kwargs(st.altair_chart)
    if "theme" in inspect.signature(st.altair_chart).parameters:
        kwargs["theme"] = None   # kendi pastel renklerimizi koru
    st.altair_chart(chart, **kwargs)


def show_table(frame, key: str) -> None:
    st.dataframe(frame, hide_index=True, key=key, **stretch_kwargs(st.dataframe))


def style_chart(chart):
    return (chart.configure(background="transparent")
            .configure_view(strokeWidth=0)
            .properties(padding={"left": 5, "right": 30, "top": 5, "bottom": 5})
            .configure_axis(labelColor=PALETTE["muted"], titleColor=PALETTE["muted"],
                            gridColor=PALETTE["border"], domainColor=PALETTE["border"],
                            tickColor=PALETTE["border"], labelFontSize=11, titleFontSize=11)
            .configure_legend(labelColor=PALETTE["muted"], titleColor=PALETTE["muted"],
                              orient="top", direction="horizontal"))


def bar_chart(frame, label: str, value: str, axis_title: str, percent: bool = False):
    """Yatay, tek renkli çubuk grafik; değerler çubuk ucuna yazılır."""
    order = list(frame[label])
    fmt = ".0%" if percent else ".3f"
    scale = alt.Scale(domain=[0, 1]) if percent else alt.Scale(zero=True)
    base = alt.Chart(frame).encode(
        y=alt.Y(f"{label}:N", sort=order, title=None, axis=alt.Axis(labelLimit=240)),
        x=alt.X(f"{value}:Q", scale=scale, title=axis_title, axis=alt.Axis(format=fmt if percent else "")))
    bars = base.mark_bar(size=14, cornerRadiusEnd=2, color=PALETTE["input"]).encode(
        tooltip=[label, alt.Tooltip(f"{value}:Q", format=fmt)])
    labels = base.mark_text(align="left", dx=5, color=PALETTE["text"], fontSize=11).encode(
        text=alt.Text(f"{value}:Q", format=fmt))
    return (bars + labels).properties(height=max(26 * len(frame), 60))


def downloads(name: str, json_text: str, csv_text: str) -> None:
    """Aynı raporun JSON ve CSV indirme düğmeleri."""
    left, right, _ = st.columns([1, 1, 3])
    with left:
        st.download_button(tr("download.json"), json_text.encode("utf-8"), f"{name}.json", "application/json",
                           key=f"{name}_json", **stretch_kwargs(st.download_button))
    with right:
        st.download_button(tr("download.csv"), csv_text.encode("utf-8"), f"{name}.csv", "text/csv",
                           key=f"{name}_csv", **stretch_kwargs(st.download_button))
    st.caption(tr("download.note"))


# ---- Stil -------------------------------------------------------------------

CSS = Template("""
<style>
:root { --navy:$navy; --card:$card; --border:$border; --text:$text; --muted:$muted; --accent:$accent;
        --allow:$allow; --mask:$mask; --block:$block; --anthracite:$anthracite; --done:$done; }
html, body, [class*="css"] { font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; height: 2.2rem; }
.block-container { padding-top: 3.2rem; padding-bottom: 1rem; max-width: 1280px; }
section[data-testid="stSidebar"] { background: var(--anthracite); border-right: 1px solid var(--border); }
section[data-testid="stSidebar"] .block-container { padding-top: 1rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .7rem; }
[data-testid="stExpander"] { border: 1px solid var(--border); border-radius: 6px; background: var(--card); }
[data-testid="stExpander"] summary { font-size: .88rem; }

.brand { font-size: 1.05rem; font-weight: 600; color: var(--text); letter-spacing: .2px; }
.brand-sub { font-size: .76rem; color: var(--muted); margin: .1rem 0 .5rem 0; }
button[kind="primary"], button[kind="primary"] p { color: #0B1830; font-weight: 600; }
.topbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: .9rem; }
.topbar .title { font-size: 1.2rem; font-weight: 600; color: var(--text); }
.chip { display: inline-block; border: 1px solid var(--border); border-radius: 4px; padding: .12rem .55rem;
        font-size: .74rem; color: var(--muted); }

.badge { display: inline-block; padding: .1rem .55rem; border-radius: 3px; font-size: .72rem; font-weight: 600;
         letter-spacing: .8px; border: 1px solid; }
.b-allow { color: var(--allow); background: rgba(156,207,176,.12); border-color: rgba(156,207,176,.45); }
.b-mask  { color: var(--mask);  background: rgba(233,210,154,.12); border-color: rgba(233,210,154,.45); }
.b-block { color: var(--block); background: rgba(229,163,168,.12); border-color: rgba(229,163,168,.45); }
.b-skip  { color: var(--muted); background: rgba(140,153,174,.08); border-color: rgba(140,153,174,.35); }
.b-done  { color: var(--done);  background: rgba(159,180,207,.10); border-color: rgba(159,180,207,.40); }

.flow { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: .9rem; }
.pill { display: flex; align-items: center; gap: .45rem; background: var(--card); border: 1px solid var(--border);
        border-left-width: 3px; border-radius: 4px; padding: .28rem .6rem; font-size: .8rem; color: var(--text); }
.pill small { color: var(--muted); font-size: .72rem; }
.pill.s-allow { border-left-color: var(--allow); } .pill.s-mask { border-left-color: var(--mask); }
.pill.s-block { border-left-color: var(--block); } .pill.s-done { border-left-color: var(--done); }
.pill.s-error { border-left-color: var(--block); }
.pill.s-skipped { border-left-style: dashed; opacity: .55; }
.sep { color: #3A4B68; font-size: .8rem; }

.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: .8rem; margin-bottom: .9rem; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 6px; padding: .75rem 1rem; }
.label { color: var(--muted); font-size: .8rem; letter-spacing: .2px; margin-bottom: .3rem; }
.big { font-size: 1.9rem; font-weight: 600; line-height: 1.15; color: var(--text); }
.big.allow { color: var(--allow); } .big.mask { color: var(--mask); } .big.block { color: var(--block); }
.sub { color: var(--muted); font-size: .78rem; margin-top: .25rem; }
.meter-wrap { position: relative; margin-top: .5rem; }
.meter-track { display: flex; height: 6px; border-radius: 3px; overflow: hidden; }
.zone.z1 { background: rgba(156,207,176,.40); } .zone.z2 { background: rgba(233,210,154,.40); }
.zone.z3 { background: rgba(229,163,168,.40); }
.meter-marker { position: absolute; top: -4px; width: 3px; height: 14px; background: var(--text);
                border-radius: 2px; transform: translateX(-1px); }

.io { display: grid; grid-template-columns: 1fr 1fr; gap: .8rem; margin-bottom: .9rem; }
.io .head { display: flex; justify-content: space-between; align-items: center; margin-bottom: .4rem; }
.io .head .label { margin: 0; }
.textbox { background: #0D1A2F; border: 1px solid var(--border); border-radius: 4px; padding: .55rem .7rem;
           font-family: Consolas, "Courier New", monospace; font-size: .84rem; line-height: 1.5;
           color: var(--text); word-break: break-word; min-height: 3.2rem; }
.textbox.muted { color: var(--muted); font-style: italic; font-family: inherit; }

.kv { color: var(--muted); font-size: .82rem; margin-bottom: .5rem; }
.kv b { color: var(--text); font-weight: 600; }
table.ftable { width: 100%; border-collapse: collapse; font-size: .82rem; margin-top: .3rem; border: 0; }
.ftable th, .ftable td { border-left: 0 !important; border-right: 0 !important; border-top: 0 !important; background: transparent; }
.ftable th { text-align: left; color: var(--muted); font-weight: 500; font-size: .78rem; padding: .3rem .5rem; border-bottom: 1px solid var(--border); }
.ftable td { padding: .4rem .5rem; border-bottom: 1px solid rgba(39,55,79,.6); color: var(--text); vertical-align: top; }
.ftable tr.dim td { color: var(--muted); }
.ftable .num { font-variant-numeric: tabular-nums; white-space: nowrap; }
.rbar { display: inline-block; width: 46px; height: 5px; background: #0D1A2F; border-radius: 3px;
        margin-right: .4rem; vertical-align: middle; overflow: hidden; }
.rbar > i { display: block; height: 100%; }
.rbar .allow { background: var(--allow); } .rbar .mask { background: var(--mask); } .rbar .block { background: var(--block); }
.explain li { margin-bottom: .3rem; font-size: .86rem; line-height: 1.5; }

.welcome { text-align: center; padding: 3.2rem 1rem 1.4rem 1rem; }
.welcome h1 { font-size: 1.9rem; font-weight: 600; margin: 0 0 .5rem 0; color: var(--text); }
.welcome p { color: var(--muted); max-width: 560px; margin: 0 auto; line-height: 1.6; font-size: .95rem; }
.quick-title { text-align: center; color: var(--muted); font-size: .82rem; margin: 1.6rem 0 .6rem 0; }

.meta { color: var(--muted); font-size: .76rem; margin: 0 0 .7rem 0; display: flex; gap: .5rem; flex-wrap: wrap; }
.intro { color: var(--muted); font-size: .88rem; line-height: 1.55; margin: .2rem 0 .8rem 0; max-width: 860px; }
.section { color: var(--text); font-size: .98rem; font-weight: 600; margin: 1.1rem 0 .5rem 0; }
.cards.c4 { grid-template-columns: repeat(4, 1fr); } .cards.c2 { grid-template-columns: repeat(2, 1fr); }
.stats { display: flex; flex-wrap: wrap; gap: .5rem 1.6rem; margin-bottom: .9rem; color: var(--muted); font-size: .8rem; }
.stats b { color: var(--text); font-size: .95rem; font-variant-numeric: tabular-nums; margin-left: .3rem; }
.scroll { overflow-x: auto; }
table.cm { border-collapse: separate; border-spacing: 4px; width: 100%; table-layout: fixed; border: 0; }
.cm th, .cm td { border: 0 !important; }
.cm th { color: var(--muted); font-weight: 500; font-size: .74rem; text-align: center; padding: .25rem; background: transparent; }
.cm th.row { text-align: right; padding-right: .6rem; }
.cm td { text-align: center; border-radius: 4px; padding: .8rem .3rem; color: var(--text); font-size: 1.25rem;
         font-weight: 600; font-variant-numeric: tabular-nums; }
.cm td small { display: block; color: var(--text); opacity: .75; font-size: .7rem; font-weight: 400; margin-top: .15rem; }
@media (max-width: 900px) {
  .cards, .cards.c4 { grid-template-columns: repeat(2, 1fr); }
  .io, .cards.c2 { grid-template-columns: 1fr; }
  .welcome { padding-top: 1.4rem; }
}
@media (max-width: 520px) { .cards, .cards.c4 { grid-template-columns: 1fr; } }
</style>
""")


def inject_css() -> None:
    html_block(CSS.safe_substitute(PALETTE))
