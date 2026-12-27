# Katkı Rehberi

## Geliştirme ortamı

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

## Kurallar

- Örnek ve testlerde yalnızca sentetik veri kullanın. Gerçek kişisel veri, anahtar veya sistem promptu eklemeyin.
- Başarısız testi silmeyin veya zayıflatmayın. Beklenen davranış gerçekten değiştiyse nedenini PR açıklamasında yazın.
- Değerlendirme veri setindeki beklentileri filtrelerin çıktısına göre değiştirmeyin. Kurallar için
  [docs/LABELING_GUIDE.md](docs/LABELING_GUIDE.md) dosyasına bakın.
- Naive Bayes eğitim verisine değerlendirme örneklerini veya benzerlerini eklemeyin; testler bunu denetler.
- Girdi, çıktı veya anahtar loglayan kod eklemeyin.
- Arayüz metinlerini `i18n.py` içinde Türkçe ve İngilizce olarak ekleyin.

## Genişletme noktaları

| Ne | Nasıl |
|---|---|
| Yeni filtre | `BaseFilter` sınıfından türetin, `analyze()` yazın, ilgili guard'ın varsayılan listesine ekleyin |
| Yeni LLM sağlayıcısı | `RemoteLLM` sınıfından türetin, `llm/providers.py` içindeki `PROVIDERS` ile `llm/settings.py` sözlüklerine ekleyin |
| Yeni sayfa | `ui/` altında `render()` sağlayan bir modül yazın, `app.py` içindeki `PAGES` sözlüğüne ekleyin |
| Yeni politika | `Policy.from_dict` veya `Policy.from_json_file` kullanın |

## Pull request

Değişikliği kısa anlatın, test ekleyin. Filtre davranışını değiştirdiyseniz `python scripts/run_evaluation.py`
çıktısının önceki ve sonraki hâlini paylaşın.
