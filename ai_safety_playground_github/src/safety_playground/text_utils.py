"""Filtrelerin ortak kullandığı metin yardımcıları.

Önemli fikir: `fold()` metni küçük harfe ve ASCII'ye yakın hale getirir
(ç→c, ğ→g, ı→i, İ→i ...). Böylece "TALİMATLARI" ile "talimatlari" aynı kabul edilir.
Her karakter tek karaktere dönüştüğü için metnin UZUNLUĞU DEĞİŞMEZ; bu sayede
katlanmış metinde bulunan konumları orijinal metinde maskelemek için kullanabiliriz.
"""

import re
import unicodedata
from functools import lru_cache
from typing import List, Tuple

# Türkçe karakterlerin bire bir dönüşümü (uzunluk korunur).
_TR_TABLE = str.maketrans(
    {
        "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
        "Ç": "c", "Ğ": "g", "İ": "i", "I": "i", "Ö": "o", "Ş": "s", "Ü": "u",
        "’": "'", "‘": "'", "“": '"', "”": '"',
    }
)

# Latin harflerine görsel olarak benzeyen Kiril ve Yunan harfleri (filtre atlatmada kullanılır).
_HOMOGLYPHS = dict(zip("аеорсухіјѕԁһкмтвн" "αορνιε", "aeopcyxijsdhkmtbh" "aopvie"))

# Görünmeyen karakterler: sıfır genişlikli boşluk, yumuşak tire, yön işaretleri, BOM.
_INVISIBLE_RE = re.compile("[\u00ad\u200b\u200c\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
# Sıfır genişlikli birleştirici yalnızca harf/rakam arasında silinir; birleşik simgeler bozulmaz.
_JOINER_RE = re.compile("(?<=[^\\W_])\u200d(?=[^\\W_])")

Span = Tuple[int, int]


def canonicalize(text: str) -> str:
    """Görünümü değiştirmeden Unicode biçimini tekilleştirir.

    Ayrık yazılmış harfleri birleştirir (g + breve -> ğ) ve görünmeyen karakterleri siler.
    Filtrelerden ÖNCE uygulanır; bu nedenle metnin uzunluğu değişebilir.
    """
    if text.isascii():
        return text
    text = _INVISIBLE_RE.sub("", text)
    text = _JOINER_RE.sub("", text)
    return unicodedata.normalize("NFC", text)


@lru_cache(maxsize=4096)
def _simplify_char(char: str) -> str:
    """Tek karakteri uzunluğu koruyarak sadeleştirir (tam genişlikli rakam, farklı boşluk, tire)."""
    if char != "\n" and unicodedata.category(char) == "Zs":
        return " "
    if unicodedata.category(char) == "Pd" or char == "\u2212":
        return "-"
    if unicodedata.category(char) == "Nd":
        return str(unicodedata.digit(char))
    compatible = unicodedata.normalize("NFKC", char)
    return compatible if len(compatible) == 1 else char


@lru_cache(maxsize=4096)
def _fold_char(char: str) -> str:
    char = _simplify_char(char).translate(_TR_TABLE)
    lowered = char.lower()
    char = lowered if len(lowered) == 1 else char
    char = _HOMOGLYPHS.get(char, char)
    # Aksanlı Latin harfleri: é -> e, â -> a
    parts = unicodedata.normalize("NFKD", char)
    if len(parts) > 1 and parts[0].isascii() and all(unicodedata.combining(p) for p in parts[1:]):
        return parts[0]
    return char


def simplify(text: str) -> str:
    """Rakam, boşluk ve tire çeşitlerini ASCII karşılığına çevirir (uzunluk aynı kalır)."""
    return text if text.isascii() else "".join(map(_simplify_char, text))


def fold(text: str) -> str:
    """Metni küçük harfe çevirir, Türkçe ve benzer görünümlü karakterleri sadeleştirir.

    Uzunluk aynı kalır; bulunan konumlar orijinal metinde maskeleme için kullanılabilir.
    """
    return text.lower() if text.isascii() else "".join(map(_fold_char, text))


def split_sentences(text: str) -> List[Span]:
    """Metni cümlelere böler ve her cümlenin (başlangıç, bitiş) konumunu döndürür."""
    spans = []
    start = 0
    for m in re.finditer(r"[.!?\n]+", text):
        if m.end() > start:
            spans.append((start, m.end()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans or [(0, len(text))]


def sentence_of(position: int, sentences: List[Span]) -> Span:
    """Verilen konumun hangi cümlede olduğunu bulur."""
    for start, end in sentences:
        if start <= position < end:
            return start, end
    return sentences[-1]


def merge_spans(spans: List[Span]) -> List[Span]:
    """Üst üste binen veya bitişik aralıkları birleştirir."""
    merged: List[Span] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def mask_spans(text: str, spans: List[Span], replacement: str) -> str:
    """Verilen aralıkların hepsini `replacement` ile değiştirir."""
    result = text
    # Sondan başa doğru değiştir ki önceki konumlar kaymasın.
    for start, end in reversed(merge_spans(spans)):
        result = result[:start] + replacement + result[end:]
    return result
