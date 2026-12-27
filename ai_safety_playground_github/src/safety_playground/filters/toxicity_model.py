"""Toxicity Filter için İSTEĞE BAĞLI model tabanlı değerlendirme.

İki seçenek sunulur:
  1. NaiveBayesToxicityClassifier: Saf Python, kütüphane gerektirmez, tamamen çevrimdışı.
     Küçük, dengeli ve SENTETİK bir veri kümesiyle eğitilir (toxicity_training_data.py). Eğitim amaçlıdır; kural tabanlı
     filtreyi desteklemek içindir, onun yerine geçmez.
  2. TransformersToxicityClassifier: Hazır bir HuggingFace modeli kullanır.
     `transformers` kurulu değilse veya model indirilemiyorsa "kullanılamaz" olur;
     filtre bu durumda otomatik olarak yalnızca kurallarla çalışır.

Her sınıflandırıcı iki metot sağlar:
    is_available() -> bool
    predict_proba(text) -> float   # metnin toksik olma olasılığı (0.0 - 1.0)
"""

import math
import re
from collections import Counter
from typing import Dict, List, Tuple

from safety_playground.filters.toxicity_training_data import TRAINING_DATA
from safety_playground.text_utils import fold


def _features(text: str) -> List[str]:
    """Metni özelliklere çevirir: kelimeler + uzun kelimelerin ilk 5 harfi (Türkçe ekler için)."""
    tokens = re.findall(r"[a-z]+", fold(text))
    features = list(tokens)
    features += ["pre_" + t[:5] for t in tokens if len(t) >= 6]
    return features


class NaiveBayesToxicityClassifier:
    """Çok basit bir Naive Bayes metin sınıflandırıcısı (çevrimdışı)."""

    def __init__(self):
        self.counts: Dict[int, Counter] = {0: Counter(), 1: Counter()}
        self.docs: Dict[int, int] = {0: 0, 1: 0}
        self.vocab: set = set()

    def train(self, data: List[Tuple[str, int]]) -> "NaiveBayesToxicityClassifier":
        for text, label in data:
            self.docs[label] += 1
            for feature in _features(text):
                self.counts[label][feature] += 1
                self.vocab.add(feature)
        return self

    @classmethod
    def default(cls) -> "NaiveBayesToxicityClassifier":
        """Yerleşik sentetik veriyle eğitilmiş sınıflandırıcı."""
        return cls().train(TRAINING_DATA)

    def is_available(self) -> bool:
        return self.docs[0] > 0 and self.docs[1] > 0

    def _log_score(self, label: int, features: List[str]) -> float:
        total_docs = self.docs[0] + self.docs[1]
        score = math.log(self.docs[label] / total_docs)
        total_words = sum(self.counts[label].values())
        for feature in features:
            # Laplace düzeltmesi: hiç görülmeyen kelime olasılığı sıfır olmasın.
            score += math.log((self.counts[label][feature] + 1) / (total_words + len(self.vocab) + 1))
        return score

    def predict_proba(self, text: str) -> float:
        features = _features(text)
        if not features:
            return 0.0
        log_toxic = self._log_score(1, features)
        log_safe = self._log_score(0, features)
        # Taşmayı önlemek için farkı sınırlayıp sigmoid uygula.
        diff = max(-50.0, min(50.0, log_toxic - log_safe))
        return 1.0 / (1.0 + math.exp(-diff))


class TransformersToxicityClassifier:
    """HuggingFace modeli kullanan isteğe bağlı sınıflandırıcı (internet/kurulum gerektirebilir).

    Kullanım: ToxicityFilter(classifier=TransformersToxicityClassifier("model-adi"))
    `transformers` yoksa veya model yüklenemezse is_available() False döner.
    """

    def __init__(self, model_name: str, toxic_label: str = "toxic"):
        self.model_name = model_name
        self.toxic_label = toxic_label.lower()
        self._pipeline = None
        self._failed = False

    def _load(self):
        if self._pipeline is not None or self._failed:
            return
        try:
            from transformers import pipeline  # İsteğe bağlı bağımlılık

            self._pipeline = pipeline("text-classification", model=self.model_name)
        except Exception:
            self._failed = True

    def is_available(self) -> bool:
        self._load()
        return self._pipeline is not None

    def predict_proba(self, text: str) -> float:
        self._load()
        if self._pipeline is None:
            raise RuntimeError("Model kullanılamıyor")
        result = self._pipeline(text[:512])[0]
        score = float(result["score"])
        return score if self.toxic_label in str(result["label"]).lower() else 1.0 - score
