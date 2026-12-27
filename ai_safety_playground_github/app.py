"""AI Output Safety Playground: Streamlit giriş noktası.

Çalıştırma:
    streamlit run app.py

Bu dosya yalnızca kabuktur: renk paleti, sayfa kaydı, gezinme ve dil seçimi. Sayfalar
src/safety_playground/ui altında, güvenlik motoru src/safety_playground altındadır.
Hiçbir girdi veya çıktı loglanmaz ya da dosyaya yazılmaz.

Yeni sayfa eklemek için: ui/ altında `render()` sağlayan bir modül yazıp PAGES sözlüğüne ekleyin.
"""

import os
import sys

# Paket kurulmadan çalışsın diye src/ klasörünü import yoluna ekle.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import streamlit as st

from safety_playground.i18n import DEFAULT_LANGUAGE, LANGUAGES
from safety_playground.ui import common, documentation
from safety_playground.ui.benchmark import render as render_benchmark
from safety_playground.ui.evaluation import render as render_evaluation
from safety_playground.ui.history import render as render_history
from safety_playground.ui.playground import init_state as init_playground_state
from safety_playground.ui.playground import render as render_playground

APP_TITLE = "AI Output Safety Playground"

# Renkler: koyu lacivert, antrasit ve pastel tonlar (neon yok)
PALETTE = {
    "navy": "#0B1830", "anthracite": "#1A212D", "card": "#111E35", "border": "#27374F",
    "text": "#DCE3EE", "muted": "#8C99AE", "accent": "#A9C1E8",
    "allow": "#9CCFB0", "mask": "#E9D29A", "block": "#E5A3A8",
    "input": "#A9C1E8", "output": "#BDB6E3", "done": "#9FB4CF",
}

PAGES = {
    "Playground": render_playground,
    "Evaluation": render_evaluation,
    "Benchmark": render_benchmark,
    "History": render_history,
    "Documentation": documentation.render,
}
DEFAULT_PAGE = "Playground"


def init_state() -> None:
    st.session_state.setdefault("page", DEFAULT_PAGE)
    st.session_state.setdefault("current_page", DEFAULT_PAGE)
    st.session_state.setdefault("lang", DEFAULT_LANGUAGE)
    st.session_state.setdefault("current_lang", DEFAULT_LANGUAGE)
    init_playground_state()


def keep_selection(widget_key: str, memory_key: str) -> None:
    """Etkin seçeneğe yeniden tıklanınca seçim boşalmasın; son değer korunur."""
    if st.session_state[widget_key] is None:
        st.session_state[widget_key] = st.session_state[memory_key]
    st.session_state[memory_key] = st.session_state[widget_key]


def render_navigation() -> str:
    keep_selection("page", "current_page")
    st.segmented_control(common.tr("nav"), list(PAGES), key="page", label_visibility="collapsed")
    return st.session_state.current_page


def render_sidebar_header() -> None:
    with st.sidebar:
        common.html_block(f'<div class="brand">{APP_TITLE}</div>'
                          f'<div class="brand-sub">{common.esc(common.tr("brand.sub"))}</div>')
        st.segmented_control(common.tr("language"), list(LANGUAGES), key="lang",
                             format_func=LANGUAGES.get, label_visibility="collapsed")


st.set_page_config(page_title=APP_TITLE, layout="wide", initial_sidebar_state="expanded")
common.configure(PALETTE)
common.inject_css()
init_state()
keep_selection("lang", "current_lang")
render_sidebar_header()
PAGES[render_navigation()]()
