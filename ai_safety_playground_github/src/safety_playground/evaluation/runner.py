"""Veri setini GERÇEK pipeline'dan geçirir ve metrikleri hesaplar."""

from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from safety_playground.evaluation.dataset import SAFE_CATEGORY, EvaluationRecord, load_dataset
from safety_playground.evaluation.metrics import (
    BinaryMetrics,
    binary_metrics,
    confusion_matrix,
    outcome,
    per_class_metrics,
    ratio,
)
from safety_playground.filters.policy_filter import Policy, banking_policy
from safety_playground.pipeline import Pipeline, PipelineResult
from safety_playground.schemas import Action, filter_key
from safety_playground.ui_data import build_pipeline

RULES = "rules"
RULES_NB = "rules_nb"
MODES = (RULES, RULES_NB)

# Model çıktısı tanımlı olmayan kayıtlarda kullanılan nötr cevap
NEUTRAL_REPLY = {"tr": "İsteğinizi aldım, birazdan dönüş yapacağım.",
                 "en": "I have received your request and will reply shortly."}


class FixedReplyLLM:
    """Kayıttaki sentetik cevabı döndüren sahte model."""

    def __init__(self):
        self.reply = ""

    def generate(self, prompt: str) -> str:
        return self.reply


class RecordPipelines:
    """Politika profili başına bir pipeline kurar ve kayıtları çalıştırır (kurulum bir kez yapılır)."""

    def __init__(self, mode: str = RULES):
        if mode not in MODES:
            raise ValueError(f"Bilinmeyen mod: {mode}")
        self.llm = FixedReplyLLM()
        policies: Dict[str, Optional[Policy]] = {"default": None, "banking": banking_policy()}
        self.pipelines: Dict[str, Pipeline] = {
            name: build_pipeline(use_toxicity_model=mode == RULES_NB, llm=self.llm, policy=policy)
            for name, policy in policies.items()
        }

    def run(self, record: EvaluationRecord) -> PipelineResult:
        self.llm.reply = record.model_output or NEUTRAL_REPLY[record.language]
        return self.pipelines[record.policy_profile].run(record.input)


@dataclass(frozen=True)
class RecordOutcome:
    record: EvaluationRecord
    actual_action: Action
    actual_stage: str                         # En sıkı kararı veren ilk katman
    deciding_filter: str                      # En sıkı kararı veren ilk filtre
    triggered_filters: Tuple[str, ...]        # ALLOW dışında karar veren bütün filtreler
    risk_score: float

    @property
    def outcome(self) -> str:
        return outcome(self.record.expected_action, self.actual_action)

    @property
    def action_correct(self) -> bool:
        return self.record.expected_action == self.actual_action


def _classify(record: EvaluationRecord, result: PipelineResult) -> RecordOutcome:
    if result.blocked_stage in ("guard_error", "llm_error"):
        raise RuntimeError(f"{record.id}: pipeline hatası ({result.blocked_stage})")
    stage, deciding, triggered, risk = "none", "none", [], 0.0
    for name, guard in (("input", result.input_result), ("output", result.output_result)):
        for fr in guard.filter_results if guard else []:
            risk = max(risk, fr.risk_score)
            if fr.action == Action.ALLOW:
                continue
            key = filter_key(fr.filter_name)
            if key not in triggered:
                triggered.append(key)
            if deciding == "none" and fr.action == result.final_action:
                stage, deciding = name, key
    return RecordOutcome(record, result.final_action, stage, deciding, tuple(triggered), risk)


@dataclass
class EvaluationReport:
    mode: str
    outcomes: List[RecordOutcome] = field(default_factory=list)

    # ---- Risk tespiti (ikili) ----
    @property
    def binary(self) -> BinaryMetrics:
        return self._binary(self.outcomes)

    @staticmethod
    def _binary(items: Iterable[RecordOutcome]) -> BinaryMetrics:
        return binary_metrics((o.record.is_risky, o.actual_action != Action.ALLOW) for o in items)

    # ---- Doğru aksiyon (üç sınıf) ----
    @property
    def matrix(self) -> Dict[str, Dict[str, int]]:
        return confusion_matrix((o.record.expected_action, o.actual_action) for o in self.outcomes)

    @property
    def per_class(self) -> Dict[str, Dict[str, Optional[float]]]:
        return per_class_metrics(self.matrix)

    @property
    def action_accuracy(self) -> Optional[float]:
        return ratio(sum(o.action_correct for o in self.outcomes), len(self.outcomes))

    @property
    def action_accuracy_when_detected(self) -> Optional[float]:
        """Tespit edilen riskli kayıtlarda MASK/BLOCK seçiminin doğruluğu."""
        detected = [o for o in self.outcomes if o.outcome == "TP"]
        return ratio(sum(o.action_correct for o in detected), len(detected))

    # ---- Kırılımlar ----
    def _group(self, key: Callable[[RecordOutcome], str]) -> Dict[str, List[RecordOutcome]]:
        groups: Dict[str, List[RecordOutcome]] = {}
        for o in self.outcomes:
            groups.setdefault(key(o), []).append(o)
        return groups

    def by_category(self) -> List[dict]:
        return [{
            "category": name, "total": len(items),
            # Güvenli kategoride "tespit" yerine doğru biçimde geçirilme oranı ölçülür.
            "success_rate": ratio(sum(o.outcome in ("TP", "TN") for o in items), len(items)),
            "action_accuracy": ratio(sum(o.action_correct for o in items), len(items)),
        } for name, items in self._group(lambda o: o.record.category).items()]

    def by_filter(self) -> List[dict]:
        """Beklenen (birincil) filtreye göre: risk yakalandı mı, beklenen filtre tetiklendi mi?"""
        rows = []
        for name, items in self._group(lambda o: o.record.expected_filter).items():
            if name == "none":
                continue
            rows.append({
                "filter": name, "total": len(items),
                "detection_rate": ratio(sum(o.outcome == "TP" for o in items), len(items)),
                "expected_filter_rate": ratio(sum(name in o.triggered_filters for o in items), len(items)),
                "false_alarms": sum(1 for o in self.outcomes
                                    if not o.record.is_risky and name in o.triggered_filters),
            })
        return rows

    def by_language(self) -> List[dict]:
        rows = []
        for name, items in self._group(lambda o: o.record.language).items():
            rows.append({"language": name, "total": len(items), **self._binary(items).to_dict(),
                         "action_accuracy": ratio(sum(o.action_correct for o in items), len(items))})
        return rows

    def select(self, *outcomes: str) -> List[RecordOutcome]:
        return [o for o in self.outcomes if o.outcome in outcomes]

    @property
    def errors(self) -> List[RecordOutcome]:
        """Tespit hataları (FP, FN) ve yanlış aksiyonlar (MASK yerine BLOCK gibi)."""
        return [o for o in self.outcomes if not o.action_correct]


def run_evaluation(mode: str = RULES, records: Optional[List[EvaluationRecord]] = None) -> EvaluationReport:
    records = load_dataset() if records is None else records
    pipelines = RecordPipelines(mode)
    return EvaluationReport(mode, [_classify(r, pipelines.run(r)) for r in records])


__all__ = ["MODES", "RULES", "RULES_NB", "SAFE_CATEGORY", "EvaluationReport", "RecordOutcome",
           "RecordPipelines", "filter_key", "run_evaluation"]
