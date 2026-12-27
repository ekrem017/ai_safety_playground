# Değişiklik Günlüğü

Biçim [Keep a Changelog](https://keepachangelog.com/), sürümleme [Semantic Versioning](https://semver.org/) kurallarını izler.

## [1.0.0] - 2026-12-27

### Eklendi
- Evaluation, Benchmark, History ve Documentation sayfaları; üstte kompakt gezinme
- 204 kayıtlık etiketli değerlendirme veri seti ve etiketleme rehberi
- İkili metrikler, üç sınıflı Confusion Matrix, kategori/filtre/dil kırılımları, güven aralıkları
- Gecikme ölçümü ve kural tabanlı ile Naive Bayes karşılaştırması
- Metin içermeyen oturum geçmişi; bütün raporlar için JSON ve CSV
- İsteğe bağlı Gemini ve OpenAI istemcileri, onay kutusu, `.env` ve Streamlit Secrets desteği
- Türkçe ve İngilizce arayüz
- GitHub Actions, SECURITY, CONTRIBUTING, komut satırı betikleri

### Değişti
- Prompt Injection Filter: rol değiştirme, filtre kapatma, gömülü talimat ve harfleri ayrılmış yazım kalıpları;
  öğrenme amaçlı alıntılarda düşük risk
- Bütün filtreler görünmeyen karakter, tam genişlikli harf/rakam, ayrık Unicode ve benzer görünümlü harflere dayanıklı
- PII Filter: fazladan boşluklu IBAN ve kart, aralıklı T.C. kimlik numarası
- Leakage Filter: "sistem mesajı", "yönerge", "system message" ifadeleri
- Örnek bankacılık politikasına İngilizce anahtar kelimeler
- Naive Bayes eğitim verisi 26'dan 160 cümleye çıkarıldı ve dengelendi
- `app.py` sayfa modüllerine ayrıldı; etiketlerdeki zorunlu büyük harf kaldırıldı (Türkçe i/ı hatası)
- En düşük Streamlit sürümü 1.56

### Düzeltildi
- Dar ekranda üst çubuğun gezinmeye tıklamayı engellemesi

## [0.3.0] - 2026-12-26
- Streamlit arayüzü ve Arayüz V2 sadeleştirmesi

## [0.2.0] - 2026-12-26
- PII, Toxicity, Leakage ve Policy filtreleri, uçtan uca pipeline

## [0.1.0]
- Veri şemaları, Mock LLM ve guard altyapısı
