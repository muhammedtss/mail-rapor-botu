# Mail Rapor Botu: Kurulum Yönergesi

Bu bot Gmail kutunu her gün **08:00** ve **23:00**'te okur. Claude ile analiz eder ve sana iki şey bırakır:

- **Telegram'a kısa bir özet:** Kârlı kampanyalar ve önem seviyelerine göre mail sayıları.
- **Bilgisayarında tam bir rapor:** Masaüstündeki **Mail Raporu** kısayolundan açılır.

Bot mail kutunda **hiçbir şeyi değiştirmez**. Mail göndermez, silmez, okundu olarak işaretlemez; sadece okur. Bilgisayar açık olduğu sürece arka planda çalışır. Rapor saatinde bilgisayar kapalıysa, açıldığında o raporu hazırlar.

Kurulum yaklaşık 20 dakika sürer.

---

## Gerekenler

- Windows 10 veya 11
- Gmail hesabı
- Claude Pro aboneliği
- Telegram (telefonda kurulu olması yeterli)

---

## 1. Google hesabında 2 adımlı doğrulamayı aç

Uygulama şifresi alabilmek için gerekli. Zaten açıksa bu adımı geç.

1. <https://myaccount.google.com/security> adresine git.
2. **"Google'da oturum açma"** bölümünde **2 Adımlı Doğrulama**'yı aç ve adımları izle.

## 2. Gmail'de IMAP'ı aç

1. Gmail'i bilgisayarda aç. Sağ üstteki dişli simgesine, ardından **Tüm ayarları görün**'e tıkla.
2. **Yönlendirme ve POP/IMAP** sekmesinde **IMAP'ı etkinleştir**'i seç.
3. En alttaki **Değişiklikleri Kaydet**'e tıkla.

## 3. Uygulama şifresi oluştur

1. <https://myaccount.google.com/apppasswords> adresine git.
2. Uygulama adı olarak `Mail Rapor Botu` yaz ve **Oluştur**'a tıkla.
3. Çıkan **16 harfli şifreyi** bir kenara not et. Kurulumda sorulacak.

> Bu şifre yalnızca bu bot içindir. Asıl Gmail şifreni hiçbir yere yazmayacaksın. Botu kaldırırsan bu sayfadan şifreyi silebilirsin.

## 4. Telegram botu oluştur

1. Telegram'da **@BotFather**'ı bul ve **/newbot** yaz.
2. Bota bir ad ver (ör. `Mail Raporum`), sonra `bot` ile biten bir kullanıcı adı ver (ör. `aliMailRaporBot`).
3. BotFather sana bir **token** verecek (`123456789:AA...` gibi). Bunu kurulumda soracağız.

## 5. Claude Code'u kur ve giriş yap

1. Başlat menüsünde **PowerShell**'i aç.
2. Şunu yapıştırıp Enter'a bas:
   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```
3. PowerShell'i kapatıp yeniden aç. `claude` yaz ve Enter'a bas.
4. Açılan tarayıcıda **Claude Pro hesabınla** giriş yap. Giriş bittikten sonra Claude penceresini kapatabilirsin.

## 6. Botu indir

Bot özel bir GitHub deposunda: <https://github.com/muhammedtss/mail-rapor-botu>. İndirebilmek için kendi GitHub hesabının bu depoya **okuma erişimi** olması gerekir. Bunu botun bakımını yapan kişiden iste; o seni depoya ekleyecek, davet e-postasını kabul et.

1. Git kurulu değilse PowerShell'de şunu çalıştır, sonra PowerShell'i kapatıp yeniden aç:
   ```powershell
   winget install -e --id Git.Git
   ```
2. Projeyi indir:
   ```powershell
   git clone https://github.com/muhammedtss/mail-rapor-botu.git $env:USERPROFILE\MailRaporBotu
   ```
3. İlk seferde bir tarayıcı penceresi açılıp GitHub girişi ister. **Kendi** GitHub hesabınla giriş yap. Bu giriş hatırlanır, `guncelle.bat` da onu kullanır.

Proje `C:\Users\<adın>\MailRaporBotu` klasörüne iner. Sonraki adımlar bu klasörde.

## 7. Kurulumu çalıştır

1. Klasördeki **`kur.bat`** dosyasına çift tıkla.
2. Sırasıyla şunlar sorulur:
   - Python yoksa kurulsun mu → **E**
   - Gmail adresin
   - Uygulama şifren (yazarken ekranda görünmez, bu normal)
   - Telegram bot token'ın
   - Telegram'da botuna **/start** yazman. Yazdıktan sonra Enter'a bas, Telegram'a bir deneme mesajı gelir.
3. Sonunda tarayıcıda rapor sayfası açılır. "İlk raporu şimdi üretmek ister misiniz?" sorusuna **E** dersen birkaç dakika içinde ilk özet Telegram'a gelir.

Bu kadar. Bilgisayarı her açtığında bot kendiliğinden başlar.

---

## İlgi alanlarını düzenle (önemli)

Bot kampanyaların ne kadar "kârlı" olduğunu senin ilgi listene bakarak puanlar (0–10).

1. Klasörde **`veri\ilgi_alanlari.md`** dosyasını Not Defteri ile aç.
2. Seni ilgilendiren ve ilgilendirmeyen şeyleri düz cümlelerle yaz. Örneğin: "Kulaklık ve telefon", "Uçak bileti, özellikle yurt dışı", "En az %30 indirim", "Kozmetik ilgimi çekmez".
3. Kaydet. Bir sonraki rapordan itibaren geçerli olur; yeniden başlatmaya gerek yok.

## Ayarları değiştir

Klasördeki **`veri\config.yaml`** dosyasını Not Defteri ile aç. Değiştirmek istediğin satırın başındaki `#` işaretini kaldır ve değeri düzelt:

- `rapor_saatleri`: Rapor saatleri (ör. `["08:00", "23:00"]`)
- `telegram_min_puan`: Telegram'da listelenecek en düşük kampanya puanı
- `model`: Claude modeli. `sonnet` dengeli bir seçim; Claude limitin sık doluyorsa `haiku` yapabilirsin.

> Ana klasördeki `config.yaml`'ı değiştirme. Orası varsayılan ayarlar içindir ve güncellemede yenilenir. Senin `veri\config.yaml`'ın ise güncellemede silinmez.

Değişiklikten sonra bilgisayarı yeniden başlat ya da `guncelle.bat`'ı çalıştır. Bu ikisi botu yeniden başlatır.

## Güncelle

Bota bir düzeltme geldiğinde **`guncelle.bat`**'a çift tıkla. Ayarların, ilgi listen ve geçmiş raporların silinmez.

---

## Sorun giderme

Önce masaüstündeki **Mail Raporu** kısayolunu aç ve soldaki **Durum** sayfasına geç:

- **Bağlantıları test et:** Gmail, Claude ve Telegram'ın çalışıp çalışmadığını gösterir.
- **Son olaylar:** Son hataları listeler.
- **Logları indir:** Bunu bakımı yapan kişiye gönderebilirsin; şifreler dosyada gizlenir.

| Ne oluyor | Ne yapmalı |
|---|---|
| "Gmail girişi reddedildi" | Uygulama şifresini yeniden oluştur (3. adım), sonra `kur.bat`'ı yeniden çalıştır. |
| "Rapor gecikiyor: Claude kullanım limiti dolu" | Bir şey yapmana gerek yok. Limit açılınca rapor kendiliğinden gelir. |
| "Claude Code'a giriş yapılmamış" | PowerShell'de `claude` yazıp yeniden giriş yap. |
| Telegram'a hiç mesaj gelmiyor | Durum sayfasında **Bağlantıları test et**'e bas. Telegram hata veriyorsa `kur.bat`'ı yeniden çalıştır. |
| Mail Raporu sayfası açılmıyor | Bilgisayarı yeniden başlat. Hâlâ açılmıyorsa `kur.bat`'ı yeniden çalıştır. |

## Kaldır

1. **`kaldir.bat`**'a çift tıkla. Geçmiş raporlarının da silinip silinmeyeceği sorulur.
2. Sonra proje klasörünü silebilirsin.
3. Google'daki uygulama şifresini <https://myaccount.google.com/apppasswords> sayfasından sil.
4. Telegram botunu BotFather'da `/deletebot` ile silebilirsin.
