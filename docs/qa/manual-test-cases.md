# HiveITU Manuel Test Senaryoları

> **Issue:** #47 (Q-07) · **WBS:** WBS-14.5 · **Sahip:** M-05, M-02 · **Durum:** Taslak
> **Son güncelleme:** 2026-12-03
>
> **Kaynaklar:** Requirements Specification v1.1 (§2.1 FR doğrulama koşulları, §2.2 NFR'ler, §3.4 use case'ler);
> test stratejisi `docs/qa/test-strategy.md` (#45).

---

## 1. Kurallar

- **Senaryo kimliği:** `MT-US<no>-<sıra>`. Kimlik ve "İlgili US" kuralları test stratejisinin §5 bölümündedir.
- **Öncelik:** P1, P2 ve P3 tanımları ile hikâyelerin öncelikleri test stratejisinin §11 bölümündedir.
- **Platform sütunları:** ✓ senaryonun o platformda çalıştırılacağını, — özelliğin o platformda olmadığını gösterir.
  - Moderasyon ve admin ekranları yalnızca web'dedir.
  - Ders özellikleri mobilde WebView ile açılır.
- **Sonuçlar:** Senaryolar burada yazılır; her turun sonuçları test stratejisinin §9 bölümündeki kayıt şablonuna yazılır.

## 2. Test Hesapları ve Ortam

| Hesap | Rol | Not |
|---|---|---|
| `ogrenci-a` | Öğrenci | Ana test hesabı |
| `ogrenci-b` | Öğrenci | İkinci kullanıcının gördüğünü kontrol etmek için |
| `ogrenci-c` | Öğrenci | X topluluğuna hiç üye olmayan kullanıcı |
| `moderator-x` | Öğrenci + X dersinin topluluk moderatörü | Yalnızca X topluluğunda moderatör |
| `admin` | Administrator | Yalnızca web |
| `dogrulanmamis` | Öğrenci, e-postası doğrulanmamış | US-01 senaryoları için |

- **Ortam:** Test stratejisinin §7 bölümüne göre.
  - Railway hazır olana kadar yerel `docker compose up` kullanılır. Doğrulama bağlantısı, e-posta yerine backend konsolunda görünür.
  - Railway hazır olduktan sonra bağlantı gerçek `@itu.edu.tr` posta kutusuna gelir.

## 3. Hikâye → Senaryo İzlenebilirliği

| US | Öncelik | Senaryolar |
|---|---|---|
| US-01 | Must · P1 | MT-US01-01 … MT-US01-06 |
| US-02 | Must · P1 | MT-US02-01 … MT-US02-04 |
| US-03 | Must · P1 | MT-US03-01 … MT-US03-04 |
| US-04 | Must · P1 | MT-US04-01 … MT-US04-06 |
| US-05 | Must · P1 | MT-US05-01 … MT-US05-05 |
| US-07 | Must · P1 | MT-US07-01 … MT-US07-05 |
| US-08 | Must · P1 | MT-US08-01 … MT-US08-04 |
| US-09 | Must · P1 | MT-US09-01 … MT-US09-04 |
| US-10 | Must · P1 | MT-US10-01, MT-US10-02 |

## 4. Senaryo Özeti

| Kimlik | Başlık | İlgili US | FR / UC | Öncelik | Web | Android | iOS |
|---|---|---|---|---|---|---|---|
| MT-US01-01 | ITU adresiyle kayıt, doğrulama, giriş ve çıkış | — | FR-01–FR-03; UC-01, UC-02 | P1 | ✓ | ✓ | ✓ |
| MT-US01-02 | ITU dışı adresle kayıt reddedilir | — | FR-01; UC-01 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US01-03 | Kayıtlı adresle ikinci kayıt reddedilir | — | FR-01, FR-02; UC-01 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US01-04 | Doğrulanmamış hesap giriş yapamaz, yeni bağlantı isteyebilir | — | FR-02; UC-01 A2, UC-02 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US01-05 | Yanlış şifreyle giriş hata verir | — | FR-03; UC-02 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US01-06 | Mobilde oturum, uygulama yeniden açılınca sürer | US-15 | FR-05; UC-02 A1 | P1 | — | ✓ | ✓ |
| MT-US02-01 | Öğrenci moderatör ve admin işlemlerini göremez ve açamaz | — | FR-04; NFR-01 | P1 | ✓ | ✓ | ✓ |
| MT-US02-02 | Moderatör yalnızca kendi topluluğunda duyuru yayımlar | US-04 | FR-04, FR-10 | P1 | ✓ | — | — |
| MT-US02-03 | Admin'in yaptığı rol değişikliği kullanıcının sonraki isteğinde geçerli olur | US-17 | FR-43; UC-16 A3 | P1 | ✓ | — | — |
| MT-US02-04 | Askıya alınan kullanıcının girişi ve açık oturumları reddedilir | US-17 | FR-43; UC-02 E2, UC-16 A3 | P1 | ✓ | ✓ | ✓ |
| MT-US03-01 | Katalogda kod ve adla arama, ders ayrıntısı | — | FR-06; UC-03 | P1 | ✓ | ✓ | ✓ |
| MT-US03-02 | Dersi "almak istiyorum" listesine eklemek talep ve eğitmen sayaçlarını artırır | — | FR-07, FR-08; UC-03 | P1 | ✓ | ✓ | ✓ |
| MT-US03-03 | Eğitmen tercihini değiştirmek ve dersi listeden çıkarmak sayaçları günceller | — | FR-07, FR-08; UC-03 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US03-04 | Dönemin ders listesi yokken katalog açılır | — | FR-06; UC-03 E1 | P1 | ✓ | — | — |
| MT-US04-01 | Topluluğa katılmak üyelere özel içeriği açar | — | FR-09; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-02 | Üye başlık açar ve yorum yazar; diğer üye görür | — | FR-11; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-03 | Açık başlıktaki yeni yorum 10 saniye içinde, sayfa yenilenmeden görünür | — | FR-12; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-04 | Boş başlık ve yorum gönderilemez | — | FR-11; UC-04 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US04-05 | Topluluktan ayrılınca üyelere özel içerik gizlenir | — | FR-09; UC-04 A2 | P1 | ✓ | ✓ | ✓ |
| MT-US04-06 | Admin, moderatörü olmadığı bir toplulukta duyuru yayımlar | US-02 | FR-10; UC-04 A1 | P1 | ✓ | — | — |
| MT-US05-01 | Kontenjan artışı ve yeni şube dilekçesi oluşturulur ve yayımlanır | — | FR-13; UC-05 | P1 | ✓ | ✓ | ✓ |
| MT-US05-02 | AI taslağı düzenlenerek yayımlanır | — | FR-15; UC-05 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US05-03 | Dilekçe bir kez imzalanır; imza geri çekilebilir | — | FR-14; UC-05 E2, A2 | P1 | ✓ | ✓ | ✓ |
| MT-US05-04 | Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır | US-17 | FR-13, FR-14, FR-17, FR-46; UC-06 | P1 | ✓ | ✓ | ✓ |
| MT-US05-05 | Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz | — | FR-14, FR-17; UC-06 A1, A2 | P1 | ✓ | ✓ | ✓ |
| MT-US07-01 | Özel grup kurulur; davet kabul edilir ya da reddedilir; grup başlığına yazılır | — | FR-18, FR-20, FR-21; UC-07, UC-07 A3 | P1 | ✓ | ✓ | ✓ |
| MT-US07-02 | Açık gruba doğrudan katılınır | — | FR-19; UC-07 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US07-03 | Özel gruba katılma isteği kabul ve reddedilir | — | FR-19; UC-07 A2 | P1 | ✓ | ✓ | ✓ |
| MT-US07-04 | Gruptan çıkarılan üye grup başlığına erişemez | — | FR-20, FR-21; UC-07 A4 | P1 | ✓ | ✓ | ✓ |
| MT-US07-05 | Grup üyesi olmayan başlığı göremez; topluluk dışından kişi davet edilemez | — | FR-20, FR-21; UC-07 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US08-01 | Moderatör paylaşım onayıyla PDF doküman ekler | — | FR-22; UC-09 | P1 | ✓ | — | — |
| MT-US08-02 | Onaysız, PDF olmayan ve 20 MB'tan büyük dosya eklenemez | — | FR-22; UC-09 E1 | P1 | ✓ | — | — |
| MT-US08-03 | Doküman değiştirilince eski cevaplar kullanılmaz ve işaretlenir | US-09, US-10 | FR-26; UC-09 A1 | P1 | ✓ | — | — |
| MT-US08-04 | Kaldırılan doküman soru ve cevaplarıyla birlikte kaybolur | US-10 | FR-22; UC-09 A2 | P1 | ✓ | — | — |
| MT-US09-01 | Dokümana sorulan soru sayfa referanslı cevap alır | — | FR-23; UC-08 | P1 | ✓ | ✓ | ✓ |
| MT-US09-02 | Dokümanda olmayan soru "kapsanmıyor" cevabı alır | — | FR-23, FR-24; UC-08 A2 | P1 | ✓ | ✓ | ✓ |
| MT-US09-03 | Aynı soru tekrar sorulunca saklanan cevap anında döner | US-10 | FR-24; NFR-04; UC-08 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US09-04 | Topluluk üyesi olmayan dokümanları ve asistanı açamaz | — | FR-27; UC-08 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US10-01 | Başkasının sorusu listede görünür; tekrar sorulan soru yukarı çıkar | — | FR-25; UC-08 | P1 | ✓ | ✓ | ✓ |
| MT-US10-02 | Bildirilen cevap moderatörce kaldırılınca aynı soru yeni cevap alır | US-09, US-16 | FR-24, FR-40, FR-42; UC-08 A3, UC-15 | P1 | ✓ | ✓ | ✓ |

## 5. Senaryolar

### US-01 — Kayıt, doğrulama ve giriş

#### MT-US01-01 — ITU adresiyle kayıt, doğrulama, giriş ve çıkış

- **Ön koşul:** Test eden kişinin daha önce kaydolmamış bir `@itu.edu.tr` adresi var.
- **Adımlar:**
  1. Kayıt ekranında ad, `@itu.edu.tr` adresi ve şifre girip kaydol.
  2. Gelen doğrulama bağlantısını aç.
  3. Aynı adres ve şifreyle giriş yap.
  4. Çıkış yap.
- **Beklenen sonuç:**
  - 1. adımdan sonra doğrulama bağlantısının gönderildiği söylenir.
  - 2. adımdan sonra hesap doğrulanır ve giriş ekranı açılır.
  - 3. adımdan sonra ana sayfa açılır ve yalnızca öğrenci özellikleri görünür.
  - 4. adımdan sonra giriş ekranına dönülür ve korumalı sayfalar açılmaz.

#### MT-US01-02 — ITU dışı adresle kayıt reddedilir

- **Ön koşul:** —
- **Adımlar:**
  1. Kayıt ekranında ad, şifre ve `ornek@gmail.com` adresini girip kaydol.
  2. Aynı denemeyi `ornek@itu.edu.tr.com` ve `ornek@ITU.EDU.TR.evil.com` adresleriyle tekrarla.
- **Beklenen sonuç:**
  - Her denemede adresin reddedildiğini açıklayan bir mesaj görünür.
  - Ad ve şifre alanları korunur.
  - Hesap oluşmaz ve doğrulama e-postası gelmez.

#### MT-US01-03 — Kayıtlı adresle ikinci kayıt reddedilir

- **Ön koşul:** `ogrenci-a` (doğrulanmış) ve `dogrulanmamis` hesapları var.
- **Adımlar:**
  1. `ogrenci-a`'nın adresiyle yeniden kaydolmayı dene.
  2. `dogrulanmamis` hesabın adresiyle yeniden kaydolmayı dene.
- **Beklenen sonuç:**
  - 1. adımda ikinci hesap oluşmaz ve giriş yapma önerilir.
  - 2. adımda ikinci hesap oluşmaz ve doğrulama bağlantısını yeniden gönderme seçeneği sunulur. Bu seçenek kullanılınca yeni bir bağlantı gelir.

#### MT-US01-04 — Doğrulanmamış hesap giriş yapamaz, yeni bağlantı isteyebilir

- **Ön koşul:** `dogrulanmamis` hesabı var. Bu hesabın süresi dolmuş bir doğrulama bağlantısı da var.
- **Adımlar:**
  1. `dogrulanmamis` ile giriş yapmayı dene.
  2. Süresi dolmuş bağlantıyı aç.
  3. Yeni bağlantı iste ve gelen bağlantıyı aç.
  4. Yeniden giriş yap.
- **Beklenen sonuç:**
  - 1. adımda giriş reddedilir ve yeni doğrulama bağlantısı isteme seçeneği sunulur.
  - 2. adımda bağlantı kabul edilmez ve yeni bağlantı gönderilir ya da istenebilir.
  - 3. adımdan sonra hesap doğrulanır.
  - 4. adımda giriş başarılı olur.

#### MT-US01-05 — Yanlış şifreyle giriş hata verir

- **Ön koşul:** `ogrenci-a` hesabı var.
- **Adımlar:**
  1. `ogrenci-a`'nın adresi ve yanlış bir şifreyle giriş yapmayı dene.
  2. Kayıtlı olmayan bir `@itu.edu.tr` adresiyle giriş yapmayı dene.
- **Beklenen sonuç:**
  - İki denemede de giriş reddedilir ve bir hata mesajı görünür.
  - Giriş ekranında kalınır.

#### MT-US01-06 — Mobilde oturum, uygulama yeniden açılınca sürer

- **Ön koşul:** `ogrenci-a` mobil uygulamada giriş yapmış.
- **Adımlar:**
  1. Uygulamayı tamamen kapat (son uygulamalar listesinden de kaldır).
  2. Uygulamayı yeniden aç.
  3. Ders özelliklerinden birini aç (ör. ders kataloğu).
- **Beklenen sonuç:**
  - 2. adımda giriş ekranı gösterilmeden doğrudan ana sayfa açılır.
  - 3. adımda ders özelliği, yeniden giriş istenmeden açılır (FR-39).

### US-02 — Rollere göre erişim

#### MT-US02-01 — Öğrenci moderatör ve admin işlemlerini göremez ve açamaz

- **Ön koşul:** `ogrenci-a` giriş yapmış ve X dersinin topluluğuna üye.
- **Adımlar:**
  1. X topluluğunu aç ve duyuru yayımlama ile doküman ekleme seçeneklerini ara.
  2. Menüde admin ve moderasyon bağlantılarını ara.
  3. (Yalnızca web) Admin panelinin ve moderasyon kuyruğunun adresini tarayıcıya doğrudan yaz.
- **Beklenen sonuç:**
  - 1. ve 2. adımlarda bu seçenekler ve bağlantılar görünmez.
  - 3. adımda sayfa açılmaz; yetki hatası görünür ya da ana sayfaya yönlendirilir.
  - Sunucu tarafındaki erişim kontrolü (NFR-01), #46'daki otomatik testlerle doğrulanır.

#### MT-US02-02 — Moderatör yalnızca kendi topluluğunda duyuru yayımlar

- **Ön koşul:** `moderator-x` web'de giriş yapmış. Y dersinin topluluğunda moderatör değil ama üye.
- **Adımlar:**
  1. X topluluğunda bir duyuru yayımla.
  2. Y topluluğunu aç ve duyuru yayımlama seçeneğini ara.
  3. `ogrenci-b` ile X topluluğunu aç.
- **Beklenen sonuç:**
  - 1. adımda duyuru yayımlanır ve en üstte görünür.
  - 2. adımda Y topluluğunda duyuru yayımlama seçeneği yoktur.
  - 3. adımda `ogrenci-b` duyuruyu en üstte görür.

#### MT-US02-03 — Admin'in yaptığı rol değişikliği kullanıcının sonraki isteğinde geçerli olur

- **Ön koşul:** `admin` ve `ogrenci-b` web'de, iki ayrı tarayıcıda giriş yapmış.
- **Adımlar:**
  1. `admin` ile `ogrenci-b`'ye X topluluğunun moderatör rolünü ver.
  2. `ogrenci-b`'nin tarayıcısında, çıkış yapmadan X topluluğunu yeniden yükle.
  3. `admin` ile bu rolü geri al ve 2. adımı tekrarla.
- **Beklenen sonuç:**
  - 2. adımda `ogrenci-b` duyuru yayımlama seçeneğini görür ve kullanabilir.
  - 3. adımda bu seçenek kaybolur. Önceden açılmış bir duyuru formu gönderilirse reddedilir.

#### MT-US02-04 — Askıya alınan kullanıcının girişi ve açık oturumları reddedilir

- **Ön koşul:** `ogrenci-b` web'de ve mobil uygulamada giriş yapmış. `admin` web'de giriş yapmış.
- **Adımlar:**
  1. `admin` ile `ogrenci-b`'nin hesabını askıya al.
  2. `ogrenci-b`'nin açık web oturumunda ve mobil uygulamada herhangi bir sayfayı yenile.
  3. `ogrenci-b` ile yeniden giriş yapmayı dene.
  4. `admin` ile askıyı kaldır ve `ogrenci-b` ile giriş yap.
- **Beklenen sonuç:**
  - 2. adımda iki oturum da sonlanır ve giriş ekranına dönülür.
  - 3. adımda giriş reddedilir.
  - 4. adımda giriş başarılı olur.

### US-03 — Ders talebi

#### MT-US03-01 — Katalogda kod ve adla arama, ders ayrıntısı

- **Ön koşul:** Admin dönemin ders listesini yüklemiş. `ogrenci-a` giriş yapmış.
- **Adımlar:**
  1. Ders kataloğunu aç.
  2. Bir dersi koduyla ara (ör. `BLG 411E`), sonra adının bir kısmıyla ara.
  3. Sonuçlardan dersi aç.
- **Beklenen sonuç:**
  - 2. adımda iki aramada da ders sonuçlarda çıkar.
  - 3. adımda dersin kodu, adı, şubeleri ve eğitmenleri yüklenen listeyle aynıdır.
  - 3. adımda talep sayısı ve eğitmen tercih sayıları görünür.

#### MT-US03-02 — Dersi "almak istiyorum" listesine eklemek talep ve eğitmen sayaçlarını artırır

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` giriş yapmış. Z dersi ikisinin de listesinde değil. Z dersinin şu anki talep ve eğitmen sayıları not edildi.
- **Adımlar:**
  1. `ogrenci-a` ile Z dersini "almak istiyorum" listesine ekle ve bir eğitmen seç.
  2. `ogrenci-a`'nın listesini aç.
  3. `ogrenci-b` ile Z dersini aç.
- **Beklenen sonuç:**
  - 2. adımda Z dersi seçilen eğitmenle birlikte listededir.
  - 3. adımda talep sayısı 1 artmıştır.
  - 3. adımda seçilen eğitmenin tercih sayısı 1 artmıştır; diğer eğitmenlerin sayıları değişmemiştir.

#### MT-US03-03 — Eğitmen tercihini değiştirmek ve dersi listeden çıkarmak sayaçları günceller

- **Ön koşul:** MT-US03-02 tamamlandı; Z dersi `ogrenci-a`'nın listesinde, bir eğitmen seçili.
- **Adımlar:**
  1. `ogrenci-a` ile Z dersinde başka bir eğitmen seç.
  2. `ogrenci-b` ile Z dersini aç.
  3. `ogrenci-a` ile Z dersini listeden çıkar.
  4. `ogrenci-b` ile Z dersini yeniden aç.
- **Beklenen sonuç:**
  - 2. adımda eski eğitmenin sayısı 1 azalmış, yeni eğitmeninki 1 artmıştır. Talep sayısı değişmemiştir.
  - 4. adımda talep sayısı ve yeni eğitmenin sayısı 1 azalmıştır; sayılar MT-US03-02'den önceki değerlerine dönmüştür.

#### MT-US03-04 — Dönemin ders listesi yokken katalog açılır

- **Ön koşul:** Yalnızca yerel ortamda. Veritabanında dönemin ders listesi yüklenmemiş. `ogrenci-a` giriş yapmış.
- **Adımlar:**
  1. Ders kataloğunu aç.
- **Beklenen sonuç:**
  - Listenin henüz hazır olmadığını söyleyen bir mesaj görünür.
  - Hata sayfası ya da boş, açıklamasız bir ekran görünmez.

### US-04 — Ders toplulukları

#### MT-US04-01 — Topluluğa katılmak üyelere özel içeriği açar

- **Ön koşul:** `ogrenci-a` giriş yapmış ve X topluluğuna üye değil. X'te en az bir duyuru, başlık, doküman ve çalışma grubu var.
- **Adımlar:**
  1. X topluluğunu aç.
  2. Topluluğa katıl.
- **Beklenen sonuç:**
  - 1. adımda topluluğun adı ve duyuruları görünür.
  - 1. adımda başlıklar, dokümanlar ve çalışma grupları görünmez.
  - 2. adımdan sonra başlıklar, dokümanlar ve çalışma grupları görünür.

#### MT-US04-02 — Üye başlık açar ve yorum yazar; diğer üye görür

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` X topluluğuna üye.
- **Adımlar:**
  1. `ogrenci-a` ile X'te bir başlık aç.
  2. `ogrenci-b` ile başlığa bir yorum yaz.
  3. `ogrenci-a` ile başlığı yeniden aç.
- **Beklenen sonuç:**
  - 2. adımda `ogrenci-b` başlığı görür ve yorumu gönderilir.
  - 3. adımda `ogrenci-a` yorumu görür.

#### MT-US04-03 — Açık başlıktaki yeni yorum 10 saniye içinde, sayfa yenilenmeden görünür

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` X topluluğuna üye. Bir başlık var. İkisi farklı cihazlarda (ör. web ve mobil) aynı başlığı açmış.
- **Adımlar:**
  1. `ogrenci-b` ile başlığa yorum yaz ve gönderme anını not et.
  2. `ogrenci-a`'nın ekranında, sayfayı yenilemeden bekle.
- **Beklenen sonuç:**
  - Yorum `ogrenci-a`'nın ekranında en geç 10 saniye içinde, sayfa yenilenmeden görünür.

#### MT-US04-04 — Boş başlık ve yorum gönderilemez

- **Ön koşul:** `ogrenci-a` X topluluğuna üye.
- **Adımlar:**
  1. Metni boş bırakarak başlık açmayı dene.
  2. Yalnızca boşluklardan oluşan bir yorum göndermeyi dene.
- **Beklenen sonuç:**
  - İki denemede de içerik gönderilmez ve metin girilmesi istenir.
  - Başlık listesinde ve başlıkta boş bir kayıt oluşmaz.

#### MT-US04-05 — Topluluktan ayrılınca üyelere özel içerik gizlenir

- **Ön koşul:** `ogrenci-a` X topluluğuna üye.
- **Adımlar:**
  1. X topluluğundan ayrıl.
  2. X topluluğunu yeniden aç.
  3. (Yalnızca web) Ayrılmadan önce not edilen bir başlığın adresini tarayıcıya doğrudan yaz.
- **Beklenen sonuç:**
  - 2. adımda yalnızca topluluğun adı ve duyuruları görünür.
  - 3. adımda başlık açılmaz.

#### MT-US04-06 — Admin, moderatörü olmadığı bir toplulukta duyuru yayımlar

- **Ön koşul:** `admin` web'de giriş yapmış. X topluluğunda moderatör rolü yok.
- **Adımlar:**
  1. `admin` ile X topluluğunda bir duyuru yayımla.
  2. `ogrenci-a` ile X topluluğunu aç.
- **Beklenen sonuç:**
  - 1. adımda duyuru yayımlanır.
  - 2. adımda duyuru en üstte görünür.

### US-05 — Dilekçeler

#### MT-US05-01 — Kontenjan artışı ve yeni şube dilekçesi oluşturulur ve yayımlanır

- **Ön koşul:** `ogrenci-a` giriş yapmış. Z dersinin topluluğu var.
- **Adımlar:**
  1. Z dersi için "kontenjan artışı" türünde bir dilekçe başlat, metni yaz ve yayımla.
  2. Aynı adımı "yeni şube" türüyle tekrarla.
  3. Dilekçe listesini ve Z topluluğunu aç.
- **Beklenen sonuç:**
  - 3. adımda iki dilekçe de listede, türleri ve imza sayıları (0) ile görünür.
  - 3. adımda iki dilekçe de Z topluluğunda görünür.

#### MT-US05-02 — AI taslağı düzenlenerek yayımlanır

- **Ön koşul:** `ogrenci-a` giriş yapmış. Yerel ortamda AI sağlayıcısı `fake`, Railway'de gerçek sağlayıcıdır (test stratejisi §7).
- **Adımlar:**
  1. Z dersi için bir dilekçe başlat ve taslak iste.
  2. Gelen taslağın bir cümlesini değiştir.
  3. Dilekçeyi yayımla ve aç.
- **Beklenen sonuç:**
  - 1. adımda düzenlenebilir bir taslak metin gelir.
  - 3. adımda yayımlanan metin, 2. adımda düzenlenmiş metindir.

#### MT-US05-03 — Dilekçe bir kez imzalanır; imza geri çekilebilir

- **Ön koşul:** MT-US05-01'deki kontenjan dilekçesi yayımlanmış. `ogrenci-b` giriş yapmış.
- **Adımlar:**
  1. `ogrenci-b` ile dilekçeyi imzala.
  2. Aynı dilekçeyi yeniden imzalamayı dene.
  3. İmzayı geri çek.
- **Beklenen sonuç:**
  - 1. adımda imza sayısı 1 artar.
  - 2. adımda ikinci imza atılmaz. Mevcut imza gösterilir ve geri çekme seçeneği sunulur. Sayı değişmez.
  - 3. adımda imza sayısı 1 azalır.
  - İmzalama, dilekçe sayfasından en fazla 3 adımda yapılır (NFR-07).

#### MT-US05-04 — Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır

- **Ön koşul:** `admin` web'de giriş yapmış. Açılmayan ders dilekçeleri için mevcut imza eşiği not edilmiş ve eşik 2 yapılmış (FR-46). `ogrenci-a` ve `ogrenci-b` giriş yapmış.
- **Adımlar:**
  1. `ogrenci-a` ile katalogda olmayan bir ders için "açılmayan ders" dilekçesi oluştur; ders adını ve gerekçeyi yaz, yayımla.
  2. `ogrenci-a` ile dilekçeyi imzala.
  3. `ogrenci-b` ile dilekçeyi imzala.
  4. `ogrenci-a` ve `ogrenci-b` ile topluluk listesini aç.
  5. `admin` ile imza eşiğini ön koşulda not edilen değere geri döndür.
- **Beklenen sonuç:**
  - 1. adımda dilekçe listede imza sayısıyla görünür.
  - 3. adımdan sonra imza sayısı 2'ye ulaşır ve ders için bir topluluk oluşur.
  - 4. adımda iki öğrenci de yeni topluluğun üyesidir.
  - 5. adımdan sonra eşik eski değerindedir.

#### MT-US05-05 — Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz

- **Ön koşul:** `admin` mevcut imza eşiğini not etmiş ve eşiği 2 yapmış. Yeni bir açılmayan ders dilekçesi yayımlanmış.
- **Adımlar:**
  1. `ogrenci-a` ile dilekçeyi imzala, sonra imzayı geri çek.
  2. `ogrenci-b` ile dilekçeyi imzala.
  3. Dilekçe listesini ve topluluk listesini aç.
  4. `admin` ile imza eşiğini ön koşulda not edilen değere geri döndür.
- **Beklenen sonuç:**
  - 3. adımda imza sayısı 1'dir.
  - 3. adımda dilekçe listede açık durur ve bu ders için topluluk oluşmamıştır.
  - 4. adımdan sonra eşik eski değerindedir.

### US-07 — Çalışma grupları

#### MT-US07-01 — Özel grup kurulur; davet kabul edilir ya da reddedilir; grup başlığına yazılır

- **Ön koşul:** `ogrenci-a`, `ogrenci-b` ve `moderator-x` X topluluğuna üye.
- **Adımlar:**
  1. `ogrenci-a` ile X'te özel bir çalışma grubu oluştur.
  2. `ogrenci-b`'yi ve `moderator-x`'i davet et.
  3. `ogrenci-b` ile çalışma grupları sayfasını aç ve daveti kabul et.
  4. `moderator-x` ile çalışma grupları sayfasını aç ve daveti reddet.
  5. `ogrenci-b` ile grup başlığına bir mesaj yaz.
  6. `ogrenci-a` ile grup başlığını aç.
- **Beklenen sonuç:**
  - 1. adımdan sonra grup, X'in grup listesinde görünür.
  - 3. ve 4. adımlarda davetler bekleyen davetler arasında görünür.
  - 3. adımdan sonra `ogrenci-b` gruba eklenir.
  - 4. adımdan sonra `moderator-x` gruba eklenmez.
  - 6. adımda `ogrenci-a`, `ogrenci-b`'nin mesajını görür.

#### MT-US07-02 — Açık gruba doğrudan katılınır

- **Ön koşul:** X'te `ogrenci-a`'nın kurduğu açık bir grup var. `ogrenci-b` X topluluğuna üye, gruba değil.
- **Adımlar:**
  1. `ogrenci-b` ile açık gruba katıl.
  2. Grup başlığını aç.
- **Beklenen sonuç:**
  - 1. adımda katılım hemen gerçekleşir; onay beklenmez.
  - 2. adımda başlık okunabilir ve yazılabilir.

#### MT-US07-03 — Özel gruba katılma isteği kabul ve reddedilir

- **Ön koşul:** `ogrenci-a`'nın X'te özel bir grubu var. `ogrenci-b` ve `moderator-x` X'e üye ama gruba değil.
- **Adımlar:**
  1. `ogrenci-b` ve `moderator-x` ile gruba katılma isteği gönder.
  2. `ogrenci-a` ile grup sayfasını aç; `ogrenci-b`'nin isteğini kabul et, `moderator-x`'inkini reddet.
  3. `ogrenci-b` ve `moderator-x` ile grup başlığını açmayı dene.
- **Beklenen sonuç:**
  - 1. adımdan sonra iki kişi de henüz grup üyesi değildir.
  - 2. adımda iki istek de grup sayfasında görünür.
  - 3. adımda `ogrenci-b` başlığı açar, `moderator-x` açamaz.

#### MT-US07-04 — Gruptan çıkarılan üye grup başlığına erişemez

- **Ön koşul:** `ogrenci-b`, `ogrenci-a`'nın grubunun üyesi ve grup başlığını açmış.
- **Adımlar:**
  1. `ogrenci-a` ile `ogrenci-b`'yi gruptan çıkar.
  2. `ogrenci-b` ile başlığı yenile ve yeni bir mesaj göndermeyi dene.
- **Beklenen sonuç:**
  - 2. adımda başlık açılmaz ve mesaj gönderilemez.

#### MT-US07-05 — Grup üyesi olmayan başlığı göremez; topluluk dışından kişi davet edilemez

- **Ön koşul:** X'te `ogrenci-a`'nın bir açık ve bir özel grubu var. `ogrenci-b` X'e üye ama gruplara değil. `ogrenci-c` X'e üye değil.
- **Adımlar:**
  1. `ogrenci-b` ile iki grubu da aç ve başlıklarına bakmayı dene.
  2. `ogrenci-a` ile `ogrenci-c`'yi özel gruba davet etmeyi dene.
- **Beklenen sonuç:**
  - 1. adımda iki grubun da başlığı görünmez; açık grupta yalnızca katılma seçeneği vardır.
  - 2. adımda davet gönderilmez ve neden açıklanır.

### US-08 — Ders dokümanı ekleme

#### MT-US08-01 — Moderatör paylaşım onayıyla PDF doküman ekler

- **Ön koşul:** `moderator-x` web'de giriş yapmış. 20 MB'tan küçük bir PDF var.
- **Adımlar:**
  1. `ogrenci-a` ile X'in doküman kütüphanesinde doküman ekleme seçeneğini ara.
  2. `moderator-x` ile PDF'i bir başlıkla seç, paylaşım onayını işaretle ve ekle.
  3. `ogrenci-a` ile X'in doküman kütüphanesini aç.
- **Beklenen sonuç:**
  - 1. adımda `ogrenci-a` için doküman ekleme seçeneği yoktur.
  - 3. adımda doküman başlığıyla listede görünür ve açılabilir.

#### MT-US08-02 — Onaysız, PDF olmayan ve 20 MB'tan büyük dosya eklenemez

- **Ön koşul:** `moderator-x` web'de giriş yapmış. Elinde bir PDF, bir `.docx` dosyası ve 20 MB'tan büyük bir PDF var.
- **Adımlar:**
  1. PDF'i paylaşım onayını işaretlemeden eklemeyi dene.
  2. `.docx` dosyasını onayla eklemeyi dene.
  3. 20 MB'tan büyük PDF'i onayla eklemeyi dene.
- **Beklenen sonuç:**
  - Üç denemede de doküman eklenmez ve nedeni gösterilir.
  - Kütüphanede yeni bir doküman görünmez.

#### MT-US08-03 — Doküman değiştirilince eski cevaplar kullanılmaz ve işaretlenir

- **Ön koşul:** X'te bir doküman var ve bu dokümanda `ogrenci-a`'nın sorduğu, cevaplanmış bir S sorusu var. `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `moderator-x` ile dokümanın yeni sürümünü yükle.
  2. `ogrenci-b` ile dokümanı aç ve soru listesine bak.
  3. `ogrenci-b` ile S sorusunu aynen sor.
- **Beklenen sonuç:**
  - 2. adımda S'nin eski cevabı "önceki sürüme dayalı" olarak işaretlidir.
  - 3. adımda saklanan cevap dönmez; yeni sürümden yeni bir cevap üretilir.

#### MT-US08-04 — Kaldırılan doküman soru ve cevaplarıyla birlikte kaybolur

- **Ön koşul:** X'te soruları olan bir doküman var. `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `moderator-x` ile dokümanı kaldır.
  2. `ogrenci-a` ile X'in doküman kütüphanesini aç.
- **Beklenen sonuç:**
  - 2. adımda doküman ve soru listesi görünmez.

### US-09 — Doküman asistanı

#### MT-US09-01 — Dokümana sorulan soru sayfa referanslı cevap alır

- **Ön koşul:** `ogrenci-a` X'e üye. X'te içeriği bilinen bir doküman var. Test eden kişi, cevabı hangi sayfada olduğunu bildiği bir soru hazırlamış.
- **Adımlar:**
  1. Dokümanı aç.
  2. Hazırlanan soruyu sor.
- **Beklenen sonuç:**
  - Cevap, yalnızca açılan dokümana ve en az bir sayfa ya da slayt referansına dayanır.
  - Referans verilen sayfa gerçekten cevabı içerir.
  - Soru, dokümanın soru listesine eklenir.

#### MT-US09-02 — Dokümanda olmayan soru "kapsanmıyor" cevabı alır

- **Ön koşul:** MT-US09-01'deki doküman açık.
- **Adımlar:**
  1. Dokümanla ilgisi olmayan bir soru sor (ör. dersle ilgisiz bir tarih sorusu).
  2. Aynı soruyu `ogrenci-b` ile sor.
- **Beklenen sonuç:**
  - 1. adımda sorunun dokümanda bulunmadığını söyleyen mesaj gelir; uydurulmuş bir cevap gelmez.
  - 2. adımda aynı mesaj, saklanan cevap olarak anında gelir.

#### MT-US09-03 — Aynı soru tekrar sorulunca saklanan cevap anında döner

- **Ön koşul:** MT-US09-01'deki soru cevaplanmış.
- **Adımlar:**
  1. `ogrenci-b` ile aynı dokümanda aynı soruyu aynen sor.
  2. AI kullanım kaydına erişimi olan bir üye, 1. adımdan önceki ve sonraki kayıt sayısını karşılaştırsın (NFR-12).
- **Beklenen sonuç:**
  - 1. adımda MT-US09-01'deki cevap 1 saniye içinde gelir (NFR-04).
  - 2. adımda yeni bir AI isteği kaydı yoktur (FR-24).

#### MT-US09-04 — Topluluk üyesi olmayan dokümanları ve asistanı açamaz

- **Ön koşul:** `ogrenci-a` X'e üye değil. (Yalnızca web için:) X'teki bir dokümanın adresi not edilmiş.
- **Adımlar:**
  1. X topluluğunu aç ve doküman kütüphanesini ara.
  2. (Yalnızca web) Dokümanın adresini tarayıcıya doğrudan yaz.
- **Beklenen sonuç:**
  - 1. adımda dokümanlar listelenmez.
  - 2. adımda doküman ve asistan açılmaz; topluluğa katılma önerilir.

### US-10 — Paylaşılan sorular

#### MT-US10-01 — Başkasının sorusu listede görünür; tekrar sorulan soru yukarı çıkar

- **Ön koşul:** X'teki bir dokümanda en az iki farklı soru var. S2, listede S1'in altında.
- **Adımlar:**
  1. `ogrenci-b` ile dokümanı aç ve soru listesine bak.
  2. `ogrenci-b` ile S2'yi aynen iki kez sor.
  3. Soru listesini yeniden aç.
- **Beklenen sonuç:**
  - 1. adımda `ogrenci-a`'nın sorduğu sorular cevaplarıyla birlikte görünür.
  - 3. adımda S2'nin sorulma sayısı artmıştır ve S2, S1'in üstüne çıkmıştır.

#### MT-US10-02 — Bildirilen cevap moderatörce kaldırılınca aynı soru yeni cevap alır

- **Ön koşul:** X'teki bir dokümanda cevaplanmış bir S sorusu var. `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `ogrenci-b` ile S'nin cevabını bir gerekçeyle bildir.
  2. `moderator-x` ile moderasyon kuyruğunu aç ve cevabı kaldır.
  3. `ogrenci-a` ile S'yi aynen sor.
- **Beklenen sonuç:**
  - 2. adımda bildirilen cevap, gerekçesiyle kuyrukta görünür.
  - 2. adımdan sonra cevap "moderatör tarafından kaldırıldı" olarak görünür.
  - 3. adımda saklanan cevap dönmez; yeni bir cevap üretilir.

## 6. Notlar

- **Otomatik teste bırakılanlar:** Oturum süreleri (NFR-02: web'de 1 gün, mobilde 30 gün) ve e-posta servisinin
  çalışmadığı durum (UC-01 E2, NFR-09) manuel turlarda pratik olarak denenemez. Bunlar #46'daki otomatik testlerde
  doğrulanmalıdır.
- **Otomatik teste bırakılan:** AI taslağı üretilemediğinde gösterilen mesaj (UC-05 E1, NFR-09).
  Manuel turlarda AI servisini durdurmak pratik değildir.
- **Eşik ayarlanmamışken topluluk oluşmaması** (UC-06 E1) ortak ortamda denenemez; otomatik teste bırakıldı.
- **Açık nokta:** Requirements Specification, bir admin'in mobil uygulamaya giriş yapınca ne göreceğini
  tanımlamıyor (UT-04: "web only"). Bu durum için senaryo yazılmadı.
- **Otomatik teste bırakılan:** AI servisi çalışmazken saklanan cevapların dönmesi ve yeni cevap için mesaj gösterilmesi
  (UC-08 E2, NFR-09).
- **Benzer soru eşleşmesi** (farklı kelimelerle sorulan soru) bu belgede test edilmez. "Benzer" eşleşmesinin
  doğruluğu (NFR-13) değerlendirme setiyle ölçülür (#36, WBS-6.5).
- **Varsayım:** Doküman ekleme, değiştirme ve kaldırma yalnızca web'de test edilir. Moderasyon ekranları yalnızca
  web'dedir (test stratejisi §1). Mobil WebView'de doküman yükleme Requirements Specification'da tanımlı değildir.
