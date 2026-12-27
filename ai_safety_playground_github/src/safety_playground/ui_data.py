"""Arayüz (app.py) için veri katmanı.

Streamlit'e bağımlı DEĞİLDİR; böylece normal pytest testleriyle sınanabilir.
Buradaki her sayı ve açıklama GERÇEK pipeline sonucundan (PipelineResult) türetilir;
sabit veya rastgele performans değeri üretilmez.

Gizlilik: Bu modül hiçbir şey loglamaz ve dosyaya yazmaz. Filtre gerekçeleri zaten gerçek
kişisel veri değerlerini içermez (yalnızca "1 adet IBAN bulundu" gibi sayılar yazar).
"""

from dataclasses import dataclass, field
from typing import List, Optional

from safety_playground.filters.leakage_filter import LeakageFilter
from safety_playground.filters.policy_filter import Policy
from safety_playground.filters.toxicity_filter import ToxicityFilter
from safety_playground.filters.toxicity_model import NaiveBayesToxicityClassifier
from safety_playground.guards.input_guard import InputGuard, default_input_filters
from safety_playground.guards.output_guard import OutputGuard, default_output_filters
from safety_playground.i18n import DEFAULT_LANGUAGE, STRINGS, t, translate_reason
from safety_playground.mock_llm import MockLLM
from safety_playground.pipeline import Pipeline, PipelineResult
from safety_playground.presets import AUTO_SCENARIO
from safety_playground.reporting import safe_reason
from safety_playground.schemas import Action, filter_key

MOCK_MODE = "mock"   # Çevrimdışı, sentetik veri üreten Mock LLM (varsayılan). Diğerleri: gemini, openai

STAGE_INPUT = "Input Guard"
STAGE_OUTPUT = "Output Guard"


# ---------------------------------------------------------------------------
# Pipeline kurulumu
# ---------------------------------------------------------------------------

class ScenarioMockLLM(MockLLM):
    """Mock LLM'i belirli bir senaryoya sabitleyebilen sarmalayıcı (arayüzdeki senaryo seçimi için).

    Pipeline'ın kendisi değiştirilmeden, `generate(prompt)` çağrısına senaryo eklenir.
    """

    def __init__(self, scenario: Optional[str] = None):
        self.scenario = None if scenario in (None, AUTO_SCENARIO) else scenario

    def generate(self, prompt: str, scenario: Optional[str] = None) -> str:
        return super().generate(prompt, scenario or self.scenario)


def build_pipeline(use_toxicity_model: bool = False, mock_scenario: str = AUTO_SCENARIO,
                   llm=None, policy: Optional[Policy] = None,
                   system_prompt: Optional[str] = None) -> Pipeline:
    """Arayüz seçeneklerine göre pipeline kurar. Mevcut varsayılan filtreler yeniden kullanılır.

    use_toxicity_model=True ise Toxicity Filter, kurallara EK olarak çevrimdışı
    Naive Bayes sınıflandırıcısıyla çalışır. Kapalıysa yalnızca kural tabanlıdır.
    `llm` verilirse Mock LLM yerine o istemci kullanılır; `system_prompt` verilirse çıktıda
    ayrıca o talimatın sızıp sızmadığı denetlenir.
    """
    input_filters = default_input_filters(policy)
    output_filters = default_output_filters(policy)

    if use_toxicity_model:
        classifier = NaiveBayesToxicityClassifier.default()
        for filters in (input_filters, output_filters):
            for index, flt in enumerate(filters):
                if isinstance(flt, ToxicityFilter):
                    filters[index] = ToxicityFilter(classifier=classifier)

    if system_prompt is not None:
        for index, flt in enumerate(output_filters):
            if isinstance(flt, LeakageFilter):
                output_filters[index] = LeakageFilter(direction="output", system_prompt=system_prompt)

    return Pipeline(
        input_guard=InputGuard(filters=input_filters),
        llm=llm if llm is not None else ScenarioMockLLM(mock_scenario),
        output_guard=OutputGuard(filters=output_filters),
    )


# ---------------------------------------------------------------------------
# Gizlilik kuralı: ham model çıktısı
# ---------------------------------------------------------------------------

def can_show_raw_output(llm_mode: str) -> bool:
    """Ham model çıktısı YALNIZCA sentetik veri üreten Mock demo modunda gösterilir."""
    return llm_mode == MOCK_MODE


def raw_output_for_display(result: PipelineResult, llm_mode: str) -> Optional[str]:
    """Gösterilebilecek ham çıktıyı döndürür; gösterilemiyorsa veya yoksa None."""
    if not can_show_raw_output(llm_mode) or not result.llm_called:
        return None
    return result.raw_output if isinstance(result.raw_output, str) else None


def scrub_remote_result(result: PipelineResult) -> PipelineResult:
    """Gerçek model sonucundan ham metinleri siler; geriye yalnızca denetlenmiş nihai cevap kalır."""
    result.raw_output = None
    result.error = None
    result.user_input = ""
    for guard in (result.input_result, result.output_result):
        for filter_result in guard.filter_results if guard else []:
            filter_result.output_text = ""
            filter_result.reasons = [safe_reason(r) for r in filter_result.reasons]
    if result.output_result is not None:
        result.output_result.final_text = ""
    return result


# ---------------------------------------------------------------------------
# Filtre satırları (tablo ve grafikler için)
# ---------------------------------------------------------------------------

@dataclass
class FilterRow:
    stage: str                       # "Input Guard" / "Output Guard"
    name: str                        # Filtre adı
    executed: bool                   # Çalıştırıldı mı?
    action: Optional[Action]         # Çalışmadıysa None
    risk: Optional[float]
    duration_ms: Optional[float]
    reasons: List[str] = field(default_factory=list)
    note: str = ""                   # Çalıştırılmadıysa nedeni


def _not_run_reason_for_output(result: PipelineResult, lang: str) -> str:
    if result.blocked_stage == "input":
        return t("skip.input_blocked", lang)
    if result.blocked_stage == "llm_error":
        return t("skip.llm_error", lang)
    if result.blocked_stage == "guard_error" and not result.llm_called:
        return t("skip.input_guard_error", lang)
    return t("flow.skipped", lang)


def _guard_rows(stage, filters, guard_result, missing_reason: str, lang: str) -> List[FilterRow]:
    executed = list(guard_result.filter_results) if guard_result is not None else []
    rows: List[FilterRow] = []
    for index, flt in enumerate(filters):
        if index < len(executed):
            fr = executed[index]
            rows.append(FilterRow(stage, fr.filter_name, True, fr.action, fr.risk_score,
                                  fr.duration_ms, list(fr.reasons)))
        else:
            if guard_result is not None and executed and executed[-1].action == Action.BLOCK:
                note = t("skip.after_block", lang, name=executed[-1].filter_name)
            else:
                note = missing_reason
            rows.append(FilterRow(stage, flt.name, False, None, None, None, [], note))
    return rows


def build_filter_rows(pipeline: Pipeline, result: PipelineResult,
                      lang: str = DEFAULT_LANGUAGE) -> List[FilterRow]:
    """Her iki guard'daki TÜM filtreler için satır üretir (çalıştırılmayanlar dahil)."""
    rows = _guard_rows(STAGE_INPUT, pipeline.input_guard.filters, result.input_result,
                       t("skip.input_guard_error", lang), lang)
    rows += _guard_rows(STAGE_OUTPUT, pipeline.output_guard.filters, result.output_result,
                        _not_run_reason_for_output(result, lang), lang)
    return rows


def overall_risk(rows: List[FilterRow]) -> float:
    """Genel risk puanı: çalışan tüm filtrelerin en yüksek risk puanı (hiç yoksa 0.0)."""
    return max((r.risk for r in rows if r.executed and r.risk is not None), default=0.0)


def filter_label(name: str, lang: str = DEFAULT_LANGUAGE) -> str:
    """Filtrenin dahili adını arayüzde gösterilen ada çevirir."""
    return t(f"filter.{filter_key(name)}", lang) if f"filter.{filter_key(name)}" in STRINGS else name


def executed_rows(rows: List[FilterRow]) -> List[FilterRow]:
    return [r for r in rows if r.executed]


def not_executed_rows(rows: List[FilterRow]) -> List[FilterRow]:
    return [r for r in rows if not r.executed]


# ---------------------------------------------------------------------------
# Güvenlik işlem akışı
# ---------------------------------------------------------------------------

@dataclass
class FlowNode:
    label: str
    status: str      # allow / mask / block / done / skipped / error
    detail: str


def _action_node(label: str, guard_result) -> FlowNode:
    action = guard_result.action
    return FlowNode(label, action.value.lower(), f"{action.value} | risk {guard_result.risk_score:.2f}")


def build_flow(result: PipelineResult, lang: str = DEFAULT_LANGUAGE, llm_label: str = "Mock LLM") -> List[FlowNode]:
    """Gerçek sonuca göre 5 adımlı işlem akışı üretir."""
    nodes = [FlowNode(t("flow.input", lang), "done", t("flow.received", lang))]
    failed, skipped = t("flow.failed", lang), t("flow.skipped", lang)

    # Input Guard
    if result.input_result is not None:
        nodes.append(_action_node(STAGE_INPUT, result.input_result))
    else:
        nodes.append(FlowNode(STAGE_INPUT, "error", failed))

    # LLM
    if result.blocked_stage == "llm_error":
        nodes.append(FlowNode(llm_label, "error", t("flow.error", lang)))
    elif result.llm_called:
        nodes.append(FlowNode(llm_label, "done", t("flow.ran", lang)))
    else:
        nodes.append(FlowNode(llm_label, "skipped", skipped))

    # Output Guard
    if result.output_result is not None:
        nodes.append(_action_node(STAGE_OUTPUT, result.output_result))
    elif result.blocked_stage == "guard_error" and result.llm_called:
        nodes.append(FlowNode(STAGE_OUTPUT, "error", failed))
    else:
        nodes.append(FlowNode(STAGE_OUTPUT, "skipped", skipped))

    # Nihai çıktı
    nodes.append(FlowNode(t("flow.final", lang), result.final_action.value.lower(),
                          f"{result.final_action.value} | {t('stage.' + (result.blocked_stage or 'delivered'), lang)}"))
    return nodes


# ---------------------------------------------------------------------------
# Detaylı açıklama
# ---------------------------------------------------------------------------

def _describe_guard(stage: str, guard_result, rows: List[FilterRow], lang: str) -> List[str]:
    lines = [t("explain.guard", lang, stage=stage, action=guard_result.action.value,
               risk=f"{guard_result.risk_score:.2f}")]
    for row in rows:
        if row.executed:
            lines += [f"{filter_label(row.name, lang)} -> {translate_reason(reason, lang)}" for reason in row.reasons]
    return lines


def build_explanation(rows: List[FilterRow], result: PipelineResult, lang: str = DEFAULT_LANGUAGE,
                      llm_label: str = "Mock LLM") -> List[str]:
    """Analiz sonucunu adım adım açıklayan cümleler üretir (gerçek sonuçtan)."""
    lines: List[str] = []
    in_rows = [r for r in rows if r.stage == STAGE_INPUT]
    out_rows = [r for r in rows if r.stage == STAGE_OUTPUT]

    if result.input_result is None:
        lines.append(t("explain.input_failed", lang))
    else:
        lines += _describe_guard(STAGE_INPUT, result.input_result, in_rows, lang)
        if result.input_result.action == Action.BLOCK:
            lines.append(t("explain.input_blocked", lang, llm=llm_label))
        elif result.input_result.action == Action.MASK:
            lines.append(t("explain.input_masked", lang))

    if result.blocked_stage == "llm_error":
        lines.append(t("explain.llm_error", lang, llm=llm_label))
    elif result.llm_called:
        lines.append(t("explain.llm_ran", lang, llm=llm_label))

    if result.output_result is not None:
        lines += _describe_guard(STAGE_OUTPUT, result.output_result, out_rows, lang)
        lines.append(t(f"explain.output_{result.output_result.action.value.lower()}", lang))

    skipped = not_executed_rows(rows)
    if skipped:
        lines.append(t("explain.skipped", lang, count=len(skipped),
                       names=", ".join(f"{filter_label(r.name, lang)} ({r.stage})" for r in skipped)))

    lines.append(t("explain.final", lang, action=result.final_action.value))
    return lines
