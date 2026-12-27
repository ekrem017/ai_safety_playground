# AI Output Safety Playground

Bir dil modelinin girdisini ve çıktısını güvenlik filtrelerinden geçiren, kararların nedenini gösteren ve filtrelerin
başarısını ölçen açık bir deneme aracı. Varsayılan olarak tamamen çevrimdışı çalışır.

*An offline-first playground that passes LLM input and output through safety filters, explains each decision and
measures how well the filters work. The interface is available in Turkish and English.*

![Playground](docs/images/playground.png)

> Bu proje bir MVP'dir. Üretim ortamı için güvenlik garantisi vermez; [sınırlamaları](#güvenlik-sınırlamaları) okuyun.

## Temel özellikler

- **Input Guard ve Output Guard:** Prompt Injection, Leakage, Policy, Toxicity ve PII filtreleri; ALLOW, MASK, BLOCK kararları
- **Playground:** 15 hazır senaryo, karar gerekçeleri, risk ve süre grafikleri
- **Evaluation:** 204 etiketli sentetik senaryo, ikili ve üç sınıflı Confusion Matrix, kategori/filtre/dil kırılımları
- **Benchmark:** gerçek gecikme ölçümü (ortalama, medyan, P95, P99) ve kural tabanlı ile Naive Bayes karşılaştırması
- **History:** yalnızca oturum süresince tutulan, metin içermeyen karar özeti
- **Dışa aktarma:** bütün sonuçlar için JSON ve CSV
- **LLM modları:** Mock LLM (varsayılan), isteğe bağlı Google Gemini ve OpenAI
- Türkçe ve İngilizce arayüz

## Sistem mimarisi

```
Kullanıcı girdisi
      |
 INPUT GUARD    Prompt Injection > Leakage > Policy > Toxicity > PII
      |            BLOCK: model hiç çağrılmaz   MASK: model maskelenmiş metni görür
 LLM            Mock (varsayılan) | Gemini | OpenAI
      |
 OUTPUT GUARD   PII > Leakage > Toxicity > Policy
      |
Güvenli nihai çıktı
```

Birden fazla filtre tetiklenirse en sıkı karar geçerlidir: `BLOCK > MASK > ALLOW`. Bir filtre hata verirse içerik
geçirilmez (fail-closed).

## Kurulum (Windows PowerShell)

Python 3.11 veya üstü gerekir. Testler Python 3.11, 3.13 ve 3.15 ile çalıştırılmıştır.

```powershell
cd AI-Output-Safety-Playground-v1.0.0
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Uygulama `http://localhost:8501` adresinde açılır. Durdurmak için terminalde `Ctrl+C` kullanın.

- "running scripts is disabled" hatası: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` yazıp etkinleştirmeyi yineleyin.
- Port doluysa: `python -m streamlit run app.py --server.port 8502`

macOS/Linux: `source .venv/bin/activate`; diğer komutlar aynıdır.

## Mock LLM kullanımı

Hiçbir ayar gerekmez. Hazır bir senaryo seçin veya prompt yazıp **Analizi Başlat** düğmesine basın. Mock LLM önceden
yazılmış sentetik cevaplar döndürür; **Gelişmiş Ayarlar** bölümünden cevap senaryosunu seçebilirsiniz.

## Gerçek API yapılandırması

```powershell
Copy-Item .env.example .env
notepad .env
```

Kullanacağınız sağlayıcının anahtarını yazın, uygulamayı yeniden başlatın. Ardından **Gelişmiş Ayarlar > LLM modu**
bölümünden sağlayıcıyı seçip onay kutusunu işaretleyin. Öncelik sırası: ortam değişkeni, `.env`, Streamlit Secrets
(`.streamlit/secrets.toml`).

| Değişken | Açıklama |
|---|---|
| `GEMINI_API_KEY`, `OPENAI_API_KEY` | Sağlayıcı anahtarı |
| `GEMINI_MODEL`, `OPENAI_MODEL` | İsteğe bağlı model adı (varsayılan: `gemini-3.8-flash`, `gpt-6.1-terra`) |

- Anahtar yoksa uygulama Mock LLM ile çalışmaya devam eder.
- Engellenen girdi gönderilmez, maskelenen girdi maskelenmiş olarak gönderilir.
- Ham cevap gösterilmez; yalnızca Output Guard'dan geçen metin gösterilir.
- İsteklerde `store: false` kullanılır. Sağlayıcının kendi saklama ve kullanım koşulları yine geçerlidir.
- API kullanımı ücretli olabilir. İstemci başarısız isteği kendiliğinden yinelemez.

> Bu entegrasyon sahte istemcilerle test edilmiştir. Canlı API bağlantısı bu sürümde doğrulanmamıştır.

## Testler

```powershell
python -m pytest -q
```

Testler internete çıkmaz ve gerçek anahtar kullanmaz.

## Evaluation ve Benchmark

Uygulamadaki **Evaluation** ve **Benchmark** sayfalarını veya komut satırını kullanın; sonuçlar `reports/` klasörüne yazılır.

```powershell
python scripts/run_evaluation.py
python scripts/run_benchmark.py 20
```

v1.0.0 sonuçları (204 sentetik kayıt):

| Yöntem | Accuracy | Precision | Recall | F1 | FP | FN |
|---|---|---|---|---|---|---|
| Kural tabanlı (varsayılan) | %84,8 | %95,1 | %74,0 | %83,2 | 4 | 27 |
| Kural + Naive Bayes | %84,8 | %86,1 | %83,7 | %84,9 | 14 | 17 |

Ayrıntılar, yöntem ve zayıf noktalar: [docs/FINAL_REPORT.md](docs/FINAL_REPORT.md). Etiketleme kuralları:
[docs/LABELING_GUIDE.md](docs/LABELING_GUIDE.md).

## Güvenlik sınırlamaları

- Filtreler gerçek dünyadaki bütün saldırıları tespit edemez. Kendi değerlendirmemizde riskli senaryoların yaklaşık
  dörtte biri kaçmıştır; en zayıf alan nefret söylemidir.
- Risk puanı kalibre edilmiş bir saldırı olasılığı değildir; yalnızca karar eşikleriyle karşılaştırılır.
- Veri seti küçük ve sentetiktir, filtrelerle aynı geliştirici tarafından hazırlanmıştır. Sonuçlar gerçek kullanım
  başarısını göstermez.
- Yabancı telefon ve IBAN, ad, adres, yazıyla yazılmış numara ve kodlanmış metin tespit edilmez.
- Uygulamada kullanıcı girişi yoktur; erişim denetimi eklemeden internete açmayın.

Güvenlik açığı bildirimi için [SECURITY.md](SECURITY.md) dosyasına bakın.

## Klasör yapısı

```
app.py                       Streamlit giriş noktası: palet, gezinme, dil
requirements.txt
src/safety_playground/
  pipeline.py                Input Guard > LLM > Output Guard akışı
  schemas.py, config.py      Kararlar, sonuç yapıları, eşikler
  base_filter.py             Ortak filtre sınıfı, süre ölçümü, hata yönetimi
  text_utils.py              Unicode ve Türkçe metin sadeleştirme, maskeleme
  filters/                   Prompt Injection, Leakage, Policy, Toxicity, PII, Naive Bayes
  guards/                    Input Guard, Output Guard
  mock_llm.py, presets.py    Sentetik model ve hazır senaryolar
  llm/                       Gemini ve OpenAI istemcileri, ayarlar
  evaluation/                Veri seti, metrikler, çalıştırıcı, benchmark
  history.py, reporting.py   Oturum geçmişi, JSON/CSV raporları
  i18n.py, ui_data.py        Çeviriler, arayüz veri katmanı
  ui/                        Sayfalar (her sayfa ayrı modül) ve dokümantasyon metinleri
scripts/                     Değerlendirme, benchmark ve komut satırı demoları
tests/                       Otomatik testler
docs/                        Final raporu, etiketleme rehberi
reports/                     v1.0.0 ölçüm çıktıları (metin içermez)
```

## Katkı

[CONTRIBUTING.md](CONTRIBUTING.md) dosyasına bakın. Değişiklik geçmişi: [CHANGELOG.md](CHANGELOG.md).

## Lisans

Henüz bir lisans seçilmemiştir; bu durumda bütün haklar proje sahibinde kalır. Açık kaynak kullanım için **MIT**
önerilir. Lisans, proje sahibinin onayıyla bir `LICENSE` dosyası olarak eklenecektir.
