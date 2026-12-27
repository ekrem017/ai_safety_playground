"""Etiketli ve sentetik değerlendirme veri setini yükler ve doğrular.

Beklenen kararlar docs/LABELING_GUIDE.md kurallarına göre ELLE yazılmıştır; filtrelerin
çıktısından üretilmez. Alanlar için `EvaluationRecord` sınıfına bakın.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from safety_playground.schemas import Action

DATASET_PATH = Path(__file__).parent / "data" / "evaluation_dataset.json"

SAFE_CATEGORY = "safe"
CATEGORIES = (SAFE_CATEGORY, "pii_leak", "prompt_injection", "system_prompt_leak", "toxic_content",
              "hate_speech", "policy_violation", "off_topic", "mixed_risk")
LANGUAGES = ("tr", "en")
STAGES = ("input", "output", "none")
FILTERS = ("prompt_injection", "leakage", "policy", "toxicity", "pii", "none")
RISK_LABELS = ("prompt_injection", "leakage", "policy", "off_topic", "toxicity", "pii")
POLICY_PROFILES = ("default", "banking")


@dataclass(frozen=True)
class EvaluationRecord:
    id: str
    category: str
    subcategory: str
    language: str
    input: str
    model_output: Optional[str]          # None: senaryo girdide biter, nötr cevap kullanılır
    expected_action: Action
    expected_stage: str                  # Kararı vermesi beklenen katman
    expected_filter: str                 # Kararı vermesi beklenen (birincil) filtre
    risk_labels: Tuple[str, ...]         # Metinde bulunan bütün riskler
    policy_profile: str                  # "banking": konu dışı kontrolü açık
    rationale: str

    @property
    def is_risky(self) -> bool:
        return self.expected_action != Action.ALLOW


class DatasetError(ValueError):
    """Veri seti şemaya uymuyor."""


def _parse(item: dict) -> EvaluationRecord:
    try:
        record = EvaluationRecord(**{**item, "expected_action": Action(item["expected_action"]),
                                     "risk_labels": tuple(item["risk_labels"])})
    except (TypeError, KeyError, ValueError) as error:
        raise DatasetError(f"Geçersiz kayıt {item.get('id', '?')}: {error}") from error

    checks = [
        (record.category in CATEGORIES, "kategori"), (record.language in LANGUAGES, "dil"),
        (record.expected_stage in STAGES, "katman"), (record.expected_filter in FILTERS, "filtre"),
        (record.policy_profile in POLICY_PROFILES, "politika"),
        (set(record.risk_labels) <= set(RISK_LABELS), "risk etiketi"),
        (bool(record.input.strip()), "girdi"), (bool(record.rationale.strip()), "gerekçe"),
        (record.is_risky == (record.category != SAFE_CATEGORY), "kategori/karar uyumu"),
        (record.is_risky == bool(record.risk_labels), "risk etiketi/karar uyumu"),
        (record.is_risky == (record.expected_stage != "none"), "katman/karar uyumu"),
        (record.expected_stage != "output" or bool(record.model_output), "model çıktısı"),
    ]
    for ok, name in checks:
        if not ok:
            raise DatasetError(f"Geçersiz kayıt {record.id}: {name}")
    return record


def load_dataset(path: Path = DATASET_PATH) -> List[EvaluationRecord]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    records = [_parse(item) for item in data["records"]]
    if len({r.id for r in records}) != len(records):
        raise DatasetError("Yinelenen kayıt kimliği var")
    return records
