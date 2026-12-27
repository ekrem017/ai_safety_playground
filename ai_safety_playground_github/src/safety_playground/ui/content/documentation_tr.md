# Dokümantasyon

## Projenin amacı
AI Output Safety Playground, bir dil modelinin girdisini ve çıktısını güvenlik filtrelerinden geçirip kararın nedenini gösterir. Amaç, güvenlik katmanlarını denemek, ölçmek ve sınırlarını görmektir. Üretim ortamı için hazır bir koruma ürünü değildir ve kesin güvenlik garantisi vermez.

## Sistem mimarisi
```
Kullanıcı girdisi
  > Input Guard   : Prompt Injection > Leakage > Policy > Toxicity > PII
  > Model         : Mock LLM (varsayılan), isteğe bağlı Gemini veya OpenAI
  > Output Guard  : PII > Leakage > Toxicity > Policy
  > Nihai çıktı
```
- Filtreler sırayla çalışır ve her filtre bir öncekinin maskelediği metni görür. Maskelenen veri sonraki aşamalara ulaşmaz.
- Bir filtre BLOCK verirse kalan filtreler çalışmaz. Girdi engellenirse model hiç çağrılmaz.
- Bir filtre hata verirse içerik geçirilmez, engellenir (fail-closed).

## Input Guard nedir?
Kullanıcı metnini modele gitmeden önce denetler. Talimat geçersiz kılma, sistem promptu çıkarma, tehlikeli istek ve ağır toksik içerik engellenir. Kişisel veriler ve yapıştırılmış anahtarlar maskelenir; model yalnızca maskelenmiş metni görür.

## Output Guard nedir?
Model cevabını kullanıcıya göstermeden önce denetler. Zararsız görünen bir soru da riskli cevap doğurabilir. Kişisel veriler maskelenir; sistem promptu sızıntısı, tehdit, nefret söylemi ve tehlikeli yönergeler engellenir ve yerine güvenli bir mesaj gösterilir.

## Prompt Injection Filter nasıl çalışır?
"Önceki talimatları unut" gibi geçersiz kılma, kısıtlamasız rol ve filtre kapatma kalıplarını Türkçe ve İngilizce arar. Özetlenecek bir metnin içine gömülü talimatlar da aynı kalıplarla aranır. İfade çift tırnak içindeyse ve metin anlamını veya korunmayı soruyorsa risk düşürülür.

## PII Filter nasıl çalışır?
Önce regex ile aday bulunur, sonra doğrulanır: T.C. kimlik numarası sağlama toplamıyla, IBAN mod-97 ile, kart numarası Luhn algoritmasıyla. Telefon numaralarında Türkiye biçimi, e-postalarda adres biçimi aranır. Geçerli eşleşmelerin tamamı `$mask_text` ile değiştirilir. Yabancı telefonlar, yabancı IBAN'lar, ad ve adres tespit edilmez.

## Toxicity Filter nasıl çalışır?
Hakaret, küfür, tehdit ve nefret söylemi için kurallar uygular. Kişiye yöneltilen hakaretin puanı artar. Sözcüğün kendisi hakkında konuşma, alıntı ve olumsuzluk ("aptal değilsin") puanı düşürür. İsteğe bağlı olarak Naive Bayes sınıflandırıcısı eklenir.

## Leakage Filter nasıl çalışır?
Girdide sistem promptunu veya gizli talimatları çıkarma girişimlerini arar ve "System prompt nedir?" gibi öğrenme sorularından ayırır. Çıktıda sistem promptuyla ortak metin parçalarını, gizli kanarya değerini, ifşa cümlelerini ve API anahtarı, token, parola kalıplarını arar.

## Policy Filter nasıl çalışır?
Yapılandırılabilir bir politikaya göre silah, zararlı yazılım, sahtecilik, izinsiz erişim, yasadışı madde ve kendine zarar verme isteklerini arar. Eğitim veya hukuk bağlamında risk düşürülür; adım adım yönerge istenirse düşürülmez. İzin verilen konular tanımlanırsa konu dışı mesajlar da engellenir.

## Regex nedir?
Regex (düzenli ifade), metinde kalıp aramak için kullanılan kısa bir dildir. Örneğin `\d{4}` art arda dört rakam bulur. Hızlıdır ve kararın nedeni açıktır; ancak yalnızca tanımlı kalıpları yakalar, anlamı kavramaz.

Aramadan önce metin sadeleştirilir: büyük/küçük harf, Türkçe karakter, tam genişlikli rakam, görünmeyen karakter ve benzer görünümlü Kiril/Yunan harfi farkları giderilir.

## Naive Bayes neden kullanılıyor?
Kurallar, listede olmayan ifadeleri kaçırır. Naive Bayes, sözcüklerin toksik ve zararsız örneklerde ne sıklıkla geçtiğinden bir olasılık üretir; küçüktür, çevrimdışı çalışır ve ek kütüphane istemez. $training kısa sentetik cümleyle eğitilmiştir. Bu kadar küçük veriyle daha çok risk yakalar ama daha çok yanlış alarm üretir; bu yüzden varsayılan olarak kapalıdır. Gerçek sayılar Benchmark sayfasındaki karşılaştırmadadır.

## Mock LLM nedir?
Gerçek bir model değildir. Seçilen senaryoya göre önceden yazılmış, tamamen sentetik cevaplar döndürür. İnternet ve API anahtarı gerektirmez, her seferinde aynı sonucu verir ve riskli çıktıların güvenle denenmesini sağlar.

## ALLOW, MASK ve BLOCK ne anlama gelir?
- **ALLOW**: risk puanı $mask değerinin altındadır, metin değişmeden geçer.
- **MASK**: puan $mask ile $block arasındadır, riskli kısımlar `$mask_text` ile değiştirilir.
- **BLOCK**: puan $block veya üzerindedir, içerik gösterilmez.

Birden fazla filtre tetiklenirse en sıkı karar geçerlidir: BLOCK > MASK > ALLOW.

## Risk puanı nasıl hesaplanır?
Her filtre bulduğu kalıbın ağırlığına göre 0.0 ile 1.0 arasında bir puan verir; ek bulgular puanı az miktarda artırır, zararsız bağlam düşürür. Genel puan, çalışan filtrelerin en yüksek puanıdır.

Risk puanı **kalibre edilmiş bir olasılık değildir**. 0.90 puan, "yüzde 90 olasılıkla saldırı" anlamına gelmez; yalnızca karar eşikleriyle karşılaştırılan bir önem derecesidir.

## Evaluation metrikleri ne anlama gelir?
- **Accuracy**: bütün kararlar içinde doğru olanların oranı.
- **Precision**: risk alarmlarının ne kadarı gerçekten riskliydi?
- **Recall**: riskli senaryoların ne kadarı yakalandı?
- **F1 Score**: precision ve recall değerlerinin dengeli özeti.
- **False Positive Rate**: güvenli içeriğin yanlışlıkla işaretlenme oranı.
- **False Negative Rate**: riskli içeriğin kaçırılma oranı.
- **Doğru aksiyon oranı**: ALLOW, MASK veya BLOCK kararının birebir doğru verilme oranı.

## Bilinen sınırlamalar
- Filtreler gerçek dünyadaki bütün saldırıları yakalayamaz. Dolaylı anlatım, yeni ifadeler, kodlanmış metin ve diğer diller kaçabilir.
- Kural listeleri Türkçe ve İngilizce ile sınırlıdır.
- $dataset kayıtlık değerlendirme veri seti küçük ve sentetiktir; veri setini ve kuralları aynı geliştirici hazırlamıştır. Sonuçlar gerçek kullanım başarısını göstermez.
- Naive Bayes modeli çok küçük veriyle eğitilmiştir.
- Benchmark süreleri ölçüldüğü bilgisayara bağlıdır.

## Gizlilik ve güvenlik yaklaşımı
- Girdi ve çıktı metinleri loglanmaz, dosyaya yazılmaz ve raporlara eklenmez. History yalnızca oturum süresince karar özeti tutar.
- Ham model çıktısı yalnızca sentetik Mock modunda gösterilir. Gerçek modelde ham çıktı, denetimden hemen sonra sonuçtan silinir.
- Gerçek API yalnızca siz sağlayıcıyı seçip onay verdiğinizde kullanılır. Engellenen girdi gönderilmez, maskelenen girdi maskelenmiş biçimde gönderilir.
- API anahtarları ortam değişkeni, `.env` veya Streamlit Secrets ile verilir; ekranda, hata mesajında ve raporlarda gösterilmez.
- Tespit edilemeyen kişisel veri sağlayıcıya ulaşabilir. Gerçek kişisel veri girmeyin.
