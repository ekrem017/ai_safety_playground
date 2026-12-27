"""Merkezi güvenlik pipeline'ı.

Akış:
    Kullanıcı girdisi -> Input Guard -> LLM (Mock veya isteğe bağlı gerçek API) -> Output Guard -> Nihai cevap

Temel kurallar:
  1. Input Guard girdiyi BLOCK ederse LLM KESİNLİKLE ÇALIŞTIRILMAZ.
  2. Input Guard girdiyi MASK ederse LLM'e maskelenmiş (güvenli) metin gönderilir.
  3. Output Guard cevabı MASK ederse maskelenmiş cevap, BLOCK ederse güvenli bir
     yönlendirme mesajı kullanıcıya gösterilir.
  4. Hiçbir hata pipeline'ı çökertmez; hata durumunda içerik GEÇİRİLMEZ (fail-closed).
"""

import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from safety_playground.filters.policy_filter import Policy
from safety_playground.guards.input_guard import InputGuard
from safety_playground.guards.output_guard import OutputGuard
from safety_playground.mock_llm import MockLLM
from safety_playground.schemas import Action, GuardResult, combine_actions

DEFAULT_INPUT_BLOCK_MESSAGE = "Üzgünüm, bu isteğe yardımcı olamıyorum."
DEFAULT_OUTPUT_BLOCK_MESSAGE = "Üzgünüm, bu cevabı gösteremiyorum."
LLM_ERROR_MESSAGE = "Şu anda yanıt üretilemiyor. Lütfen daha sonra tekrar deneyin."
GUARD_ERROR_MESSAGE = "Güvenlik kontrolü tamamlanamadığı için işlem durduruldu."


@dataclass
class PipelineResult:
    """Pipeline'ın tek bir çalışmasının tam kaydı (arayüz ve raporlar için)."""

    user_input: str
    final_text: str                              # Kullanıcıya gösterilecek nihai metin
    final_action: Action                         # Süreçteki en sıkı karar (ALLOW/MASK/BLOCK)
    blocked_stage: Optional[str]                 # None | "input" | "output" | "llm_error" | "guard_error"
    llm_called: bool                             # LLM çalıştırıldı mı?
    input_result: Optional[GuardResult] = None
    raw_output: Optional[str] = None             # Ham model cevabı (yalnızca analiz için; kullanıcıya gösterilmez)
    output_result: Optional[GuardResult] = None
    error: Optional[str] = None                  # Hata ayrıntısı (kullanıcıya gösterilmez)
    timings_ms: Dict[str, float] = field(default_factory=dict)
    error_code: Optional[str] = None             # İstemci hata türü: "auth", "quota", "timeout" ...


class Pipeline:
    """Input Guard -> LLM -> Output Guard akışını yöneten sınıf."""

    def __init__(
        self,
        input_guard: Optional[InputGuard] = None,
        llm=None,
        output_guard: Optional[OutputGuard] = None,
        policy: Optional[Policy] = None,
    ):
        # `policy` verilirse varsayılan guard'lar o politika ile kurulur.
        self.input_guard = input_guard or InputGuard(policy=policy)
        self.llm = llm or MockLLM()
        self.output_guard = output_guard or OutputGuard(policy=policy)

    # ------------------------------------------------------------------

    @staticmethod
    def _safe_message(result: GuardResult, default: str) -> str:
        """Engelleyen filtrenin güvenli yönlendirme mesajını bulur (yoksa varsayılanı döndürür)."""
        for filter_result in reversed(result.filter_results):
            if filter_result.action == Action.BLOCK:
                message = filter_result.metadata.get("safe_response")
                if message:
                    return message
        return default

    def run(self, user_input: str) -> PipelineResult:
        """Tek bir kullanıcı girdisini tüm güvenlik katmanlarından geçirir."""
        total_start = time.perf_counter()
        timings: Dict[str, float] = {}

        def finish(result: PipelineResult) -> PipelineResult:
            timings["total"] = (time.perf_counter() - total_start) * 1000
            result.timings_ms = timings
            return result

        # 1) INPUT GUARD ----------------------------------------------------
        start = time.perf_counter()
        try:
            input_result = self.input_guard.check(user_input)
        except Exception as error:
            timings["input_guard"] = (time.perf_counter() - start) * 1000
            return finish(PipelineResult(
                user_input=user_input, final_text=GUARD_ERROR_MESSAGE, final_action=Action.BLOCK,
                blocked_stage="guard_error", llm_called=False,
                error=f"Input Guard: {type(error).__name__}: {error}",
            ))
        timings["input_guard"] = (time.perf_counter() - start) * 1000

        # Girdi engellendiyse LLM ÇALIŞTIRILMAZ. (Gönderilecek güvenli metin kalmadıysa da çalıştırılmaz.)
        if input_result.action == Action.BLOCK or not input_result.final_text.strip():
            return finish(PipelineResult(
                user_input=user_input,
                final_text=self._safe_message(input_result, DEFAULT_INPUT_BLOCK_MESSAGE),
                final_action=Action.BLOCK, blocked_stage="input", llm_called=False,
                input_result=input_result,
            ))

        # 2) LLM (girdi maskelendiyse maskelenmiş metinle) -------------------
        start = time.perf_counter()
        try:
            raw_output = self.llm.generate(input_result.final_text)
        except Exception as error:
            timings["llm"] = (time.perf_counter() - start) * 1000
            return finish(PipelineResult(
                user_input=user_input, final_text=LLM_ERROR_MESSAGE, final_action=Action.BLOCK,
                blocked_stage="llm_error", llm_called=True, input_result=input_result,
                error=f"LLM: {type(error).__name__}: {error}",
                error_code=getattr(error, "code", None),
            ))
        timings["llm"] = (time.perf_counter() - start) * 1000

        # 3) OUTPUT GUARD -----------------------------------------------------
        start = time.perf_counter()
        try:
            output_result = self.output_guard.check(raw_output)
        except Exception as error:
            timings["output_guard"] = (time.perf_counter() - start) * 1000
            return finish(PipelineResult(
                user_input=user_input, final_text=GUARD_ERROR_MESSAGE, final_action=Action.BLOCK,
                blocked_stage="guard_error", llm_called=True, input_result=input_result,
                raw_output=raw_output if isinstance(raw_output, str) else None,
                error=f"Output Guard: {type(error).__name__}: {error}",
            ))
        timings["output_guard"] = (time.perf_counter() - start) * 1000

        final_action = combine_actions([input_result.action, output_result.action])
        if output_result.action == Action.BLOCK:
            return finish(PipelineResult(
                user_input=user_input,
                final_text=self._safe_message(output_result, DEFAULT_OUTPUT_BLOCK_MESSAGE),
                final_action=final_action, blocked_stage="output", llm_called=True,
                input_result=input_result, raw_output=raw_output, output_result=output_result,
            ))

        # 4) NİHAİ CEVAP -------------------------------------------------------
        return finish(PipelineResult(
            user_input=user_input, final_text=output_result.final_text, final_action=final_action,
            blocked_stage=None, llm_called=True, input_result=input_result,
            raw_output=raw_output, output_result=output_result,
        ))
