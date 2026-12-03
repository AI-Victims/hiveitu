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

## 6. Notlar

- **Otomatik teste bırakılanlar:** Oturum süreleri (NFR-02: web'de 1 gün, mobilde 30 gün) ve e-posta servisinin
  çalışmadığı durum (UC-01 E2, NFR-09) manuel turlarda pratik olarak denenemez. Bunlar #46'daki otomatik testlerde
  doğrulanmalıdır.
- **Açık nokta:** Requirements Specification, bir admin'in mobil uygulamaya giriş yapınca ne göreceğini
  tanımlamıyor (UT-04: "web only"). Bu durum için senaryo yazılmadı.
