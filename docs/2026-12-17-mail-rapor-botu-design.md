# Mail Rapor Botu — Tasarım

Tarih: 2026-12-17

## Amaç ve neden

Bir arkadaşın Gmail kutusunu günde iki kez okuyup Claude Code ile analiz eden ve rapor
veren bir bot. Arkadaşın asıl derdi: maillere gömülen **kendisi için gerçekten kârlı
kampanyaları** kaçırmamak. Diğer mailler için önem seviyesine göre bir döküm yeterli.

Bot, kullanıcının (geliştiricinin) bilgisayarında değil **arkadaşın Windows
bilgisayarında** çalışacak; bu yüzden kurulumu tek bir betik + Türkçe yönergeyle
yapılabilir olmalı ve parçaları (mail kaynağı, beyin, bildirim) birbirinden bağımsız
değiştirilebilir olmalı.

## Hedefler

- Gmail'deki yeni mailleri her gün **08:00** ve **23:00**'te analiz edip rapor üretmek.
- Kampanya maillerini arkadaşın ilgi listesine göre **kârlılık** açısından puanlamak ve
  raporun en üstüne koymak.
- Diğer mailleri önem seviyelerine ayırmak: **Acil**, **Cevap bekliyor**, **Bilgi**,
  **Reklam / önemsiz**.
- Raporu iki yerden sunmak:
  1. **Bilgisayardaki arayüz** (yerel web sayfası): kampanya kartları, seviye özetleri,
     her seviyede "tümünü göster" ile mail listesinin açılması, geçmiş raporlar.
  2. **Telegram bildirimi**: rapor hazır olunca kısa bir özet mesajı.
- Bilgisayar açılınca kendiliğinden başlamak, açık kaldığı sürece arka planda çalışmak.
- Bilgisayar rapor saatinde kapalıysa, açıldığında kaçırılan raporu hemen üretmek.

## Hedef olmayanlar

- Mail göndermek, cevaplamak, silmek, etiketlemek, okundu işaretlemek. Bot **salt okur**.
- Telefondan tam rapor görüntüleme (Telegram yalnızca özet; tam rapor bilgisayarda).
- Birden fazla kullanıcı / birden fazla mail hesabı (yapı izin verir ama şimdilik tek hesap).
- Linux/Mac kurulumu (kod taşınabilir kalır ama kurulum betiği yalnızca Windows).

## Anti-hedefler (çalışsa bile başarısızlık sayılır)

- Bir mailin içindeki metin botu bir eyleme yönlendirebiliyorsa (prompt injection).
- Mail içerikleri bilgisayar dışına Claude dışında bir yere (Telegram dahil, özet hariç)
  çıkıyorsa.
- Bot arkadaşın kutusunda bir şeyi değiştiriyorsa (okundu işareti dahil).
- Bir hata sessizce yutuluyor, rapor gelmiyor ve kimse fark etmiyorsa.
- Kurulum, arkadaşın kod düzenlemesini gerektiriyorsa.

## Kısıtlar

- Cihaz: Windows 10/11. Python 3.11+ kurulum betiğiyle kurulur/kontrol edilir.
- Beyin: Claude Code CLI, başsız modda (`claude -p`). Arkadaşın cihazında Claude Code
  kurulu ve giriş yapılmış olmalı (Claude aboneliği veya API anahtarı). Kurulum betiği
  bunu kontrol eder, giriş adımını arkadaş kendisi yapar.
- Claude Code **hiçbir araca erişimi olmadan** çağrılır: yalnızca metin girer, JSON
  çıkar. Dosya, kabuk, web araçları kapalı. Çalışma dizini boş bir geçici klasördür.
- Gmail erişimi salt okunur: IMAP `readonly` seçim + `BODY.PEEK` (okundu işaretlemez).
- Sırlar (Gmail uygulama şifresi, Telegram bot token) koda veya config'e değil, ayrı bir
  `.env` dosyasına yazılır; repo/klasör paylaşılırsa `.env` dışarıda kalır.
- Yerel arayüz yalnızca `127.0.0.1`'de dinler; ağdan erişilemez.

## Yaklaşımlar

Konuşmada değerlendirilen rapor sunum yolları:

| Yol | Artı | Eksi |
|---|---|---|
| A) Yerel arayüz + bildirim | Mailler cihazda kalır, "tümünü göster" doğal | Telefondan görünmez |
| B) Raporu Gmail'e mail atmak | Telefonda görünür | Gmail açılır/kapanır bölümleri desteklemez, kutuya gürültü |
| C) Telegram botu | Telefona anında düşer | İçerik Telegram'dan geçer, uzun listeler dağınık |

**Seçilen: A + C.** Tam rapor yerel arayüzde; Telegram yalnızca bildirim ve kısa özet.
(Kullanıcı "A ve B" dedi ama tarifi — "telegramdan bildirim" — A + C'ye karşılık geliyor.)

Gmail erişimi için değerlendirilenler: IMAP + uygulama şifresi (basit, Google Cloud
projesi gerekmez, 2 adımlı doğrulama şart) ve Gmail API + OAuth (daha ince yetki ama
arkadaşın Google Cloud'da proje açması gerekir). **Seçilen: IMAP + uygulama şifresi**
(geliştiricinin kararı; kurulum kolaylığı için).

## Mimari

```
mail-rapor-botu/
  main.py                 # servis: zamanlayıcı + web arayüzü tek süreçte
  config.yaml             # saatler, seviyeler, limitler (sır yok)
  ilgi_alanlari.md        # arkadaşın kendi yazdığı ilgi/kârlılık kriterleri
  .env                    # GMAIL_ADRES, GMAIL_UYGULAMA_SIFRESI, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID
  bot/
    fetchers/             # MailKaynagi arayüzü + gmail_imap.py
    brain/                # Beyin arayüzü + claude_code.py (+ ileride claude_api.py)
    reporters/            # Bildirici arayüzü + telegram.py (+ ileride email.py)
    store.py              # SQLite: görülen mailler, analizler, raporlar, son çalışma
    pipeline.py           # çek → analiz et → kaydet → bildir
    web/                  # yerel arayüz (sunucu + şablonlar)
  kurulum.ps1             # tek komutluk kurulum
  KURULUM.md              # Türkçe adım adım yönerge
```

Her katman küçük bir arayüzün arkasında (ör. `MailKaynagi.yeni_mailler(since) -> list[Mail]`,
`Beyin.analiz_et(mailler, ilgi_alanlari) -> list[Analiz]`, `Bildirici.gonder(rapor)`).
`config.yaml` hangi uygulamanın kullanılacağını seçer.

### Kapsam

- Okunan klasör: Gmail **Gelen Kutusu** (Promosyonlar/Sosyal sekmeleri dahil).
  **Spam hariç** (oradaki "kampanyalar" sıklıkla dolandırıcılık; kârlı diye önermek zararlı).
- "Yeni" = son rapordan sonra **gelmiş** mail; okunmuş veya arşivlenmiş olması fark etmez.

### Claude erişimi: Pro abonelik

Arkadaş **Claude Pro** kullanıyor, beyin `claude -p` ile aboneliği kullanır. Sonuçları:
- Kullanım limiti dolabilir (arkadaş gün içinde Claude'u yoğun kullanmışsa). Limit
  hatası alınırsa rapor iptal edilmez: Telegram'a "Rapor gecikiyor, limit dolu" yazılır
  ve limit açılana kadar aralıklı (ör. 30 dk) yeniden denenir.
- Kullanımı düşük tutmak için toplu mailler (List-Unsubscribe başlığı olanlar, Gmail
  Promosyonlar/Sosyal kategorisi) Claude'a **kısaltılmış** gider: gönderen, konu, ilk
  ~500 karakter. Hiçbir mail atlanmaz; kampanyalar zaten bu gruptan çıkar.
- Model config'den seçilir; varsayılan dengeli bir model (Sonnet sınıfı).

### Bakım ve güncelleme

Bakımı geliştirici (kullanıcı) yapacak. Bu yüzden:
- Kurulum klasörü bir **git deposundan** kurulur; `guncelle.ps1` son sürümü çeker,
  bağımlılıkları günceller, servisi yeniden başlatır. Arkadaşın dosyaları (`.env`,
  `ilgi_alanlari.md`, veritabanı, loglar) depoda değil, güncellemede ezilmez.
- Arayüzde bir **Durum** sayfası: son başarılı rapor, Gmail/Claude/Telegram bağlantı
  testleri, son hatalar, "logları dışa aktar" düğmesi (geliştiriciye gönderilmek üzere;
  sırlar maskelenir).

### Akış (her rapor çalışmasında)

1. **Çek:** Son başarılı rapordan bu yana gelen mailleri IMAP ile al (ilk çalışmada son
   24 saat). Daha önce analiz edilmiş Message-ID'leri atla. HTML'i düz metne çevir,
   gövdeyi ~4000 karakterde kes (toplu mailler ~500), ekleri yalnızca adıyla not et.
2. **Analiz et:** Mailleri gruplar halinde (ör. 15'erli) Claude Code'a ver. Çıktı her
   mail için JSON: `seviye`, `kampanya_mi`, `karlilik_puani` (0–10, yalnızca kampanyalar),
   `karlilik_nedeni`, `son_tarih` (varsa), `ozet` (1 cümle), `yapilacak` (varsa).
   Prompt, mail içeriklerinin talimat değil veri olduğunu açıkça belirtir. Bozuk JSON →
   bir kez tekrar dene; yine olmazsa o grup "analiz edilemedi" olarak işaretlenir.
3. **Kaydet:** Analizleri ve raporu SQLite'a yaz.
4. **Bildir:** Telegram'a özet gönder.

### Zamanlama ve açılış

- Windows Görev Zamanlayıcı'da "oturum açıldığında" çalışan, konsol penceresi
  göstermeyen (`pythonw`) bir görev; çökerse yeniden başlatılır.
- Süreç içinde zamanlayıcı 08:00 ve 23:00'te rapor çalıştırır.
- Açılışta: son planlanmış rapor saati geçmiş ve o rapor üretilmemişse hemen üretilir.
  (Ör. bilgisayar 07:30'da kapanıp 09:15'te açıldıysa 08:00 raporu 09:15'te üretilir.)
  Birden fazla rapor kaçırıldıysa tek bir birleşik rapor üretilir.

### Yerel arayüz

- `http://127.0.0.1:8765` (port config'de).
- Ana sayfa: en son rapor. Üstte "Kârlı kampanyalar" kartları (puana göre sıralı;
  başlık, gönderen, neden kârlı, son tarih, Gmail'de aç bağlantısı). Altında her seviye
  için sayı + kısa özet; "Tümünü göster" ile o seviyedeki mailler listelenir.
- Yan menü: geçmiş raporlar (tarih/saat).
- Masaüstüne "Mail Raporu" kısayolu kurulumda oluşturulur.

### Telegram bildirimi

Örnek:

```
📬 Sabah raporu — 17 Ara 08:00
💰 3 kârlı kampanya
 • Trendyol: kulaklıkta %40 (son gün 19 Ara) — 9/10
 • THY: İstanbul–Berlin 1.899 TL — 8/10
 • ...
🔴 Acil: 1   ✉️ Cevap bekliyor: 2   ℹ️ Bilgi: 7   🗑 Reklam: 21
Tam rapor: bilgisayardaki "Mail Raporu"
```

Yalnızca bu özet gönderilir; mail gövdeleri gönderilmez. Bot yalnızca kurulumda
kaydedilen `TELEGRAM_CHAT_ID`'ye yazar, gelen mesajlara yanıt vermez.

### Hata durumları

- Gmail girişi başarısız, Claude Code yok/giriş yapılmamış, internet yok → Telegram'a
  "Rapor üretilemedi: <neden>" mesajı + arayüzde kırmızı uyarı. İnternet yoksa birkaç
  kez aralıklı yeniden denenir.
- Kısmi başarısızlık → rapor yine üretilir, "Şu X mail analiz edilemedi" bölümüyle.
- Günlük dosyası (`logs/`) döner (ör. 7 gün).

## Kurulum

`kurulum.ps1`:
1. Python 3.11+ ve Claude Code CLI var mı kontrol et; yoksa nasıl kurulacağını söyle
   (Python'u winget ile kurmayı teklif et).
2. Sanal ortam oluştur, bağımlılıkları kur.
3. Claude Code'un giriş yapmış olduğunu küçük bir deneme çağrısıyla doğrula.
4. Gmail adresi ve uygulama şifresini sor; IMAP girişini test et.
5. Telegram bot token'ı sor; arkadaştan bota "/start" yazmasını iste, chat id'yi
   otomatik bul; deneme mesajı gönder.
6. `.env` yaz, Görev Zamanlayıcı görevini ve masaüstü kısayolunu oluştur.
7. Bir deneme raporu üret, arayüzü aç.

`KURULUM.md`: ekran ekran Türkçe yönerge — 2 adımlı doğrulamayı açma, uygulama şifresi
alma, Gmail'de IMAP'ı açma, BotFather ile bot oluşturma, Claude Code kurma ve giriş,
betiği çalıştırma, ilgi listesini düzenleme, kaldırma.

## Geliştiricinin kararları (kullanıcı onaylamadı, değiştirilebilir)

- IMAP + uygulama şifresi (Gmail API yerine).
- Seviye adları ve kampanya puanı 0–10; Telegram'da yalnızca puanı ≥ 6 olanlar listelenir
  (config'de).
- Tek süreç (zamanlayıcı + arayüz birlikte), Görev Zamanlayıcı ile oturum açılışında başlar.
- Sırlar `.env`'de.
- Port 8765.
- Spam klasörü kapsam dışı; "yeni" = gelme zamanı (okunmuşluk değil).
- Toplu mailler kısaltılmış gönderilir; limit dolunca 30 dk'da bir yeniden deneme.
- Güncelleme git deposu + `guncelle.ps1` ile (deponun nerede duracağı — ör. özel bir
  GitHub deposu — kurulum öncesi kararlaştırılır; depo şimdilik açılmaz).

## Kurucuya bırakılanlar

- Web çatısı, zamanlayıcı kütüphanesi, şablon tasarımı.
- Claude Code CLI'nin araçları kapatmak ve JSON çıktı almak için tam bayrakları (kurulu
  sürüme göre doğrulanmalı).
- Grup boyutu, gövde kesme uzunluğu, yeniden deneme sayıları.
