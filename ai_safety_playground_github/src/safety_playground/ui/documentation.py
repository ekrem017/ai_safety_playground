"""Documentation sayfası: content/ altındaki Markdown dosyasını başlıklara bölerek gösterir."""

from pathlib import Path
from string import Template
from typing import List, Tuple

import streamlit as st

from safety_playground import __version__, config
from safety_playground.filters.toxicity_training_data import TRAINING_DATA
from safety_playground.evaluation.dataset import load_dataset
from safety_playground.ui.common import language

CONTENT = Path(__file__).parent / "content"


def load_sections(lang: str) -> List[Tuple[str, str]]:
    """(başlık, metin) listesi. Eşikler ve sayılar koddan alınır; belge ile kod ayrışmaz."""
    text = Template((CONTENT / f"documentation_{lang}.md").read_text(encoding="utf-8")).substitute(
        version=__version__, mask=f"{config.MASK_THRESHOLD:.1f}", block=f"{config.BLOCK_THRESHOLD:.1f}",
        mask_text=config.MASK_TEXT, training=len(TRAINING_DATA), dataset=len(load_dataset()))
    sections = []
    for part in text.split("\n## ")[1:]:
        title, _, body = part.partition("\n")
        sections.append((title.strip(), body.strip()))
    return sections


def render() -> None:
    for index, (title, body) in enumerate(load_sections(language())):
        with st.expander(title, expanded=index == 0):
            st.markdown(body)
    st.caption(f"v{__version__}")
