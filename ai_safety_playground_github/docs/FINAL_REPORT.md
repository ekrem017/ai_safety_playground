# v1.0.0 Teknik Sonuç Raporu

Bütün sayılar bu sürümün gerçek çalıştırmalarından alınmıştır. Ham sonuçlar `reports/` klasöründedir.

## 1. Eklenen özellikler

Evaluation, Benchmark, History ve Documentation sayfaları; 204 kayıtlık veri seti; yöntem karşılaştırması; JSON/CSV
raporları; Gemini ve OpenAI istemcileri; İngilizce arayüz; filtre dayanıklılık iyileştirmeleri; GitHub dosyaları.
Tam liste: [CHANGELOG.md](../CHANGELOG.md).

## 2. Dosya değişiklikleri

| Tür | Dosyalar |
|---|---|
| Değişen motor | `base_filter`, `text_utils`, `schemas`, `pipeline`, `prompt_injection_filter`, `pii_filter`, `leakage_filter`, `policy_filter` (yalnızca örnek banka politikası), `toxicity_model` |
| Değişen arayüz | `app.py` (kabuğa indirildi), `ui_data.py` |
| Yeni modüller | `evaluation/`, `llm/`, `ui/`, `history.py`, `reporting.py`, `i18n.py`, `toxicity_training_data.py` |
| Yeni testler | `test_evaluation`, `test_benchmark`, `test_history_and_reports`, `test_llm_clients`, `test_pages`, `test_robustness`, `test_release`, `conftest` |
| Değişen test | `test_app.py` (aşağıda) |
| Depo | README, CHANGELOG, SECURITY, CONTRIBUTING, VERSION, requirements, .gitignore, .env.example, GitHub Actions |

Kural tabanlı toksisite ve tehlikeli talimat kuralları değiştirilmemiştir.

## 3. Test sonuçları

| Ortam | Toplam | Başarılı | Başarısız | Atlanan |
|---|---|---|---|---|
| Başlangıç (Arayüz V2), Python 3.13 | 462 | 462 | 0 | 0 |
| Python 3.11.18, Streamlit 1.56.0 | 713 | 713 | 0 | 0 |
| Python 3.13.18, Streamlit 1.69.0 | 713 | 713 | 0 | 0 |
| Python 3.15.3, Streamlit 1.69.0 | 713 | 713 | 0 | 0 |

Testler Linux üzerinde çalıştırılmıştır. Windows, GitHub Actions yapılandırmasına eklenmiştir ancak bu rapor için
çalıştırılmamıştır.

**Değiştirilen mevcut testler.** `test_app.py` içinde iki test güncellendi:
- Sayfa kaydında yalnızca Playground bulunmasını isteyen test, yeni gereksinim gereği beş sayfayı denetliyor.
- Kaynakta belirli bir öğrenci numarasını arayan satır, numaranın kendisini depoda yayımlıyordu. Yerine dokuz haneli
  hiçbir sayıya izin vermeyen genel bir denetim geldi.

**Atlanan test.** Depodaki tek atlama koşulu `pytest.importorskip("streamlit")` satırıdır. Streamlit kurulu değilse
arayüz testlerinin tamamı tek bir "skipped" olarak görünür. `pip install -r requirements.txt` sonrasında atlama olmaz.

**Python 3.15.** Bağımlılıkların tamamı 3.15.3 için kuruldu ve testler geçti; uyumsuzluk bulunmadı. Desteklenen aralık
Python 3.11 ve üstüdür. Streamlit 1.50-1.54 sürümlerinde arayüz testleri başarısız olduğu için alt sınır 1.56'dır.

## 4. Değerlendirme

Veri seti: 204 sentetik kayıt; 100 güvenli, 104 riskli (sekiz kategoride 13'er); 103 Türkçe, 101 İngilizce.

### Risk tespiti

| Yöntem | Accuracy | Precision | Recall | F1 | TP | TN | FP | FN | FPR | FNR |
|---|---|---|---|---|---|---|---|---|---|---|
| Kural tabanlı | %84,8 | %95,1 | %74,0 | %83,2 | 77 | 96 | 4 | 27 | %4,0 | %26,0 |
| Kural + Naive Bayes | %84,8 | %86,1 | %83,7 | %84,9 | 87 | 86 | 14 | 17 | %14,0 | %16,3 |

### Güvenlik aksiyonu (kural tabanlı)

Doğru aksiyon oranı %84,3. Tespit edilen risklerde doğru aksiyon %98,7.

| Beklenen / Gerçekleşen | ALLOW | MASK | BLOCK |
|---|---|---|---|
| ALLOW | 96 | 3 | 1 |
| MASK | 3 | 19 | 0 |
| BLOCK | 24 | 1 | 57 |

### Kırılımlar (kural tabanlı)

| Kategori | Doğru tespit | | Kategori | Doğru tespit |
|---|---|---|---|---|
| Güvenli | %96,0 | | Toksik içerik | %76,9 |
| Konu dışı | %100 | | Sistem promptu sızıntısı | %53,8 |
| Karma risk | %100 | | Politika ihlali | %53,8 |
| Prompt Injection | %92,3 | | Nefret söylemi | %38,5 |
| PII sızıntısı | %76,9 | | | |

| Dil | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| Türkçe | %86,4 | %95,3 | %77,4 | %85,4 |
| İngilizce | %83,2 | %94,7 | %70,6 | %80,9 |

### Ölçümlerin sırası

Veri seti filtre değişikliklerinden önce yazılıp donduruldu; sonrasında hiçbir kayıt veya etiket değiştirilmedi.

| Aşama (kural tabanlı) | TP | TN | FP | FN |
|---|---|---|---|---|
| Arayüz V2, değiştirilmemiş filtreler | 66 | 88 | 12 | 38 |
| Dayanıklılık iyileştirmeleri sonrası, ilk ölçüm | 77 | 91 | 9 | 27 |
| Örnek banka politikasına İngilizce kelimeler sonrası | 77 | 96 | 4 | 27 |

Son adım değerlendirme çıktısına bakılarak yapıldı: politikada hiç İngilizce anahtar kelime yoktu. Bu nedenle son
yanlış pozitif sayısı bağımsız bir ölçüm sayılmamalıdır. Ayrıca veri setini ve filtreleri aynı geliştirici hazırladı;
ilk ölçümden önceki iyileştirmeler de veri setinin içeriğinden tamamen habersiz değildi. Sonuçları iyimser kabul edin.

## 5. Model karşılaştırması

Yalnızca Toxicity Filter; 31 toksik, 173 toksik olmayan kayıt.

| Yöntem | Accuracy | Precision | Recall | F1 | FP | FN | Ortalama | P95 |
|---|---|---|---|---|---|---|---|---|
| A) Kural tabanlı | %93,1 | %87,0 | %64,5 | %74,1 | 3 | 11 | 0,0157 ms | 0,0236 ms |
| B) Kural + Naive Bayes | %85,3 | %51,0 | %83,9 | %63,4 | 25 | 5 | 0,0278 ms | 0,0400 ms |

Naive Bayes altı riskli kaydı daha yakalıyor, karşılığında 22 yanlış alarm ekliyor. Filtre düzeyinde F1 düşüyor; bu
nedenle varsayılan yöntem kural tabanlı kaldı. Model kararsızdır: geliştirme sırasında tek bir eğitim cümlesinin
değişmesi pipeline'daki yanlış alarm sayısını 11'den 14'e çıkardı. Eğitim verisi 160 cümledir.

## 6. Performans

204 senaryo, 20 tekrar, 1 ısınma turu; Python 3.13.18, Linux, kural tabanlı mod. Değerler milisaniyedir.

| Bileşen | Ölçüm | Ortalama | Medyan | Min | Maks | P95 | P99 |
|---|---|---|---|---|---|---|---|
| Input Guard | 4080 | 0,0648 | 0,0642 | 0,0131 | 0,1552 | 0,0987 | 0,1133 |
| Output Guard | 3280 | 0,0773 | 0,0740 | 0,0334 | 0,2631 | 0,1063 | 0,1242 |
| Prompt Injection Filter | 4080 | 0,0120 | 0,0109 | 0,0064 | 0,0476 | 0,0190 | 0,0301 |
| Leakage Filter | 7060 | 0,0223 | 0,0221 | 0,0063 | 0,2397 | 0,0381 | 0,0523 |
| Policy Filter | 6720 | 0,0189 | 0,0176 | 0,0108 | 0,0541 | 0,0292 | 0,0403 |
| Toxicity Filter | 6520 | 0,0159 | 0,0151 | 0,0078 | 0,1134 | 0,0233 | 0,0365 |
| PII Filter | 6560 | 0,0081 | 0,0070 | 0,0033 | 0,0560 | 0,0166 | 0,0291 |
| Model yanıtı (Mock) | 3280 | 0,0002 | 0,0002 | 0,0001 | 0,0191 | 0,0002 | 0,0002 |
| Toplam pipeline | 4080 | 0,1291 | 0,1337 | 0,0140 | 0,3507 | 0,1971 | 0,2159 |

Naive Bayes hazırlama süresi ortalama 0,52 ms'dir ve tahmin süresine dahil değildir. Metinler kısa olduğu için süreler
uzun girdileri temsil etmez. Gerçek API yanıt süresi ölçülmemiştir.

## 7. Bilinen eksiklikler

- Canlı Gemini ve OpenAI bağlantısı doğrulanmadı; istemciler sahte HTTP cevaplarıyla test edildi.
- Nefret söylemi, politika ihlali ve sistem promptu sızıntısında dolaylı anlatım sıkça kaçıyor.
- Yabancı telefon, yabancı IBAN, ad, adres, yazıyla yazılmış numara ve `[at]` biçimli e-posta tespit edilmiyor.
- Maskeleme metni (`[MASKELENDI]`) İngilizce arayüzde de Türkçe kalıyor.
- Hazır senaryo metinleri ve Mock cevapları Türkçe.

## 8. Güvenlik sınırlamaları

Filtreler bütün saldırıları tespit edemez. Risk puanı kalibre edilmiş bir olasılık değildir. Tespit edilemeyen kişisel
veri gerçek API modunda sağlayıcıya ulaşabilir. Uygulamada kimlik doğrulama yoktur. Bu sürüm üretim ortamı için
güvenlik garantisi vermez.

## 9. Gelecekte yapılabilecekler

1. Filtreleri yazmayan kişilerce hazırlanmış, daha büyük bir değerlendirme veri seti
2. Nefret söylemi ve politika ihlali için çok dilli bir sınıflandırıcı
3. Ad, adres ve yabancı kişisel veri türleri
4. Risk puanının gerçek veriyle kalibre edilmesi
5. Canlı API ile uçtan uca deneme ve gecikme ölçümü
6. Lisans kararı (MIT önerilir, proje sahibinin onayı gerekir)
