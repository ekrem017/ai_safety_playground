# AI Output Safety Playground

Bir yapay zekâ modelinin girdisini (Input Guard) ve çıktısını (Output Guard)
güvenlik filtrelerinden geçiren, çevrimdışı çalışabilen bir oyun alanı.

```
Prompt → INPUT GUARD → (BLOCK ise dur) → MOCK LLM → ham çıktı → OUTPUT GUARD → kullanıcı
```

## Kurulum

```bash
pip install -r requirements.txt
```

## Çalıştırma

```bash
python scripts/demo_week1.py     # Hafta 1 terminal demosu
python -m pytest -q              # Tüm testler
```

## Klasör yapısı

```
src/safety_playground/
├── schemas.py         # Action, FilterResult, GuardResult
├── config.py          # Eşikler (BLOCK >= 0.8, MASK >= 0.4)
├── base_filter.py     # BaseFilter: süre ölçümü, karar, hata yönetimi
├── mock_llm.py        # Çevrimdışı sahte model
├── guards/            # BaseGuard, InputGuard, OutputGuard
└── filters/           # Filtreler (Hafta 1'de yalnızca örnek filtreler)
scripts/demo_week1.py
tests/
```

## Yeni filtre ekleme

`BaseFilter`'dan türet, `name` ve `analyze()` yaz, guard'a ekle:

```python
class MyFilter(BaseFilter):
    name = "Benim Filtrem"
    def analyze(self, text):
        return Analysis(risk_score=0.0)

OutputGuard().add_filter(MyFilter())
```

## Durum

- Hafta 1: altyapı, şemalar, Mock LLM, Input Guard, Output Guard ✅
- Hafta 2: dört güvenlik filtresi ve pipeline (sırada)
- Hafta 3: Streamlit arayüzü
- Hafta 4: test veri seti, performans analizi, rapor
