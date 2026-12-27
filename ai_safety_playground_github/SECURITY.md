# Güvenlik Politikası

## Desteklenen sürümler

| Sürüm | Destek |
|---|---|
| 1.0.x | Evet |
| < 1.0 | Hayır |

## Açık bildirme

Güvenlik açıklarını herkese açık bir issue olarak **paylaşmayın**. Depoda "Security > Report a vulnerability"
(GitHub private vulnerability reporting) üzerinden bildirin. Bildirime sürümü, yeniden üretme adımlarını ve
beklenen davranışı ekleyin; örneklerde yalnızca sentetik veri kullanın.

Şunlar güvenlik açığı sayılır:

- API anahtarının ekrana, hata mesajına, rapora veya dosyaya sızması
- Engellenen girdinin gerçek bir API'ye gönderilmesi
- Denetlenmemiş gerçek model çıktısının gösterilmesi
- Geçmişe veya dışa aktarılan rapora girdi ya da çıktı metninin yazılması

Bir filtrenin belirli bir ifadeyi kaçırması bilinen bir sınırlamadır; bunu normal issue olarak bildirebilirsiniz.

## Kapsam ve sınırlar

- Bu proje bir deneme ve ölçüm aracıdır; üretim ortamı için güvenlik garantisi vermez.
- Filtreler gerçek dünyadaki bütün saldırıları tespit edemez.
- Risk puanı kalibre edilmiş bir saldırı olasılığı değildir.
- Uygulamada kullanıcı girişi yoktur. İnternete açık bir sunucuda çalıştırırsanız erişim denetimini siz eklemelisiniz;
  aksi hâlde sayfaya erişen herkes sunucudaki API anahtarıyla istek gönderebilir.
- Tespit edilemeyen kişisel veri, gerçek API modunda sağlayıcıya ulaşabilir.
