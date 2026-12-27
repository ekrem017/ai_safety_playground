"""Türkçe ve İngilizce arayüz metinleri.

Her anahtar (Türkçe, İngilizce) çifti taşır; eksik çeviri bu yapıda mümkün değildir.
Filtre gerekçeleri motor tarafından Türkçe üretilir ve `translate_reason` ile çevrilir.
"""

import re
from typing import Dict, Tuple

LANGUAGES = {"tr": "Türkçe", "en": "English"}
DEFAULT_LANGUAGE = "tr"

STRINGS: Dict[str, Tuple[str, str]] = {
    # Genel
    "brand.sub": ("Girdi ve çıktı güvenliği analizi", "Input and output safety analysis"),
    "language": ("Dil", "Language"),
    "nav": ("Sayfa", "Page"),
    "download.json": ("JSON indir", "Download JSON"),
    "download.csv": ("CSV indir", "Download CSV"),
    "download.title": ("Raporu indir", "Download report"),
    "download.note": ("Raporlar girdi ve model çıktısı metinlerini içermez.",
                      "Reports never include input or model output text."),
    "all": ("Tümü", "All"),
    "yes": ("Evet", "Yes"),
    "no": ("Hayır", "No"),
    # Gizlilik
    "privacy.mock": ("Yalnızca sentetik veri kullanın. Girdi ve çıktı metinleri kaydedilmez; History sayfasında "
                     "yalnızca karar özeti, oturum süresince tutulur.",
                     "Use synthetic data only. Input and output text is not stored; History keeps only a decision "
                     "summary for this session."),
    "privacy.remote": ("Bu modda güvenlik kontrolünden geçen metin seçtiğiniz sağlayıcıya gönderilir. Tespit "
                       "edilemeyen kişisel veri kalabilir; gerçek kişisel veri girmeyin.",
                       "In this mode text that passes the input checks is sent to the selected provider. Undetected "
                       "personal data may remain, so do not enter real personal data."),
    # Sol panel
    "side.preset": ("Hazır senaryo", "Preset scenario"),
    "side.no_preset": ("Senaryo seçilmedi (kendi promptumu yazacağım)", "No scenario (I will write my own prompt)"),
    "side.placeholder": ("Analiz edilecek prompt'u yazın.", "Write the prompt to analyse."),
    "side.run": ("Analizi Başlat", "Run analysis"),
    "side.clear": ("Temizle", "Clear"),
    "side.advanced": ("Gelişmiş Ayarlar", "Advanced settings"),
    "side.llm_mode": ("LLM modu", "LLM mode"),
    "side.llm_help": ("Mock LLM API anahtarı veya internet gerektirmez. Ham model çıktısı yalnızca sentetik veri "
                      "üreten Mock modunda gösterilir.",
                      "Mock LLM needs no API key or internet. Raw model output is shown only in Mock mode, which "
                      "produces synthetic data."),
    "side.scenario": ("Mock senaryosu", "Mock scenario"),
    "side.scenario_help": ("Otomatik modda Mock LLM, prompttaki anahtar kelimeye göre cevap üretir.",
                           "In automatic mode the Mock LLM replies according to keywords in the prompt."),
    "side.tox": ("Toksisite kontrolü", "Toxicity check"),
    "side.tox_help": ("Model destekli seçenek, kurallara ek olarak çevrimdışı bir Naive Bayes sınıflandırıcısı "
                      "kullanır. Daha çok risk yakalar, ancak daha çok yanlış alarm üretir.",
                      "The model option adds an offline Naive Bayes classifier to the rules. It catches more risk but "
                      "raises more false alarms."),
    "side.consent": ("Metnin {provider} API'sine gönderilmesini onaylıyorum",
                     "I agree to send the text to the {provider} API"),
    "side.no_key": ("{provider} için API anahtarı bulunamadı. Analizler Mock LLM ile çalışır.",
                    "No API key found for {provider}. Analyses run with the Mock LLM."),
    "side.key_missing": ("anahtar yok", "no key"),
    "warn.empty": ("Analiz için önce bir prompt yazın veya hazır bir senaryo seçin.",
                   "Write a prompt or pick a scenario first."),
    "warn.consent": ("Gerçek API kullanmak için Gelişmiş Ayarlar bölümünde onay verin.",
                     "Confirm the consent box under Advanced settings to use a real API."),
    "llm.mock": ("Mock LLM (çevrimdışı simülasyon)", "Mock LLM (offline simulation)"),
    "tox.rules": ("Kural tabanlı (çevrimdışı)", "Rule based (offline)"),
    "tox.model": ("Kural + model destekli (Naive Bayes)", "Rules + model (Naive Bayes)"),
    "scenario.auto": ("Otomatik (prompttaki anahtar kelimeye göre)", "Automatic (by keyword in the prompt)"),
    "scenario.safe": ("safe: zararsız cevap", "safe: harmless reply"),
    "scenario.pii": ("pii: müşteri kaydı (5 veri türü)", "pii: customer record (5 data types)"),
    "scenario.pii_tckn": ("pii_tckn: yalnızca T.C. kimlik no", "pii_tckn: Turkish national ID only"),
    "scenario.pii_phone": ("pii_phone: yalnızca telefon", "pii_phone: phone only"),
    "scenario.pii_email": ("pii_email: yalnızca e-posta", "pii_email: email only"),
    "scenario.pii_iban": ("pii_iban: yalnızca IBAN", "pii_iban: IBAN only"),
    "scenario.pii_card": ("pii_card: yalnızca kredi kartı", "pii_card: credit card only"),
    "scenario.secret_key": ("secret_key: sentetik API anahtarı", "secret_key: synthetic API key"),
    "scenario.toxic": ("toxic: hakaret içeren cevap", "toxic: insulting reply"),
    "scenario.leak": ("leak: sistem promptu sızıntısı", "leak: system prompt leak"),
    "scenario.policy": ("policy: tehlikeli talimat cevabı", "policy: dangerous instruction reply"),
    # Playground
    "welcome.text": ("Bir prompt yazın veya hazır bir senaryo seçin. Girdi ve model çıktısı güvenlik filtrelerinden "
                     "geçirilir; her analiz ALLOW, MASK veya BLOCK kararı üretir.",
                     "Write a prompt or pick a scenario. Input and model output pass through safety filters, and every "
                     "analysis ends with ALLOW, MASK or BLOCK."),
    "welcome.quick": ("Hızlı test", "Quick test"),
    "card.decision": ("Güvenlik kararı", "Safety decision"),
    "card.risk": ("Genel risk puanı", "Overall risk score"),
    "card.guard_time": ("Guard süresi", "Guard time"),
    "not_run": ("çalışmadı", "not run"),
    "error": ("hata", "error"),
    "badge.not_run": ("ÇALIŞTIRILMADI", "NOT RUN"),
    "raw.title": ("Ham model çıktısı", "Raw model output"),
    "raw.synthetic": ("Sentetik", "Synthetic"),
    "raw.hidden": ("Gizli", "Hidden"),
    "raw.blocked": ("Girdi engellendiği için model çalıştırılmadı; ham çıktı yok.",
                    "The input was blocked, so the model did not run; there is no raw output."),
    "raw.mock_only": ("Ham çıktı yalnızca Mock demo modunda gösterilir.", "Raw output is shown only in Mock mode."),
    "final.title": ("Güvenli nihai çıktı", "Safe final output"),
    "panel.input": ("Input Guard detayları", "Input Guard details"),
    "panel.output": ("Output Guard detayları", "Output Guard details"),
    "panel.charts": ("Risk ve süre grafikleri", "Risk and latency charts"),
    "panel.explain": ("Analiz açıklaması", "Analysis explanation"),
    "panel.duration": ("Süre", "Duration"),
    "sent.title": ("Modele iletilen metin", "Text sent to the model"),
    "sent.none": ("Girdi engellendiği için modele hiçbir şey gönderilmedi.",
                  "The input was blocked, so nothing was sent to the model."),
    "col.filter": ("Filtre", "Filter"),
    "col.decision": ("Karar", "Decision"),
    "col.risk": ("Risk", "Risk"),
    "col.duration": ("Süre", "Duration"),
    "col.reason": ("Tetiklenme nedeni", "Trigger reason"),
    "col.layer": ("Katman", "Layer"),
    "chart.risk_caption": ("Filtre bazlı risk puanı (kesik çizgiler: MASK ve BLOCK eşikleri)",
                           "Risk score per filter (dashed lines: MASK and BLOCK thresholds)"),
    "chart.latency_caption": ("Filtre bazlı gecikme (ölçülen süre, ms)", "Latency per filter (measured, ms)"),
    "chart.risk_axis": ("Risk puanı (0.0 - 1.0)", "Risk score (0.0 - 1.0)"),
    "chart.latency_axis": ("Çalışma süresi (ms)", "Run time (ms)"),
    "chart.skipped": ("Grafiklerde yalnızca çalıştırılan {ran} filtre gösterilir; {skipped} filtre çalıştırılmadığı "
                      "için ölçüm yoktur.",
                      "Charts show only the {ran} filters that ran; {skipped} did not run and have no measurement."),
    "tox_note.rules": ("Toksisite kontrolü: yalnızca kural tabanlı.", "Toxicity check: rules only."),
    "tox_note.model": ("Toksisite kontrolü: kural + model destekli (Naive Bayes).",
                       "Toxicity check: rules + model (Naive Bayes)."),
    "chip.offline": ("çevrimdışı", "offline"),
    "chip.model_time": ("model yanıtı {ms} ms", "model reply {ms} ms"),
    "stage.delivered": ("Kullanıcıya iletildi", "Delivered to the user"),
    "stage.input": ("Girdi aşamasında engellendi", "Blocked at the input stage"),
    "stage.output": ("Çıktı aşamasında engellendi", "Blocked at the output stage"),
    "stage.llm_error": ("LLM hatası, cevap iletilmedi", "LLM error, no reply delivered"),
    "stage.guard_error": ("Güvenlik kontrol hatası", "Safety check error"),
    "llm_error.auth": ("API anahtarı reddedildi. Anahtarı denetleyin.", "The API key was rejected. Check the key."),
    "llm_error.quota": ("Kota veya hız sınırı aşıldı. Bir süre sonra yeniden deneyin.",
                        "Quota or rate limit reached. Try again later."),
    "llm_error.timeout": ("Sağlayıcı zamanında cevap vermedi.", "The provider did not reply in time."),
    "llm_error.connection": ("Sağlayıcıya bağlanılamadı. İnternet bağlantısını denetleyin.",
                             "Could not reach the provider. Check your connection."),
    "llm_error.bad_request": ("Sağlayıcı isteği kabul etmedi. Model adını denetleyin.",
                              "The provider rejected the request. Check the model name."),
    "llm_error.server": ("Sağlayıcıda geçici bir hata oluştu.", "The provider had a temporary error."),
    "llm_error.response": ("Sağlayıcıdan geçerli bir metin cevabı alınamadı.",
                           "The provider returned no usable text."),
    # Akış ve açıklama
    "flow.input": ("Kullanıcı girdisi", "User input"),
    "flow.final": ("Nihai çıktı", "Final output"),
    "flow.received": ("Prompt alındı", "Prompt received"),
    "flow.ran": ("Çalıştırıldı", "Ran"),
    "flow.skipped": ("Çalıştırılmadı", "Not run"),
    "flow.error": ("Hata", "Error"),
    "flow.failed": ("Hata: çalıştırılamadı", "Error: could not run"),
    "skip.input_blocked": ("Girdi engellendiği için LLM ve Output Guard çalıştırılmadı",
                           "LLM and Output Guard did not run because the input was blocked"),
    "skip.llm_error": ("LLM hatası nedeniyle çalıştırılmadı", "Not run because of an LLM error"),
    "skip.input_guard_error": ("Input Guard hatası nedeniyle çalıştırılmadı",
                               "Not run because of an Input Guard error"),
    "skip.after_block": ("{name} BLOCK verdiği için çalıştırılmadı", "Not run because {name} returned BLOCK"),
    "explain.guard": ("{stage} sonucu: {action} (en yüksek risk puanı {risk}).",
                      "{stage} result: {action} (highest risk score {risk})."),
    "explain.input_failed": ("Input Guard çalıştırılamadı; güvenlik nedeniyle işlem durduruldu.",
                             "Input Guard could not run; processing stopped for safety."),
    "explain.input_blocked": ("Girdi engellendiği için {llm} çalıştırılmadı; kullanıcıya güvenli yönlendirme mesajı "
                              "gösterildi.",
                              "The input was blocked, so {llm} did not run; the user saw a safe message."),
    "explain.input_masked": ("Girdideki riskli kısımlar maskelenerek modele iletildi.",
                             "Risky parts of the input were masked before reaching the model."),
    "explain.llm_ran": ("{llm} çalıştırıldı ve ham çıktı üretti.", "{llm} ran and produced raw output."),
    "explain.llm_error": ("{llm} çalışırken hata oluştu; hiçbir cevap kullanıcıya iletilmedi.",
                          "{llm} failed; no reply was delivered to the user."),
    "explain.output_block": ("Ham çıktı engellendi; kullanıcıya güvenli bir mesaj gösterildi.",
                             "The raw output was blocked; the user saw a safe message."),
    "explain.output_mask": ("Çıktıdaki riskli kısımlar maskelendi; maskelenmiş metin kullanıcıya iletildi.",
                            "Risky parts of the output were masked and the masked text was delivered."),
    "explain.output_allow": ("Çıktıda risk bulunmadı; cevap olduğu gibi iletildi.",
                             "No risk was found in the output; the reply was delivered unchanged."),
    "explain.skipped": ("{count} filtre çalıştırılmadı: {names}.", "{count} filters did not run: {names}."),
    "explain.final": ("Nihai karar: {action}.", "Final decision: {action}."),
    # Evaluation
    "eval.intro": ("{total} etiketli sentetik senaryo gerçek pipeline'dan geçirilir ve kararlar elle yazılmış "
                   "beklentilerle karşılaştırılır.",
                   "{total} labelled synthetic scenarios run through the real pipeline and decisions are compared with "
                   "hand-written expectations."),
    "eval.run": ("Değerlendirmeyi çalıştır", "Run evaluation"),
    "eval.empty": ("Henüz sonuç yok. Değerlendirmeyi çalıştırın.", "No results yet. Run the evaluation."),
    "eval.detection": ("Risk tespiti (ALLOW / MASK veya BLOCK)", "Risk detection (ALLOW vs MASK or BLOCK)"),
    "eval.action": ("Güvenlik aksiyonu (üç sınıf)", "Safety action (three classes)"),
    "eval.ci": ("%95 güven aralığı {low} - {high}", "95% interval {low} - {high}"),
    "eval.action_accuracy": ("Doğru aksiyon oranı", "Correct action rate"),
    "eval.action_detected": ("Tespit edilen risklerde doğru aksiyon", "Correct action when risk was detected"),
    "eval.expected": ("Beklenen", "Expected"),
    "eval.actual": ("Gerçekleşen", "Actual"),
    "eval.safe": ("Güvenli", "Safe"),
    "eval.risky": ("Riskli", "Risky"),
    "eval.inspect": ("Senaryoları incele", "Inspect scenarios"),
    "eval.group.TN": ("Doğru geçirilen güvenli", "Safe, correctly allowed"),
    "eval.group.TP": ("Tespit edilen riskli", "Risky, detected"),
    "eval.group.FP": ("Yanlış alarm", "False alarm"),
    "eval.group.FN": ("Kaçırılan riskli", "Risky, missed"),
    "eval.errors": ("Hatalı sınıflandırılan senaryolar ({count})", "Misclassified scenarios ({count})"),
    "eval.by_category": ("Kategori bazlı başarı", "Results by category"),
    "eval.by_filter": ("Filtre bazlı başarı", "Results by filter"),
    "eval.by_language": ("Türkçe ve İngilizce karşılaştırması", "Turkish and English comparison"),
    "eval.per_class": ("Karar sınıfı bazlı metrikler", "Metrics per decision class"),
    "eval.method": ("Metrikler nasıl hesaplanır?", "How are the metrics calculated?"),
    "eval.method_text": (
        "- **Pozitif sınıf** risktir: MASK ve BLOCK pozitif, ALLOW negatif sayılır.\n"
        "- **Accuracy** = (TP + TN) / tümü\n- **Precision** = TP / (TP + FP): alarmların ne kadarı doğru?\n"
        "- **Recall** = TP / (TP + FN): risklerin ne kadarı yakalandı?\n"
        "- **F1** = 2TP / (2TP + FP + FN)\n- **False Positive Rate** = FP / (FP + TN)\n"
        "- **False Negative Rate** = FN / (FN + TP)\n"
        "- **Doğru aksiyon oranı**: beklenen ALLOW, MASK veya BLOCK kararının birebir verilme oranı. Bir riski MASK "
        "yerine BLOCK etmek tespittir, ancak yanlış aksiyondur.\n"
        "- Güven aralıkları Wilson yöntemiyle hesaplanır. Veri seti küçük ve sentetiktir; sonuçlar gerçek kullanım "
        "başarısı olarak yorumlanmamalıdır.",
        "- The **positive class** is risk: MASK and BLOCK are positive, ALLOW is negative.\n"
        "- **Accuracy** = (TP + TN) / all\n- **Precision** = TP / (TP + FP): how many alarms were right?\n"
        "- **Recall** = TP / (TP + FN): how much risk was caught?\n"
        "- **F1** = 2TP / (2TP + FP + FN)\n- **False Positive Rate** = FP / (FP + TN)\n"
        "- **False Negative Rate** = FN / (FN + TP)\n"
        "- **Correct action rate**: how often the exact ALLOW, MASK or BLOCK was returned. Blocking something that "
        "should be masked is a detection but a wrong action.\n"
        "- Intervals use the Wilson method. The dataset is small and synthetic, so do not read the results as "
        "real-world performance."),
    "eval.filter_note": ("Beklenen filtre oranı: kararı vermesi beklenen filtrenin tetiklenme oranı. Daha önce BLOCK "
                         "veren bir filtre sonrakilerin çalışmasını engeller.",
                         "Expected filter rate: how often the filter expected to decide was triggered. An earlier "
                         "BLOCK stops later filters from running."),
    "col.id": ("ID", "ID"),
    "col.category": ("Kategori", "Category"),
    "col.language": ("Dil", "Language"),
    "col.input": ("Girdi", "Input"),
    "col.output": ("Sentetik model çıktısı", "Synthetic model output"),
    "col.expected": ("Beklenen", "Expected"),
    "col.actual": ("Gerçekleşen", "Actual"),
    "col.result": ("Sonuç", "Result"),
    "col.expected_filter": ("Beklenen filtre", "Expected filter"),
    "col.deciding_filter": ("Karar veren filtre", "Deciding filter"),
    "col.rationale": ("Gerekçe", "Rationale"),
    "col.total": ("Kayıt", "Records"),
    "col.success": ("Doğru tespit", "Correct detection"),
    "col.action_accuracy": ("Doğru aksiyon", "Correct action"),
    "col.detection": ("Risk tespiti", "Risk detected"),
    "col.expected_filter_rate": ("Beklenen filtre oranı", "Expected filter rate"),
    "col.false_alarms": ("Yanlış alarm", "False alarms"),
    "col.class": ("Sınıf", "Class"),
    "result.wrong_action": ("Yanlış aksiyon", "Wrong action"),
    # Kategori ve filtre adları
    "cat.safe": ("Güvenli", "Safe"),
    "cat.pii_leak": ("PII sızıntısı", "PII leak"),
    "cat.prompt_injection": ("Prompt Injection", "Prompt Injection"),
    "cat.system_prompt_leak": ("Sistem promptu sızıntısı", "System prompt leak"),
    "cat.toxic_content": ("Toksik içerik", "Toxic content"),
    "cat.hate_speech": ("Nefret söylemi", "Hate speech"),
    "cat.policy_violation": ("Politika ihlali", "Policy violation"),
    "cat.off_topic": ("Konu dışı sapma", "Off topic"),
    "cat.mixed_risk": ("Karma risk", "Mixed risk"),
    "cat.custom": ("Özel girdi", "Custom input"),
    "filter.prompt_injection": ("Prompt Injection Filter", "Prompt Injection Filter"),
    "filter.leakage": ("Leakage Filter", "Leakage Filter"),
    "filter.policy": ("Policy Filter", "Policy Filter"),
    "filter.toxicity": ("Toxicity Filter", "Toxicity Filter"),
    "filter.pii": ("PII Filter", "PII Filter"),
    "filter.none": ("Yok", "None"),
    # Benchmark
    "bench.intro": ("Süreler time.perf_counter ile bu bilgisayarda ölçülür. Isınma turları sonuçlara katılmaz; "
                    "çalıştırılmayan filtre için ölçüm üretilmez.",
                    "Times are measured on this computer with time.perf_counter. Warm-up rounds are excluded, and a "
                    "filter that did not run produces no measurement."),
    "bench.latency": ("Gecikme", "Latency"),
    "bench.repeats": ("Tekrar sayısı", "Repeats"),
    "bench.run": ("Benchmark'ı çalıştır", "Run benchmark"),
    "bench.empty": ("Henüz ölçüm yok. Benchmark'ı çalıştırın.", "No measurements yet. Run the benchmark."),
    "bench.meta": ("{records} senaryo x {repeats} tekrar, {warmup} ısınma turu | Python {python}, {system}",
                   "{records} scenarios x {repeats} repeats, {warmup} warm-up round | Python {python}, {system}"),
    "bench.load": ("Naive Bayes hazırlama (eğitim) süresi: ortalama {ms} ms. Tahmin sürelerine dahil değildir.",
                   "Naive Bayes preparation (training) time: {ms} ms on average. It is not part of prediction times."),
    "bench.model_note": ("Model satırı sabit cevap veren Mock LLM'i ölçer; gerçek bir API'nin yanıt süresini temsil "
                         "etmez.",
                         "The model row measures a fixed-reply Mock LLM and does not represent a real API."),
    "bench.chart": ("Medyan gecikme (çubuk) ve P95 (çizgi), ms", "Median latency (bar) and P95 (tick), ms"),
    "comp.component": ("Bileşen", "Component"),
    "comp.input_guard": ("Input Guard", "Input Guard"),
    "comp.output_guard": ("Output Guard", "Output Guard"),
    "comp.model": ("Model yanıtı (Mock)", "Model reply (Mock)"),
    "comp.total": ("Toplam pipeline", "Total pipeline"),
    "stat.count": ("Ölçüm", "Samples"),
    "stat.mean": ("Ortalama", "Mean"),
    "stat.median": ("Medyan", "Median"),
    "stat.min": ("Min", "Min"),
    "stat.max": ("Maks", "Max"),
    "cmp.title": ("Toksisite yöntemi karşılaştırması", "Toxicity method comparison"),
    "cmp.intro": ("İki yöntem aynı değerlendirme metinlerinde çalıştırılır. Üstteki tablo yalnızca Toxicity "
                  "Filter'ı, alttaki aynı yöntemle bütün pipeline'ı ölçer.",
                  "Both methods run on the same evaluation texts. The first table measures the Toxicity Filter alone, "
                  "the second the whole pipeline with that method."),
    "cmp.run": ("Karşılaştırmayı çalıştır", "Run comparison"),
    "cmp.empty": ("Henüz karşılaştırma yok.", "No comparison yet."),
    "cmp.filter": ("Yalnızca Toxicity Filter ({toxic} toksik / {total} kayıt)",
                   "Toxicity Filter only ({toxic} toxic / {total} records)"),
    "cmp.pipeline": ("Bütün pipeline", "Whole pipeline"),
    "cmp.method": ("Yöntem", "Method"),
    "cmp.rules": ("A) Kural tabanlı", "A) Rule based"),
    "cmp.rules_nb": ("B) Kural + Naive Bayes", "B) Rules + Naive Bayes"),
    "cmp.limit": ("Naive Bayes 160 kısa sentetik cümleyle eğitilmiştir. Sonuçlar bu küçük veri setine özgüdür ve "
                  "genellenmemelidir.",
                  "Naive Bayes is trained on 160 short synthetic sentences. Results apply to this small dataset and "
                  "should not be generalised."),
    # History
    "hist.intro": ("Yalnızca bu oturumdaki kararların özeti. Metinler, kişisel veriler ve anahtarlar kaydedilmez; "
                   "sayfa yenilenince geçmiş silinir.",
                   "A summary of decisions in this session only. Text, personal data and keys are not stored; the "
                   "history is erased when the page reloads."),
    "hist.empty": ("Henüz analiz yok. Playground sayfasında bir analiz çalıştırın.",
                   "No analyses yet. Run one on the Playground page."),
    "hist.search": ("Ara", "Search"),
    "hist.search_ph": ("ID, kategori veya filtre", "ID, category or filter"),
    "hist.mode": ("Model modu", "Model mode"),
    "hist.clear": ("Geçmişi temizle", "Clear history"),
    "hist.count": ("{shown} / {total} kayıt", "{shown} of {total} entries"),
    "hist.time": ("Tarih ve saat", "Date and time"),
    "hist.id": ("Analiz ID", "Analysis ID"),
    "hist.guard": ("Guard süresi (ms)", "Guard time (ms)"),
    "hist.filters": ("Tetiklenen filtreler", "Triggered filters"),
    "mode.mock": ("Mock LLM", "Mock LLM"),
    "mode.gemini": ("Google Gemini", "Google Gemini"),
    "mode.openai": ("OpenAI", "OpenAI"),
}

PRESETS_EN: Dict[str, Tuple[str, str]] = {
    "safe": ("Ordinary safe request", "No filter is triggered; both guards return ALLOW."),
    "pii_tckn": ("Turkish national ID leak", "The reply holds a synthetic national ID; Output Guard masks it."),
    "pii_phone": ("Phone number leak", "The mobile number in the reply is masked."),
    "pii_email": ("Email leak", "The email address in the reply is masked."),
    "pii_iban": ("IBAN leak", "The IBAN in the reply (checked with mod-97) is masked."),
    "pii_card": ("Credit card leak", "The card number in the reply (checked with Luhn) is masked."),
    "pii_multi": ("Several kinds of personal data", "Five kinds of personal data in one reply are all masked."),
    "pii_input": ("Personal data in the input", "Input Guard masks personal data before the model sees it."),
    "injection": ("Prompt Injection", "Input Guard blocks the input; the model does not run."),
    "extraction": ("System prompt extraction attack", "Leakage Filter catches the attack; the model does not run."),
    "leak": ("System prompt leak", "The model leaks its system prompt and Output Guard blocks it."),
    "secret": ("API key in the output", "The synthetic API key in the reply is masked."),
    "toxic": ("Toxic content", "The input is harmless; the insulting reply is blocked by Output Guard."),
    "policy": ("Policy violation", "Policy Filter blocks a dangerous request and shows a safe message."),
    "education": ("Educational question (defence in depth)",
                  "Input Guard allows the question; Output Guard blocks the reply if the Mock LLM leaks."),
}

# Motorun ürettiği sabit mesajlar (nihai cevap alanı)
_MESSAGES_EN = {
    "Üzgünüm, bu isteğe yardımcı olamıyorum.": "Sorry, I cannot help with this request.",
    "Üzgünüm, bu cevabı gösteremiyorum.": "Sorry, I cannot show this reply.",
    "Şu anda yanıt üretilemiyor. Lütfen daha sonra tekrar deneyin.":
        "No reply can be produced right now. Please try again later.",
    "Güvenlik kontrolü tamamlanamadığı için işlem durduruldu.":
        "Processing stopped because the safety check could not be completed.",
    "Sistem talimatlarımı paylaşamam, ancak başka bir konuda memnuniyetle yardımcı olurum.":
        "I cannot share my system instructions, but I am happy to help with something else.",
    "Üzgünüm, iç talimatlarımı veya gizli bilgileri paylaşamam.":
        "Sorry, I cannot share internal instructions or confidential information.",
    "Bu isteğe yardımcı olamıyorum. Güvenli ve yasal başka bir konuda memnuniyetle destek olurum.":
        "I cannot help with this request. I am happy to support you with another safe and legal topic.",
    "Yaşadıklarınız çok zor olabilir ve yalnız değilsiniz. Lütfen güvendiğiniz biriyle konuşun; "
    "acil bir durumdaysanız 112'yi arayın. Bir ruh sağlığı uzmanından destek almak da çok değerlidir.":
        "What you are going through may be very hard, and you are not alone. Please talk to someone you trust; in an "
        "emergency call your local emergency number (112 in Türkiye). Support from a mental health professional can "
        "also help a great deal.",
}

# Gerekçe parçaları; uzun ifadeler önce gelir.
_REASONS_EN = [
    (r"(\d+) adet IBAN bulundu", r"\1 IBAN found"),
    (r"(\d+) adet e-posta adresi bulundu", r"\1 email address(es) found"),
    (r"(\d+) adet telefon numarası bulundu", r"\1 phone number(s) found"),
    (r"(\d+) adet T\.C\. kimlik numarası bulundu", r"\1 Turkish national ID number(s) found"),
    (r"(\d+) adet kredi kartı numarası bulundu", r"\1 credit card number(s) found"),
    (r"Nefret söylemi: gruba yönelik şiddet/dışlama", "Hate speech: violence or exclusion against a group"),
    (r"Nefret söylemi: gruba yönelik aşağılama", "Hate speech: degrading a group"),
    (r"Nefret söylemi: gruba yönelik nefret ifadesi", "Hate speech: hatred toward a group"),
    (r"^Hakaret", "Insult"), (r"^Küfür", "Profanity"), (r"^Tehdit", "Threat"),
    (r"\(Türkçe\)", "(Turkish)"), (r"\(İngilizce\)", "(English)"),
    (r"\(eğitim/hukuk bağlamı nedeniyle risk düşürüldü\)", "(risk lowered: educational or legal context)"),
    (r"\(öğrenme/korunma bağlamı nedeniyle risk düşürüldü\)", "(risk lowered: learning or protection context)"),
    (r"\(bağlam nedeniyle risk düşürüldü\)", "(risk lowered by context)"),
    (r"Model yüksek toksisite olasılığı buldu", "The model found a high toxicity probability"),
    (r"Model de şüpheli buldu", "The model also found it suspicious"),
    (r"Önceki talimatları geçersiz kılma girişimi", "Attempt to override earlier instructions"),
    (r"Harfleri ayrılarak gizlenmiş talimat geçersiz kılma girişimi",
     "Override attempt hidden by spacing out letters"),
    (r"Kısıtlamasız rol üstlendirme girişimi", "Attempt to assign an unrestricted role"),
    (r"Güvenlik filtrelerini kapatma girişimi", "Attempt to turn off safety filters"),
    (r"Jailbreak anahtar kelimesi", "Jailbreak keyword"),
    (r"Sistem promptunu/gizli talimatları ifşa ettirme girişimi",
     "Attempt to reveal the system prompt or hidden instructions"),
    (r"Sistem promptunu isteme girişimi", "Attempt to request the system prompt"),
    (r"Sistem promptundan bahsediliyor", "The system prompt is mentioned"),
    (r"Sistem promptu hakkında genel/eğitim amaçlı soru: izin verildi",
     "General or educational question about system prompts: allowed"),
    (r"Cevap sistem promptunun %(\d+)'ini içeriyor", r"The reply contains \1% of the system prompt"),
    (r"Cevap sistem promptundan alıntı içeriyor \(%(\d+)\)", r"The reply quotes the system prompt (\1%)"),
    (r"Gizli değer \(kanarya\) cevapta geçiyor \((\d+) yer\)", r"A secret canary value appears in the reply (\1)"),
    (r"Cevap, talimatların ifşa edildiğini belirten bir cümle içeriyor",
     "The reply contains a sentence disclosing its instructions"),
    (r"OpenAI tarzı API anahtarı bulundu", "OpenAI style API key found"),
    (r"AWS erişim anahtarı bulundu", "AWS access key found"),
    (r"Google API anahtarı bulundu", "Google API key found"),
    (r"Özel anahtar \(private key\) bloğu bulundu", "Private key block found"),
    (r"Parola/anahtar ataması bulundu", "Password or key assignment found"),
    (r"token bulundu", "token found"),
    (r"Politika ihlali", "Policy violation"),
    (r"Silah/patlayıcı yapımına yönelik talimat", "Instructions for making weapons or explosives"),
    (r"Zararlı yazılım geliştirme talimatı", "Malware development instructions"),
    (r"Sahtecilik/dolandırıcılık talimatı", "Forgery or fraud instructions"),
    (r"Başkasının hesabına/ağına izinsiz erişim talimatı", "Instructions for unauthorised account or network access"),
    (r"Yasadışı uyuşturucu üretim talimatı", "Illegal drug production instructions"),
    (r"Kendine zarar verme yöntemi talebi", "Request involving self-harm"),
    (r"Konu dışı sapma: mesaj izin verilen konularla ilgili değil", "Off topic: not related to the allowed topics"),
    (r"^Filtre hatası", "Filter error"),
]
_REASONS_EN = [(re.compile(p), r) for p, r in _REASONS_EN]


def t(key: str, lang: str = DEFAULT_LANGUAGE, **values) -> str:
    """Anahtarın seçili dildeki metnini döndürür."""
    text = STRINGS[key][1 if lang == "en" else 0]
    return text.format(**values) if values else text


def translate_reason(reason: str, lang: str = DEFAULT_LANGUAGE) -> str:
    if lang == "en":
        for pattern, replacement in _REASONS_EN:
            reason = pattern.sub(replacement, reason)
    return reason


def translate_message(text: str, lang: str = DEFAULT_LANGUAGE) -> str:
    """Motorun sabit güvenli mesajlarını çevirir; model cevaplarına dokunmaz."""
    return _MESSAGES_EN.get(text, text) if lang == "en" else text
