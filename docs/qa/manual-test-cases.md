# HiveITU Manuel Test Senaryoları

> **Issue:** #47 (Q-07) · **WBS:** WBS-14.5 · **Sahip:** M-05, M-02 · **Durum:** İncelemede (PR #60)
> **Son güncelleme:** 2026-12-15
>
> **Kaynaklar:** Requirements Specification v1.1 (§2.1 FR doğrulama koşulları, §2.2 NFR'ler, §3.4 use case'ler);
> test stratejisi `docs/qa/test-strategy.md` (#45, PR #58); auth API (#7, PR #65); ders talebi (#91, PR #98);
> rol ve askı CLI'ı (#81, PR #95); topluluklar (#15, PR #101); başlıklar ve yorumlar (#15, PR #102); bildirimler (#31, PR #105);
> içerik bildirme ve moderasyon kuyruğu (#34, PR #186); check-in ve rozetler (#29, PR #191); soru önbelleği (#41, PR #147);
> yönetim uçları: CSV ve imza eşiği (#34, PR #177); otomatik içerik kontrolü (#34, PR #202, #222); dilekçe taslağı (#154, PR #209).
>
> `TBD` ile işaretli alanlar ekip kararı bekler. `TODO` ile işaretli alanlar yalnızca eksik bilgidir.

---

## 1. Kurallar

- **Senaryo kimliği:** `MT-US<no>-<sıra>`. Kimlik ve "İlgili US" kuralları test stratejisinin §5 bölümündedir.
- **Öncelik:** P1, P2 ve P3 tanımları ile hikâyelerin öncelikleri test stratejisinin §11 bölümündedir.
  - P1 senaryoları her turda, ✓ işaretli tüm platformlarda çalıştırılır.
  - Kayıt, giriş ve rol bazlı erişim (US-01, US-02) gereksinim önceliğinden bağımsız olarak her zaman P1'dir.
  - Bu belgede P3 senaryosu yoktur. P3 kontrolleri (görünüm, boş ekranlar, metinler) yalnızca web'de, regresyon
    penceresinde yapılır.
- **Platform sütunları:** ✓ senaryonun o platformda çalıştırılacağını, — özelliğin o platformda olmadığını gösterir.
  P2 senaryoları her turda web ve Android'de, iOS'ta ise regresyondan önce en az bir kez çalıştırılır (test stratejisi §11).
  - Moderasyon ve admin ekranları yalnızca web'dedir.
  - Ders özellikleri mobilde WebView ile açılır.
- **Sonuçlar:** Senaryolar burada yazılır; her turun sonuçları test stratejisinin §9 bölümündeki kayıt şablonuna yazılır.
- **Turlar** (test stratejisi §9 ve §12):
  - **Tur 1 (7 Aralık, tamamlandı):** Yalnızca auth API (#65). 54/54 + 11/11 = 65/65 kontrol geçti (kayıt: PR #99).
    Hangi senaryoların nasıl çalıştırıldığı §7'dedir.
  - **Regresyon penceresi (14–18 Aralık):** Tur 2'nin yerine geçer. Tüm P1 ve P2 senaryoları Railway ortamında
    çalıştırılır. Çıkış kriteri: tüm P1 ve P2 senaryoları geçmiş, açık Kritik veya Yüksek hata yok.
  - **Ekran yoksa API düzeyinde:** Regresyon penceresinde bir özelliğin web veya mobil ekranı yoksa senaryo, Tur 1'deki
    gibi API üzerinden (Swagger veya `curl`) çalıştırılır (§7.1). Platform sütunları o zaman uygulanmaz; kayıt şablonunda
    Platform sütununa `API` yazılır. Ekrana ait beklenen sonuçlar (görünüm, yönlendirme) "ekran yok" notuyla kaydedilir.
    P1 senaryolarının beklenen API yanıtları (durum ve hata kodu) §8'dedir.
  - **⏳ işareti:** Senaryo, henüz `main`'de olmayan bir işe bağlıdır: merge edilmemiş bir PR'a **veya** henüz
    başlanmamış (PR'ı olmayan) bir issue'ya. İşaret, PR ya da issue numarasıyla başlıkta yazar (ör. `⏳ #42`).
    Senaryonun yalnızca bir adımı ya da beklenen sonucu bağlıysa işaret o satırdadır; senaryonun geri kalanı çalıştırılır.
    Bağlı iş regresyondan önce merge edilmezse senaryo (ya da o adım) kayıtta "çalıştırılamaz (merge edilmedi)" olarak
    işaretlenir ve çıkış kriterine sayılmaz. İş merge edilince işaret kaldırılır.
  - **Code freeze (25 Aralık) sonrası:** Her Kritik hata düzeltmesinden sonra tüm P1 senaryoları yeniden çalıştırılır.

## 2. Test Hesapları ve Ortam

| Hesap | Rol | Not |
|---|---|---|
| `ogrenci-a` | Öğrenci | Ana test hesabı |
| `ogrenci-b` | Öğrenci | İkinci kullanıcının gördüğünü kontrol etmek için |
| `ogrenci-c` | Öğrenci | X topluluğuna hiç üye olmayan kullanıcı |
| `moderator-x` | Öğrenci + X dersinin topluluk moderatörü | Yalnızca X topluluğunda moderatör |
| `kulup-temsilcisi` | Öğrenci + K kulübünün temsilcisi | Yalnızca K kulübü adına etkinlik yayımlar |
| `demo` | Ekibin demo hesabı | Demo modu (FR-35) bu hesapta açıktır: admin `PUT /admin/users/{id}/demo` `{"is_demo": true}` ile işaretler (#196) |
| `ogrenci-d` | Öğrenci, MT-US13-06 süresince demo hesabı | Her turda yeni açılır; senaryo sonunda demo işareti kaldırılır |
| `admin` | Administrator | Yalnızca web |
| `dogrulanmamis` | Öğrenci, e-postası doğrulanmamış | US-01 senaryoları için |

- **Hesapların oluşturulması:** Rol atama ve askıya alma için henüz endpoint veya ekran yoktur (§7.4).
  Moderatör, kulüp temsilcisi ve admin hesapları, var olan bir hesaba rol atayan komut satırı aracıyla hazırlanacak
  (#81, `services/api/scripts/manage_users.py set-roles … / set-status …`; #95 ile `main`'de, ayrıntılar §7.4).
- **Cihazlar ve sorumlular** (test stratejisi §10.2'den; asıl kaynak orasıdır):

| Platform | Ortam | Sorumlu |
|---|---|---|
| Web | Chrome (güncel), masaüstü | Tüm ekip |
| Web | Firefox (güncel), masaüstü | M-03 (Hamza) |
| Web | Safari (güncel), masaüstü | M-01 (Yusuf) |
| Web | Safari iOS ve Chrome Android, 360px | iOS ve Android cihazlarının sorumluları |
| Android | Gerçek cihaz, Expo Go | M-03 (Hamza) |
| iOS | Simülatör, Expo Go | M-01 (Yusuf) |
| iOS | Gerçek iPhone, Expo Go (check-in senaryoları) | `TODO` (sahibi) |

- **Ortam:** Test stratejisinin §7 bölümüne göre.
  - Railway hazır olana kadar yerel `docker compose up` kullanılır. Doğrulama bağlantısı, e-posta yerine backend konsolunda görünür.
  - Railway hazır olduktan sonra bağlantı gerçek `@itu.edu.tr` posta kutusuna gelir.
- **Regresyon öncesi ortam kontrolü** (her test gününün başında, Railway'de):
  1. `GET /api/v1/health` → `status: ok`, `env: prod`, `commit` test edilen `main` commit'iyle aynı (#88, PR #100).
  2. `railway ssh --service api -- alembic current` → repodaki head (`alembic heads`). Health kontrolü veritabanına
     dokunmadığı için eksik migration'ı göstermez (#103).
  3. İkisinden biri tutmazsa senaryolara başlanmaz; durum M-01 ve M-05'e bildirilir.

## 3. Hikâye → Senaryo İzlenebilirliği

| US | Öncelik | Senaryolar |
|---|---|---|
| US-01 | Must · P1 | MT-US01-01 … MT-US01-06 |
| US-02 | Must · P1 | MT-US02-01 … MT-US02-04 |
| US-03 | Must · P1 | MT-US03-01 … MT-US03-06 (P1), MT-US03-07, MT-US03-08 (P2) |
| US-04 | Must · P1 | MT-US04-01 … MT-US04-07 (P1), MT-US04-08 (P2) |
| US-05 | Must · P1 | MT-US05-01 … MT-US05-05 |
| US-06 | Should · P2 | MT-US06-01 |
| US-07 | Must · P1 | MT-US07-01 … MT-US07-06 |
| US-08 | Must · P1 | MT-US08-01 … MT-US08-04 |
| US-09 | Must · P1 | MT-US09-01 … MT-US09-04 |
| US-10 | Must · P1 | MT-US10-01, MT-US10-02 |
| US-11 | Should · P2 (kapasite: P1) | MT-US11-01 (P1), MT-US11-02 … MT-US11-04 |
| US-12 | Should · P2 | MT-US12-01 … MT-US12-08 |
| US-13 | Should · P2 (check-in ve konum gizliliği: P1) | MT-US13-01 … MT-US13-03 (P1), MT-US13-04 … MT-US13-06 |
| US-14 | Should · P2 (bildirim yetkisi: P1) | MT-US14-01 … MT-US14-05, MT-US14-06 (P1) |
| US-15 | Must · P1 | MT-US15-01, MT-US15-02 (ayrıca MT-US01-06) |
| US-16 | Must · P1 | MT-US16-01 … MT-US16-11 (ayrıca MT-US10-02) |
| US-17 | Must · P1 (kulüp ve lokasyon: P2) | MT-US17-01, MT-US17-02 (ayrıca MT-US02-03, MT-US02-04, MT-US04-07, MT-US05-04; P2: MT-US12-07, MT-US12-08) |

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
| MT-US03-05 | Listedeki dersi tekrar eklemek ikinci kayıt oluşturmaz | — | FR-07, FR-08; UC-03 | P1 | ✓ | ✓ | ✓ |
| MT-US03-06 | Derse ait olmayan şube seçilemez; sayılar değişmez | — | FR-07; UC-03 | P1 | ✓ | ✓ | ✓ |
| MT-US04-01 | Topluluğa katılmak üyelere özel içeriği açar | — | FR-09; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-02 | Üye başlık açar ve yorum yazar; diğer üye görür | — | FR-11; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-03 | Açık başlıktaki yeni yorum 10 saniye içinde, sayfa yenilenmeden görünür | — | FR-12; UC-04 | P1 | ✓ | ✓ | ✓ |
| MT-US04-04 | Boş başlık ve yorum gönderilemez | — | FR-11; UC-04 E1 | P1 | ✓ | ✓ | ✓ |
| MT-US04-05 | Topluluktan ayrılınca üyelere özel içerik gizlenir | — | FR-09; UC-04 A2 | P1 | ✓ | ✓ | ✓ |
| MT-US04-06 | Admin, moderatörü olmadığı bir toplulukta duyuru yayımlar | US-02 | FR-10; UC-04 A1 | P1 | ✓ | — | — |
| MT-US04-07 | Admin moderatör atar ve kaldırır; kaldırılan moderatör duyuru yayımlayamaz | US-02, US-17 | FR-04, FR-10, FR-43; UC-16 A3 | P1 | ✓ | — | — |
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
| MT-US07-06 | Sahip sahipliği bir üyeye devreder; eski sahip ayrılabilir, yeni sahip ayrılamaz | — | FR-20 (#108) | P1 | ✓ | ✓ | ✓ |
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
| MT-US11-01 | Kapasitesi dolan ilana katılım reddedilir; ayrılan kişinin yeri açılır | — | FR-29; NFR-07; UC-10 E1, A1 | P1 | ✓ | ✓ | ✓ |
| MT-US13-01 | Yarıçap içinde check-in yapılır | — | FR-33; NFR-07; UC-13 | P1 | — | ✓ | ✓ |
| MT-US13-02 | Yarıçap dışında check-in reddedilir ve mesafe gösterilir | — | FR-33; UC-13 E1 | P1 | — | ✓ | ✓ |
| MT-US13-03 | Konum izni yokken izin istenir; konum yalnızca check-in anında okunur | — | FR-33; NFR-10; UC-13 E2 | P1 | — | ✓ | ✓ |
| MT-US14-06 | Kullanıcı başkasının bildirimini okundu yapamaz | US-02 | FR-37; NFR-01 | P1 | ✓ | ✓ | ✓ |
| MT-US15-01 | Ders özellikleri uygulamada aynı hesap ve verilerle açılır | US-03, US-04, US-05, US-07, US-09 | FR-39; UC-17 | P1 | — | ✓ | ✓ |
| MT-US15-02 | Bağlantı yokken ders özelliği yeniden denemeyi önerir | — | FR-39; UC-17 E1 | P1 | — | ✓ | ✓ |
| MT-US16-01 | Bildirilen başlık ve yorum moderatörün kuyruğuna düşer ve kaldırılır | US-04 | FR-40, FR-42; UC-15 | P1 | ✓ | ✓ | ✓ |
| MT-US16-02 | Bildirilen ilan yalnızca admin kuyruğuna düşer | US-11 | FR-40, FR-42; UC-15 | P1 | ✓ | ✓ | ✓ |
| MT-US16-03 | Moderatörün reddettiği bildirim kuyruktan çıkar; içerik görünür kalır | — | FR-42; UC-15 A2 | P1 | ✓ | — | — |
| MT-US16-04 | Otomatik kontrol uygunsuz yorumu işaretler; yorum görünür kalır | — | FR-41; UC-15 A1 | P1 | ✓ | ✓ | ✓ |
| MT-US16-05 | Moderatör kendi içeriği hakkında karar veremez; başka moderatör ya da admin verir | US-02 | FR-04, FR-42; UC-15 | P1 | ✓ | — | — |
| MT-US16-06 | Kendi içeriği, ikinci bildirim, üye olmayan ve kaldırılmış öğe bildirilemez | US-04 | FR-40; UC-15 | P1 | ✓ | ✓ | ✓ |
| MT-US16-07 | Reddedilen öğe başka kullanıcının bildirimiyle kuyruğa döner; aynı kullanıcı yeniden açamaz | — | FR-40, FR-42; UC-15 A2 | P1 | ✓ | — | — |
| MT-US16-08 | Moderatör yalnızca atandığı topluluğun kuyruğunu görür; admin hepsini görür | US-02 | FR-04, FR-42; UC-15 | P1 | ✓ | — | — |
| MT-US16-09 | Kaldırılan başlıkta yorum metinleri görünmez ve yorumlar bildirilemez | US-04 | FR-40, FR-42; UC-15 | P1 | ✓ | ✓ | ✓ |
| MT-US16-10 | Çok bildirilen içerik görünür kalır; kuyrukta bildirilen metin güncel metinle görünür | — | FR-40, FR-42; UC-15 | P1 | ✓ | — | — |
| MT-US16-11 | Kaldırma bildiriminde bildiren, gerekçe ve moderatör adı yoktur | US-14 | FR-36 e, FR-42; UC-15 | P1 | ✓ | ✓ | ✓ |
| MT-US17-01 | Ders listesi CSV'si yüklenir; hatalı satırlar nedenleriyle listelenir | US-03 | FR-44; UC-16 | P1 | ✓ | — | — |
| MT-US17-02 | Sütunları yanlış CSV tamamen reddedilir | — | FR-44; UC-16 E1 | P1 | ✓ | — | — |
| MT-US03-07 | Şube seçmeden eklemek yalnızca talep sayısını artırır | — | FR-07, FR-08; UC-03 | P2 | ✓ | ✓ | ✓ |
| MT-US03-08 | Aynı dersi aynı anda iki kez eklemek tek kayıt bırakır | — | FR-07, FR-08; UC-03 | P2 | ✓ | ✓ | ✓ |
| MT-US04-08 | Topluluğa iki kez katılmak tek üyelik bırakır | — | FR-09; UC-04 | P2 | ✓ | ✓ | ✓ |
| MT-US06-01 | İmzalayan, kendi imza tarihi, adı ve e-postası yazan PDF'i görüntüler ve indirir | — | FR-16; UC-05 A3 | P2 | ✓ | ✓ | ✓ |
| MT-US11-02 | İlan oluşturulur ve kategoriye göre filtrelenir | — | FR-28; UC-10 | P2 | ✓ | ✓ | ✓ |
| MT-US11-03 | Geçmiş saatli ilan yayımlanmaz | — | FR-28; UC-10 E2 | P2 | ✓ | ✓ | ✓ |
| MT-US11-04 | İlan düzenlenir ve iptal edilir | — | FR-28; UC-10 A2 | P2 | ✓ | ✓ | ✓ |
| MT-US12-01 | Kulüp temsilcisi yalnızca kendi kulübü adına etkinlik yayımlar | — | FR-30, FR-47; UC-11 | P2 | ✓ | — | — |
| MT-US12-02 | Bitişi başlangıcından önce olan etkinlik yayımlanmaz | — | FR-30; UC-11 E1 | P2 | ✓ | — | — |
| MT-US12-03 | Etkinlik düzenlenir ve iptal edilir; takvim ve harita güncellenir | — | FR-30; UC-11 A1 | P2 | ✓ | — | — |
| MT-US12-04 | Etkinlikler takvimde ve haritada görünür; ayrıntı açılır | — | FR-31; UC-12 | P2 | ✓ | ✓ | ✓ |
| MT-US12-05 | "Şu an" filtresi yalnızca devam eden etkinlikleri gösterir | — | FR-32; UC-12 A1 | P2 | ✓ | ✓ | ✓ |
| MT-US12-06 | Etkinlik yokken takvimde mesaj görünür | — | FR-31; UC-12 E1 | P2 | ✓ | — | — |
| MT-US12-07 | Admin kulüp oluşturur ve kulüp temsilcisi atar | US-17 | FR-47; UC-16 A2 | P2 | ✓ | — | — |
| MT-US12-08 | Admin lokasyon ekler, düzenler, kaldırır; yaklaşan etkinliği olan lokasyon kaldırılamaz | US-13, US-17 | FR-45; UC-16 A1 | P2 | ✓ | — | — |
| MT-US13-04 | İlk check-in lokasyon rozeti verir; aynı lokasyonda tekrar check-in hiçbir rozeti ilerletmez | — | FR-34; UC-13, UC-13 A1 | P2 | — | ✓ | ✓ |
| MT-US13-05 | Demo modu yalnızca demo hesabında açılır ve seçilen lokasyonla check-in yapar | — | FR-35; UC-13 A2 | P2 | — | ✓ | ✓ |
| MT-US13-06 | Aktivite rozetleri 1, 5, 10 ve 23 farklı lokasyonda verilir | US-14 | FR-34, FR-36 g; UC-13 A1 | P2 | — | ✓ | ✓ |
| MT-US14-01 | Yanıt bildirimi gelir; okununca okunmamış sayısı azalır; tümü okundu işaretlenir | US-04 | FR-36 a, FR-37; UC-14, UC-14 A1 | P2 | ✓ | ✓ | ✓ |
| MT-US14-02 | FR-36'daki her olay doğru kişiye tek bildirim oluşturur | US-07, US-05, US-16, US-11, US-13 | FR-36 b–g | P2 | ✓ | ✓ | ✓ |
| MT-US14-03 | Profil rozetleri, toplulukları ve aktif ilanları gösterir | — | FR-38; UC-14 A2 | P2 | ✓ | ✓ | ✓ |
| MT-US14-04 | Gizlenen lokasyon rozetleri başkalarına görünmez | US-13 | FR-48; UC-14 A3 | P2 | ✓ | ✓ | ✓ |
| MT-US14-05 | Artık olmayan bir öğenin bildirimi açılınca mesaj görünür | — | FR-37; UC-14 E1 | P2 | ✓ | ✓ | ✓ |

## 5. Senaryolar

### US-01 — Kayıt, doğrulama ve giriş

#### MT-US01-01 — ITU adresiyle kayıt, doğrulama, giriş ve çıkış

- **Ön koşul:** Test eden kişinin daha önce kaydolmamış bir `@itu.edu.tr` adresi var.
- **Adımlar:**
  1. Kayıt ekranında ad, `@itu.edu.tr` adresi ve şifre girip kaydol.
  2. Gelen doğrulama bağlantısını aç ve istenen şifreyi (1. adımdaki şifre) gir (§7.5, madde 3).
  3. Aynı adres ve şifreyle giriş yap.
  4. Çıkış yap.
- **Beklenen sonuç:**
  - 1. adımdan sonra doğrulama bağlantısının gönderildiği söylenir.
  - 2. adımda bağlantı şifre sorar; doğru şifre girilince hesap doğrulanır ve giriş ekranı açılır.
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

#### MT-US01-03 — Kayıtlı adresle ikinci kayıt

- **Ön koşul:** `ogrenci-a` (doğrulanmış) ve `dogrulanmamis` hesapları var.
- **Adımlar:**
  1. `ogrenci-a`'nın adresiyle yeniden kaydolmayı dene.
  2. `dogrulanmamis` hesabın adresiyle, farklı bir ad ve şifreyle yeniden kaydol.
  3. Gelen bağlantıyı önce eski şifreyle, sonra yeni şifreyle aç.
- **Beklenen sonuç:**
  - 1. adımda ikinci hesap oluşmaz ve giriş yapma önerilir.
  - 2. adımda ikinci hesap oluşmaz. Mevcut doğrulanmamış hesabın adı ve şifresi yenilenir ve yeni bir doğrulama
    bağlantısı gönderilir. Son bağlantı 60 saniye içinde gönderildiyse yeni e-posta gelmez; önceki bağlantı geçerli kalır.
  - 3. adımda eski şifreyle doğrulama reddedilir, yeni şifreyle hesap doğrulanır.
- **Not:** Bu davranış UC-01 A1'deki "yeniden gönderme seçeneği"nden bilinçli olarak farklıdır. Ekip kararı
  ADR-0007 §3.4'e (#68) dayanır: hesabın başkasının şifresiyle doğrulanmasını (account pre-hijacking) engeller.

#### MT-US01-04 — Doğrulanmamış hesap giriş yapamaz, süresi dolmuş bağlantıda yeni bağlantı gelir

- **Ön koşul:** `dogrulanmamis` hesabı var. Bu hesabın süresi dolmuş bir doğrulama bağlantısı da var.
- **Adımlar:**
  1. `dogrulanmamis` ile giriş yapmayı dene.
  2. Süresi dolmuş bağlantıyı aç.
  3. E-postayla kendiliğinden gelen yeni bağlantıyı aç.
  4. Yeniden giriş yap.
- **Beklenen sonuç:**
  - 1. adımda giriş reddedilir ve yeni doğrulama bağlantısı isteme seçeneği sunulur.
  - 2. adımda bağlantı kabul edilmez, kullanıcıdan bir şey istenmeden yeni bağlantı gönderilir ve bu söylenir
    (UC-01 A2). Aynı eski bağlantı tekrar açılırsa geçersiz sayılır ve yeni e-posta gelmez.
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

#### MT-US02-02 — Moderatör yalnızca kendi topluluğunda duyuru yayımlar (#101)

- **Ön koşul:** `moderator-x` web'de giriş yapmış. Y dersinin topluluğunda moderatör değil ama üye.
- **Adımlar:**
  1. X topluluğunda bir duyuru yayımla.
  2. Y topluluğunu aç ve duyuru yayımlama seçeneğini ara.
  3. `ogrenci-b` ile X topluluğunu aç.
- **Beklenen sonuç:**
  - 1. adımda duyuru yayımlanır ve en üstte görünür.
  - 2. adımda Y topluluğunda duyuru yayımlama seçeneği yoktur.
  - 3. adımda `ogrenci-b` duyuruyu en üstte görür.

#### MT-US02-03 — Admin'in yaptığı rol değişikliği kullanıcının sonraki isteğinde geçerli olur (#101)

- **Ön koşul:** `admin` ve `ogrenci-b` web'de, iki ayrı tarayıcıda giriş yapmış.
- **Atama:** `admin`, moderatörü X topluluğunun sayfasındaki üye listesinden atar ve kaldırır (API: `PUT` / `DELETE
  /api/v1/communities/{id}/moderators/{user_id}`). Atama moderatör rolünü kendisi verir; önce `manage_users.py` ile rol
  vermek gerekmez (#407). Atamayı kaldırmak rolü geri almaz.
- **Adımlar:**
  1. `admin` ile `ogrenci-b`'ye X topluluğunun moderatör rolünü ver.
  2. `ogrenci-b`'nin tarayıcısında, çıkış yapmadan X topluluğunu yeniden yükle.
  3. `admin` ile bu rolü geri al ve 2. adımı tekrarla.
- **Beklenen sonuç:**
  - 2. adımda `ogrenci-b` duyuru yayımlama seçeneğini görür ve kullanabilir.
  - 3. adımda bu seçenek kaybolur. Önceden açılmış bir duyuru formu gönderilirse reddedilir.

#### MT-US02-04 — Askıya alınan kullanıcının girişi ve açık oturumları reddedilir

- **Ön koşul:** `ogrenci-b` web'de ve mobil uygulamada giriş yapmış. `admin` web'de giriş yapmış.
- **Admin ekranı yoksa:** Askıya alma ve askıyı kaldırma `manage_users.py set-status <email> suspended|active` ile yapılır
  (§7.4, #95). API düzeyinde karşılığı §7.3'tedir.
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

#### MT-US03-05 — Listedeki dersi tekrar eklemek ikinci kayıt oluşturmaz

- **Ön koşul:** Z dersi `ogrenci-a`'nın listesinde, bir eğitmen seçili. Z dersinin talep ve eğitmen sayıları not edildi.
- **Adımlar:**
  1. `ogrenci-a` ile Z dersini aynı eğitmenle yeniden "almak istiyorum" listesine ekle
     (API: aynı `crn` ile `PUT /api/v1/courses/{id}/demand`).
  2. `ogrenci-a`'nın listesini aç (`GET /api/v1/courses/demands/me`).
  3. `ogrenci-b` ile Z dersini aç.
- **Beklenen sonuç:**
  - 1. adımda hata yoktur.
  - 2. adımda Z dersi listede **bir kez** görünür.
  - 3. adımda talep ve eğitmen sayıları değişmemiştir.

#### MT-US03-06 — Derse ait olmayan şube seçilemez; sayılar değişmez

- **Ön koşul:** `ogrenci-a` giriş yapmış. Z dersinin talep ve eğitmen sayıları not edildi. Başka bir Y dersinin bir CRN'i not edildi.
- **Adımlar:**
  1. `ogrenci-a` ile Z dersini Y dersinin CRN'iyle eklemeyi dene.
  2. Var olmayan bir CRN'le (ör. `99999`) eklemeyi dene.
  3. `ogrenci-b` ile Z dersini aç.
- **Beklenen sonuç:**
  - 1. ve 2. adımlarda istek reddedilir: "<CRN> CRN'li şube bu dersin aktif şubeleri arasında yok."
    (API: 422 `SECTION_INVALID`).
  - Z dersi `ogrenci-a`'nın listesine eklenmemiştir (önceden listedeyse seçili eğitmeni değişmemiştir).
  - 3. adımda sayılar değişmemiştir.

#### MT-US03-07 — Şube seçmeden eklemek yalnızca talep sayısını artırır (P2)

- **Ön koşul:** Z dersi `ogrenci-a`'nın listesinde değil. Z dersinin talep ve eğitmen sayıları not edildi.
- **Adımlar:**
  1. `ogrenci-a` ile Z dersini eğitmen seçmeden ekle (API: `crn` gönderilmez ya da `null`; boş metin `""` 422 döner).
  2. `ogrenci-a`'nın listesini aç.
  3. `ogrenci-b` ile Z dersini aç.
- **Beklenen sonuç:**
  - 2. adımda Z dersi listededir; eğitmen seçilmemiş görünür.
  - 3. adımda talep sayısı 1 artmıştır; hiçbir eğitmenin sayısı değişmemiştir.

#### MT-US03-08 — Aynı dersi aynı anda iki kez eklemek tek kayıt bırakır (P2)

- **Ön koşul:** Z dersi `ogrenci-a`'nın listesinde değil. `ogrenci-a` iki sekmede (ya da web ve mobilde) giriş yapmış.
  Z dersinin talep sayısı not edildi.
- **Adımlar:**
  1. İki sekmede Z dersini olabildiğince aynı anda ekle; ya da tek sekmede ekleme düğmesine hızlıca iki kez bas.
     (API: aynı `PUT` isteğini iki terminalden aynı anda gönder.)
  2. `ogrenci-a`'nın listesini aç.
  3. `ogrenci-b` ile Z dersini aç.
- **Beklenen sonuç:**
  - 1. adımda iki istek de başarılı döner; hata mesajı ya da sunucu hatası (500) görünmez.
  - 2. adımda Z dersi bir kez listededir.
  - 3. adımda talep sayısı yalnızca 1 artmıştır.
- **Not:** Eşzamanlılık otomatik testle de doğrulanır (#98, `test_many_concurrent_adds_on_separate_connections_leave_one_row`).
  Bu senaryo gerçek ağ ve Railway veritabanı üzerinde kullanıcı tarafını kontrol eder.

### US-04 — Ders toplulukları

#### MT-US04-01 — Topluluğa katılmak üyelere özel içeriği açar (#102)

- **Ön koşul:** `ogrenci-a` giriş yapmış ve X topluluğuna üye değil. X'te en az bir duyuru, başlık, doküman ve çalışma grubu var.
- **Adımlar:**
  1. X topluluğunu aç.
  2. Topluluğa katıl.
- **Beklenen sonuç:**
  - 1. adımda topluluğun adı ve duyuruları görünür.
  - 1. adımda başlıklar, dokümanlar ve çalışma grupları görünmez.
  - 2. adımdan sonra başlıklar, dokümanlar ve çalışma grupları görünür.

#### MT-US04-02 — Üye başlık açar ve yorum yazar; diğer üye görür (#102)

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` X topluluğuna üye.
- **Adımlar:**
  1. `ogrenci-a` ile X'te bir başlık aç.
  2. `ogrenci-b` ile başlığa bir yorum yaz.
  3. `ogrenci-a` ile başlığı yeniden aç.
- **Beklenen sonuç:**
  - 2. adımda `ogrenci-b` başlığı görür ve yorumu gönderilir.
  - 3. adımda `ogrenci-a` yorumu görür.

#### MT-US04-03 — Açık başlıktaki yeni yorum 10 saniye içinde, sayfa yenilenmeden görünür (#102)

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` X topluluğuna üye. Bir başlık var. İkisi farklı cihazlarda (ör. web ve mobil) aynı başlığı açmış.
- **Adımlar:**
  1. `ogrenci-b` ile başlığa yorum yaz ve gönderme anını not et.
  2. `ogrenci-a`'nın ekranında, sayfayı yenilemeden bekle.
- **Beklenen sonuç:**
  - Yorum `ogrenci-a`'nın ekranında en geç 10 saniye içinde, sayfa yenilenmeden görünür.

#### MT-US04-04 — Boş başlık ve yorum gönderilemez (#102)

- **Ön koşul:** `ogrenci-a` X topluluğuna üye.
- **Adımlar:**
  1. Metni boş bırakarak başlık açmayı dene.
  2. Yalnızca boşluklardan oluşan bir yorum göndermeyi dene.
- **Beklenen sonuç:**
  - İki denemede de içerik gönderilmez ve metin girilmesi istenir.
  - Başlık listesinde ve başlıkta boş bir kayıt oluşmaz.

#### MT-US04-05 — Topluluktan ayrılınca üyelere özel içerik gizlenir (#102)

- **Ön koşul:** `ogrenci-a` X topluluğuna üye.
- **Adımlar:**
  1. X topluluğundan ayrıl.
  2. X topluluğunu yeniden aç.
  3. (Yalnızca web) Ayrılmadan önce not edilen bir başlığın adresini tarayıcıya doğrudan yaz.
- **Beklenen sonuç:**
  - 2. adımda yalnızca topluluğun adı ve duyuruları görünür.
  - 3. adımda başlık açılmaz.

#### MT-US04-06 — Admin, moderatörü olmadığı bir toplulukta duyuru yayımlar (#101)

- **Ön koşul:** `admin` web'de giriş yapmış. X topluluğunda moderatör rolü yok.
- **Adımlar:**
  1. `admin` ile X topluluğunda bir duyuru yayımla.
  2. `ogrenci-a` ile X topluluğunu aç.
- **Beklenen sonuç:**
  - 1. adımda duyuru yayımlanır.
  - 2. adımda duyuru en üstte görünür.

#### MT-US04-07 — Admin moderatör atar ve kaldırır; kaldırılan moderatör duyuru yayımlayamaz (#101)

- **Ön koşul:** `admin` web'de giriş yapmış. `ogrenci-b`'nin topluluk moderatörü rolü var
  (`manage_users.py set-roles <email> student community_moderator`), ama X topluluğunda moderatör değil.
  `ogrenci-a` X topluluğuna üye.
- **Adımlar:**
  1. `admin` ile `ogrenci-b`'yi X topluluğunun moderatörü yap (API: `PUT /api/v1/communities/{id}/moderators/{user_id}`).
  2. `ogrenci-b` ile X topluluğunda bir duyuru yayımla.
  3. `admin` ile `ogrenci-b`'nin X moderatörlüğünü kaldır (API: `DELETE …/moderators/{user_id}`).
  4. `ogrenci-b` ile X topluluğunda yeniden duyuru yayımlamayı dene.
  5. `admin` ile topluluk moderatörü rolü olmayan `ogrenci-c`'yi X'in moderatörü yap.
  6. (temizlik) `admin` ile `ogrenci-c`'nin X moderatörlüğünü kaldır, sonra `ogrenci-c`'nin rolünü yeniden yalnızca
     öğrenci yap (kaldırma rolü geri almaz).
- **Beklenen sonuç:**
  - 2. adımda duyuru yayımlanır; `ogrenci-a` duyuruyu görür.
  - 4. adımda istek reddedilir (API: 403). 2. adımdaki duyuru yerinde kalır.
  - 5. adımda atama başarılı olur (API: 204) ve `ogrenci-c` topluluk moderatörü rolünü alır (#407).
  - 6. adımdan sonra `ogrenci-c`'nin tek rolü öğrencidir.

#### MT-US04-08 — Topluluğa iki kez katılmak tek üyelik bırakır (P2, #101)

- **Ön koşul:** `ogrenci-a` X topluluğuna üye değil. X'in üye sayısı not edildi.
- **Adımlar:**
  1. `ogrenci-a` ile X topluluğuna katıl düğmesine hızlıca iki kez bas; ya da iki sekmeden aynı anda katıl
     (API: `PUT /api/v1/communities/{id}/membership` iki kez).
  2. `ogrenci-a` ile topluluklarım listesini aç (`GET /api/v1/communities/mine`).
- **Beklenen sonuç:**
  - 1. adımda iki istek de başarılı döner; hata görünmez.
  - 2. adımda X bir kez listededir; X'in üye sayısı yalnızca 1 artmıştır.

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
  - **Eşik ekranı yoksa:** Eşik `admin` ile API'den okunur ve değiştirilir (§8): `GET /admin/petition-threshold`
    yanıtındaki `threshold` ve `source` not edilir, `PUT /admin/petition-threshold` ile `threshold: 2` yapılır. Yöneticinin
    değeri `PETITION_SIGNATURE_THRESHOLD` ayarından önce gelir; servis yeniden başlatılmaz. 5. adımda not edilen sayı
    aynı uçla geri yazılır. Not edilen `source` `config` ise değer aynı olur ama kaynak `admin` kalır; `unset` ise
    (`threshold: null`) eşik geri boşaltılamaz (silme ucu yok): bu durum kayıt şablonuna yazılır.
  - **Her çalıştırmada yeni ders kodu:** Açılmayan ders dilekçesinde ders kodu tekildir (#17 karar 4); aynı kodla ikinci
    dilekçe 409 `PETITION_DUPLICATE_COURSE` alır. Katalogda olmayan ve daha önceki hiçbir turda kullanılmamış bir kod
    seçilir (ör. `TST 1<gün><sıra>`, 2–4 harf + 3 rakam). Kullanılan kod kayıt şablonuna yazılır.
- **Adımlar:**
  1. `ogrenci-a` ile ön koşuldaki yeni ders koduyla "açılmayan ders" dilekçesi oluştur; ders adını ve gerekçeyi yaz, yayımla.
  2. `ogrenci-a` ile dilekçeyi imzala.
  3. `ogrenci-b` ile dilekçeyi imzala.
  4. `ogrenci-a` ve `ogrenci-b` ile topluluk listesini aç.
  5. `admin` ile imza eşiğini ön koşulda not edilen değere geri döndür (ekran yoksa ön koşuldaki gibi ayarla).
- **Beklenen sonuç:**
  - 1. adımda dilekçe listede imza sayısıyla görünür.
  - 3. adımdan sonra imza sayısı 2'ye ulaşır ve ders için bir topluluk oluşur.
  - 4. adımda iki öğrenci de yeni topluluğun üyesidir.
  - 5. adımdan sonra eşik eski değerindedir.

#### MT-US05-05 — Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz

- **Ön koşul:** `admin` mevcut imza eşiğini not etmiş ve eşiği 2 yapmış (eşik ekranı yoksa MT-US05-04'teki gibi
  `PUT /admin/petition-threshold`). Daha önce hiç kullanılmamış bir ders koduyla (MT-US05-04'teki kural; MT-US05-04'ün
  kodu da kullanılamaz) yeni bir açılmayan ders dilekçesi yayımlanmış.
- **Adımlar:**
  1. `ogrenci-a` ile dilekçeyi imzala, sonra imzayı geri çek.
  2. `ogrenci-b` ile dilekçeyi imzala.
  3. Dilekçe listesini ve topluluk listesini aç.
  4. `admin` ile imza eşiğini ön koşulda not edilen değere geri döndür (ekran yoksa MT-US05-04'teki gibi).
- **Beklenen sonuç:**
  - 3. adımda imza sayısı 1'dir.
  - 3. adımda dilekçe listede açık durur ve bu ders için topluluk oluşmamıştır.
  - 4. adımdan sonra eşik eski değerindedir.

### US-07 — Çalışma grupları

#### MT-US07-01 — Özel grup kurulur; davet kabul edilir ya da reddedilir; grup başlığına yazılır (#107)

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

#### MT-US07-02 — Açık gruba doğrudan katılınır (#107)

- **Ön koşul:** X'te `ogrenci-a`'nın kurduğu açık bir grup var. `ogrenci-b` X topluluğuna üye, gruba değil.
- **Adımlar:**
  1. `ogrenci-b` ile açık gruba katıl.
  2. Grup başlığını aç.
- **Beklenen sonuç:**
  - 1. adımda katılım hemen gerçekleşir; onay beklenmez.
  - 2. adımda başlık okunabilir ve yazılabilir.

#### MT-US07-03 — Özel gruba katılma isteği kabul ve reddedilir (#107)

- **Ön koşul:** `ogrenci-a`'nın X'te özel bir grubu var. `ogrenci-b` ve `moderator-x` X'e üye ama gruba değil.
- **Adımlar:**
  1. `ogrenci-b` ve `moderator-x` ile gruba katılma isteği gönder.
  2. `ogrenci-a` ile grup sayfasını aç; `ogrenci-b`'nin isteğini kabul et, `moderator-x`'inkini reddet.
  3. `ogrenci-b` ve `moderator-x` ile grup başlığını açmayı dene.
- **Beklenen sonuç:**
  - 1. adımdan sonra iki kişi de henüz grup üyesi değildir.
  - 2. adımda iki istek de grup sayfasında görünür.
  - 3. adımda `ogrenci-b` başlığı açar, `moderator-x` açamaz.

#### MT-US07-04 — Gruptan çıkarılan üye grup başlığına erişemez (#107)

- **Ön koşul:** `ogrenci-b`, `ogrenci-a`'nın grubunun üyesi ve grup başlığını açmış.
- **Adımlar:**
  1. `ogrenci-a` ile `ogrenci-b`'yi gruptan çıkar.
  2. `ogrenci-b` ile başlığı yenile ve yeni bir mesaj göndermeyi dene.
- **Beklenen sonuç:**
  - 2. adımda başlık açılmaz ve mesaj gönderilemez.

#### MT-US07-05 — Grup üyesi olmayan başlığı göremez; topluluk dışından kişi davet edilemez (#107)

- **Ön koşul:** X'te `ogrenci-a`'nın bir açık ve bir özel grubu var. `ogrenci-b` X'e üye ama gruplara değil. `ogrenci-c` X'e üye değil.
- **Adımlar:**
  1. `ogrenci-b` ile iki grubu da aç ve başlıklarına bakmayı dene.
  2. `ogrenci-a` ile `ogrenci-c`'yi özel gruba davet etmeyi dene.
- **Beklenen sonuç:**
  - 1. adımda iki grubun da başlığı görünmez; açık grupta yalnızca katılma seçeneği vardır.
  - 2. adımda davet gönderilmez ve neden açıklanır.

#### MT-US07-06 — Sahip sahipliği bir üyeye devreder; eski sahip ayrılabilir, yeni sahip ayrılamaz (#121)

- **Ön koşul:** X'te `ogrenci-a`'nın bir grubu var; `ogrenci-b` grubun üyesi. `moderator-x` X'e üye ama gruba değil.
- **Adımlar:**
  1. `ogrenci-a` ile sahipliği `moderator-x`'e devretmeyi dene.
  2. `ogrenci-a` ile sahipliği `ogrenci-b`'ye devret.
  3. `ogrenci-a` ile `moderator-x`'i gruba davet etmeyi dene.
  4. `ogrenci-b` ile gruptan ayrılmayı dene.
  5. `ogrenci-a` ile gruptan ayrıl.
- **Beklenen sonuç:**
  - 1. adımda devir yapılmaz ve neden açıklanır (yeni sahip grubun üyesi olmalı); sahip `ogrenci-a` kalır.
  - 2. adımdan sonra grup sayfasında sahip `ogrenci-b` görünür; `ogrenci-a` üye olarak kalır.
  - 3. adımda davet gönderilmez; artık yalnızca `ogrenci-b` davet edebilir.
  - 4. adımda `ogrenci-b` ayrılamaz (sahip ayrılamaz).
  - 5. adımda `ogrenci-a` gruptan ayrılır.
- **API karşılığı:** `PUT /api/v1/study-groups/{id}/owner` gövdesi `{"user_id": …}`. 1. adım → **422** `TARGET_NOT_GROUP_MEMBER`;
  2. adım → **200**, `owner.id` = `ogrenci-b`. 3. adım (`POST /{id}/invitations`) → **403** `NOT_GROUP_OWNER`.
  4. adım (`DELETE /{id}/membership`) → **409** `OWNER_CANNOT_LEAVE`; 5. adım → **204**.
- **Not:** Sahiplik devri FR-18–FR-21'de yoktur; #108'de sahibin topluluktan ayrılması sorununa çözüm olarak eklendi
  (seçenek 1, M-01, 2026-12-09). Sahip devretmeden topluluktan ayrılırsa grup donar; topluluğa dönünce devredebilir.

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
  2. `ogrenci-b` ile dokümanı aç ve soru listesine bak (⏳ #42: soru listesi).
  3. `ogrenci-b` ile S sorusunu aynen sor.
- **Beklenen sonuç:**
  - 2. adımda S'nin eski cevabı "önceki sürüme dayalı" olarak işaretlidir (⏳ #42).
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
  - Soru, dokümanın soru listesine eklenir (⏳ #42).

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
     Kayıt şimdilik yalnızca log satırıdır: **Railway'de API servisinin logları** (yerelde backend konsolu). Yeni cevap
     üretilince `AI kullanımı: module=slides operation=answer …`, saklanan cevap dönünce `qcache hit kind=exact qa_id=…`
     satırı yazılır.
- **Beklenen sonuç:**
  - 1. adımda MT-US09-01'deki cevap 1 saniye içinde gelir (NFR-04).
  - 2. adımda 1. adım için yeni bir `AI kullanımı: module=slides operation=answer` satırı yoktur; bunun yerine bir
    `qcache hit kind=exact` satırı vardır (FR-24).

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

- **Ön koşul:** X'teki bir dokümanda cevaplanmış bir S sorusu var. Cevabın `qa_id` ve `answer_version` değerleri
  not edilmiş (soru ucunun yanıtında gelir). `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `ogrenci-b` ile S'nin cevabını bir gerekçeyle bildir (`POST /reports`, `item_type: answer`, `item_id` = `qa_id`,
     `answer_version`).
  2. `moderator-x` ile moderasyon kuyruğunu aç ve cevabı kaldır.
  3. `ogrenci-a` ile S'yi aynen sor.
  4. `ogrenci-a` ile 1. adımdaki eski cevabı (eski `answer_version` ile) bildirmeyi dene.
- **Beklenen sonuç:**
  - 1. adımda bildirim kabul edilir (201).
  - 2. adımda bildirilen cevap, soru ve cevap metni ile gerekçesiyle kuyrukta görünür.
  - 2. adımdan sonra cevap "moderatör tarafından kaldırıldı" olarak görünür (⏳ #42: soru listesi).
  - 3. adımda saklanan cevap dönmez; yeni bir cevap üretilir. `qa_id` aynıdır, `answer_version` bir artmıştır.
  - 4. adımda bildirim reddedilir: 409 `ANSWER_VERSION_OUTDATED`, "Bu cevap yenilendi. Güncel cevabı bildirebilirsiniz."

### US-11 — İlanlar (P1 akış: kapasite)

#### MT-US11-01 — Kapasitesi dolan ilana katılım reddedilir; ayrılan kişinin yeri açılır

- **Ön koşul:** `ogrenci-a`, `ogrenci-b` ve `ogrenci-c` giriş yapmış.
- **Adımlar:**
  1. `ogrenci-a` ile kategori, yer, ileri bir saat ve kapasite 1 olan bir ilan oluştur.
  2. `ogrenci-b` ile ilana katıl.
  3. `ogrenci-c` ile ilana katılmayı dene.
  4. `ogrenci-b` ile ilandan ayrıl.
  5. `ogrenci-c` ile ilana yeniden katılmayı dene.
- **Beklenen sonuç:**
  - 2. adımda katılım kabul edilir ve boş yer 0 olur. Katılım, ilanlar sayfasından en fazla 3 adımda yapılır (NFR-07).
  - 3. adımda katılım reddedilir ve ilanın dolu olduğu söylenir.
  - 4. adımdan sonra boş yer 1 olur.
  - 5. adımda katılım kabul edilir.

### US-13 — Check-in (P1 akışlar: check-in ve konum gizliliği)

#### MT-US13-01 — Yarıçap içinde check-in yapılır (mobil adımlar ⏳ #30; API: §8)

- **Ön koşul:** Test eden kişi, check-in yarıçapı bilinen bir kampüs lokasyonunun yarıçapı içinde. `ogrenci-a` mobil uygulamada giriş yapmış ve konum izni vermiş.
- **Adımlar:**
  1. Check-in ekranını aç, lokasyonu seç ve check-in yap.
- **Beklenen sonuç:**
  - Check-in kabul edilir ve onaylanır.
  - Check-in, özelliğin ana ekranından en fazla 3 adımda yapılır (NFR-07). Bu madde yalnızca mobilde doğrulanır
    (⏳ #30); API karşılığı yoktur.

#### MT-US13-02 — Yarıçap dışında check-in reddedilir ve mesafe gösterilir (mobil adımlar ⏳ #30; API: §8)

- **Ön koşul:** Test eden kişi, lokasyonun yarıçapının belirgin biçimde dışında. `ogrenci-a` mobil uygulamada giriş yapmış ve konum izni vermiş.
- **Adımlar:**
  1. Lokasyonu seç ve check-in yapmayı dene.
- **Beklenen sonuç:**
  - Check-in reddedilir ve lokasyona olan mesafe ile check-in yarıçapı gösterilir.
  - Gösterilen mesafe 10 m'ye **yukarı** yuvarlanmıştır (ör. 61 m → 70 m, 60,5 m → 70 m). Böylece reddedilen
    check-in'de gösterilen mesafe hiçbir zaman yarıçapa eşit ya da ondan küçük görünmez.
  - Rozet koleksiyonunda değişiklik olmaz.

#### MT-US13-03 — Konum izni yokken izin istenir; konum yalnızca check-in anında okunur (⏳ #30)

- **Ön koşul:** `ogrenci-a` mobil uygulamada giriş yapmış. Uygulamanın konum izni işletim sistemi ayarlarından kapatılmış.
- **Adımlar:**
  1. Check-in yapmayı dene.
  2. İzni ver ve check-in yap.
  3. Uygulamayı arka plana al ve birkaç dakika bekle; işletim sisteminin konum göstergesini izle.
  4. Uygulamanın konum izni ayarına bak.
- **Beklenen sonuç:**
  - 1. adımda uygulama konum izni ister ve check-in yapılmaz.
  - 3. adımda uygulama arka plandayken konum göstergesi uygulama için yanmaz.
  - 4. adımda uygulama yalnızca "uygulamayı kullanırken" iznini istemiştir; "her zaman" izni istenmemiştir.

### US-15 — Mobilde ders özellikleri

#### MT-US15-01 — Ders özellikleri uygulamada aynı hesap ve verilerle açılır (⏳ #12)

- **Ön koşul:** `ogrenci-a` mobil uygulamada ve web'de giriş yapmış. X topluluğuna üye.
- **Adımlar:**
  1. Mobil uygulamada sırayla ders kataloğunu, X topluluğunu, dilekçeleri, çalışma gruplarını ve X'in doküman kütüphanesini aç.
  2. Web'de X topluluğunda bir başlık aç.
  3. Mobil uygulamada X topluluğunu yeniden aç.
- **Beklenen sonuç:**
  - 1. adımda her özellik uygulamanın içinde açılır; yeniden giriş istenmez ve harici tarayıcıya geçilmez.
  - 1. adımda web'in üst menüsü ve gezinme çubuğu görünmez (embed modu, Project Plan v1.2 WBS-11.2).
  - 1. adımda ekranlar yatay kaydırma gerektirmez (NFR-08).
  - 3. adımda web'de açılan başlık görünür.

#### MT-US15-02 — Bağlantı yokken ders özelliği yeniden denemeyi önerir (⏳ #12)

- **Ön koşul:** `ogrenci-a` mobil uygulamada giriş yapmış.
- **Adımlar:**
  1. Telefonu uçak moduna al.
  2. Bir ders özelliğini açmayı dene.
  3. Uçak modunu kapat ve yeniden denemeyi seç.
- **Beklenen sonuç:**
  - 2. adımda bağlantı olmadığı söylenir ve yeniden deneme seçeneği sunulur; uygulama çökmez ve boş ekran kalmaz.
  - 3. adımda özellik, yeniden giriş istenmeden açılır.

### US-16 — Moderasyon

#### MT-US16-01 — Bildirilen başlık ve yorum moderatörün kuyruğuna düşer ve kaldırılır

- **Ön koşul:** X'te `ogrenci-a`'nın bir başlığı ve bu başlıkta bir yorumu var. `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `ogrenci-b` ile başlığı ve yorumu birer gerekçeyle bildir.
  2. `moderator-x` ile moderasyon kuyruğunu aç.
  3. Yorumu kaldır.
  4. `ogrenci-b` ile başlığı yeniden aç.
- **Beklenen sonuç:**
  - 2. adımda iki öğe de gerekçeleriyle kuyrukta görünür.
  - 4. adımda yorumun yerinde "moderatör tarafından kaldırıldı" yazar ve yorum metni görünmez.

#### MT-US16-02 — Bildirilen ilan yalnızca admin kuyruğuna düşer

- **Ön koşul:** `ogrenci-a`'nın yayımlanmış bir ilanı var. `moderator-x` ve `admin` web'de giriş yapmış.
- **Adımlar:**
  1. `ogrenci-b` ile ilanı bir gerekçeyle bildir.
  2. `moderator-x` ile moderasyon kuyruğunu aç.
  3. `admin` ile moderasyon kuyruğunu aç ve ilanı kaldır.
- **Beklenen sonuç:**
  - 2. adımda ilan `moderator-x`'in kuyruğunda görünmez.
  - 3. adımda ilan admin kuyruğunda görünür. Kaldırıldıktan sonra ilan, ilanlar listesinde görünmez; ilanın kendi sayfasında
    "Bu ilan bir moderatör tarafından kaldırıldı." yazar.

#### MT-US16-03 — Moderatörün reddettiği bildirim kuyruktan çıkar; içerik görünür kalır

- **Ön koşul:** X'te bildirilmiş bir başlık `moderator-x`'in kuyruğunda.
- **Adımlar:**
  1. `moderator-x` ile bildirimi reddet.
  2. Kuyruğu yeniden aç.
  3. `ogrenci-a` ile başlığı aç.
- **Beklenen sonuç:**
  - 2. adımda öğe artık kuyrukta değildir.
  - 3. adımda başlık değişmeden görünür.

#### MT-US16-04 — Otomatik kontrol uygunsuz yorumu işaretler; yorum görünür kalır

- **Ön koşul:** Railway ortamı (gerçek AI sağlayıcısı). `ogrenci-a` X'e üye. `moderator-x` web'de giriş yapmış.
- **Adımlar:**
  1. `ogrenci-a` ile X'teki bir başlığa açıkça uygunsuz bir yorum yaz. Ekipçe önceden seçilmiş bir test metni kullan.
  2. `ogrenci-b` ile başlığı aç.
  3. `moderator-x` ile moderasyon kuyruğunu aç.
- **Beklenen sonuç:**
  - 2. adımda yorum görünür (işaretlenen içerik incelenene kadar yayında kalır).
  - 3. adımda yorum "otomatik işaretlendi" olarak kuyrukta görünür.

#### MT-US16-05 — Moderatör kendi içeriği hakkında karar veremez; başka moderatör ya da admin verir

- **Ön koşul:** X'te `moderator-x`'in bir başlığı (T) ve bir yorumu (K) var; `ogrenci-a` ikisini de bildirmiş.
  `admin` X'e katılmış ve X'te bir başlık (A) açmış; `ogrenci-a` A'yı da bildirmiş. `moderator-x` ve `admin` web'de giriş yapmış.
- **Adımlar:**
  1. `moderator-x` ile kuyrukta T'yi kaldırmayı ve K'yi reddetmeyi dene.
  2. `admin` ile K'yi reddet. (X'in başka bir moderatörü varsa bu adım onunla da yapılabilir.)
  3. `admin` ile T'yi kaldır.
  4. `admin` ile A'yı kaldır ve bildirim merkezini aç.
- **Beklenen sonuç:**
  - 1. adımda iki karar da reddedilir: 403 `CANNOT_MODERATE_OWN_ITEM`, "Kendi içeriğiniz hakkında karar veremezsiniz."
    T ve K kuyrukta açık kalır.
  - 2. adımda K reddedilir (200, `state: dismissed`).
  - 3. adımda T kaldırılır (200, `state: removed`); `moderator-x`'e bir kaldırma bildirimi gider (MT-US16-11).
  - 4. adımda A kaldırılır. Admin kendi içeriği hakkında karar verebilir; kendisine kaldırma bildirimi **gitmez**.

#### MT-US16-06 — Kendi içeriği, ikinci bildirim, üye olmayan ve kaldırılmış öğe bildirilemez

- **Ön koşul:** X'te `ogrenci-a`'nın bir başlığı (T) ve MT-US16-01'de kaldırılmış bir yorum (K) var. `ogrenci-c` X'e üye değil.
- **Adımlar:**
  1. `ogrenci-a` ile kendi başlığı T'yi bildirmeyi dene.
  2. `ogrenci-b` ile T'yi bildir, sonra bir kez daha bildirmeyi dene.
  3. `ogrenci-c` ile T'yi bildirmeyi dene (yalnızca API: üye olmayan başlığı ekranda göremez).
  4. `ogrenci-b` ile kaldırılmış K'yi bildirmeyi dene (yalnızca API: K'nin metni ve bildirme seçeneği ekranda yoktur).
  5. `moderator-x` ile kuyrukta T'ye bak.
- **Beklenen sonuç:**
  - 1. adımda 409 `CANNOT_REPORT_OWN_ITEM`, "Kendi içeriğinizi bildiremezsiniz."
  - 2. adımda ilk bildirim kabul edilir (201); ikincisi 409 `ALREADY_REPORTED`, "Bu içeriği zaten bildirdiniz."
  - 3. adımda 403 `COMMUNITY_MEMBERS_ONLY`, "Bu içeriği bildirmek için topluluğa katılın."
  - 4. adımda 409 `ITEM_REMOVED`, "Bu içerik bir moderatör tarafından kaldırıldı."
  - 5. adımda T'nin bildirim sayısı (`report_count`) 1'dir: geri çevrilen bildirme denemeleri sayılmaz.

#### MT-US16-07 — Reddedilen öğe başka kullanıcının bildirimiyle kuyruğa döner; aynı kullanıcı yeniden açamaz

- **Ön koşul:** MT-US16-03'teki gibi: X'te `ogrenci-a`'nın bir başlığını (T) `ogrenci-b` bildirmiş, `moderator-x` bildirimi
  reddetmiş. `kulup-temsilcisi` X'e üye (değilse katılır).
- **Adımlar:**
  1. `ogrenci-b` ile T'yi yeniden bildirmeyi dene.
  2. `moderator-x` ile açık öğeleri gösteren kuyruğu aç.
  3. `kulup-temsilcisi` ile T'yi bir gerekçeyle bildir.
  4. `moderator-x` ile kuyruğu yeniden aç.
- **Beklenen sonuç:**
  - 1. adımda 409 `ALREADY_REPORTED`; T reddedilmiş olarak kalır.
  - 2. adımda T açık öğeler arasında değildir.
  - 3. adımda bildirim kabul edilir (201).
  - 4. adımda T yeniden açıktır (`state: open`), `report_count: 2`; iki bildirim de gerekçesiyle görünür ve öğe
    açık öğelerin başındadır.

#### MT-US16-08 — Moderatör yalnızca atandığı topluluğun kuyruğunu görür; admin hepsini görür

- **Ön koşul:** X'te ve başka bir Y topluluğunda bildirilmiş birer öğe var. `moderator-x` yalnızca X'in moderatörü.
  `moderator-x` ve `admin` web'de giriş yapmış.
- **Adımlar:**
  1. `moderator-x` ile moderasyon kuyruğunu aç.
  2. `moderator-x` ile kuyruğu Y'ye göre süz (`GET /moderation/queue?community_id=<Y>`).
  3. `admin` ile kuyruğu aç.
  4. `admin` ile `moderator-x`'in X moderatörlüğünü kaldır (MT-US04-07); `moderator-x` ile kuyruğu yeniden aç.
  5. `admin` ile `moderator-x`'i X'e yeniden moderatör ata (temizlik).
- **Beklenen sonuç:**
  - 1. adımda yalnızca X'in öğesi görünür.
  - 2. adımda 403 `FORBIDDEN`; Y'nin öğesi gösterilmez.
  - 3. adımda iki öğe de görünür.
  - 4. adımda kuyruk boştur (200, `items: []`): moderatör rolü kalsa da atandığı topluluk yoktur.

#### MT-US16-09 — Kaldırılan başlıkta yorum metinleri görünmez ve yorumlar bildirilemez

- **Ön koşul:** X'te `ogrenci-a`'nın bir başlığı (T) ve bu başlıkta `ogrenci-b`'nin bir yorumu (K) var.
  `moderator-x`, bildirilen T'yi kaldırmış.
- **Adımlar:**
  1. `ogrenci-b` ile T'yi aç.
  2. `ogrenci-b` ile K'yi bildirmeyi dene (yalnızca API).
- **Beklenen sonuç:**
  - 1. adımda T'nin başlığı ve metni boştur, "moderatör tarafından kaldırıldı" yazar (`is_removed: true`). Yorumlar
    listelenir ama metinleri boştur (`body: null`). Yorumların kendi `is_removed` alanı `false` kalır: yorum
    kaldırılmadı, yalnızca başlığı kaldırıldı.
  - 2. adımda 409 `ITEM_REMOVED`.

#### MT-US16-10 — Çok bildirilen içerik görünür kalır; kuyrukta bildirilen metin güncel metinle görünür

- **Ön koşul:** X'te `ogrenci-a`'nın bir başlığı (T) var. `kulup-temsilcisi` X'e üye.
- **Adımlar:**
  1. `ogrenci-b`, `moderator-x` ve `kulup-temsilcisi` ile T'yi farklı gerekçelerle bildir.
  2. `ogrenci-a` ile T'yi aç.
  3. `moderator-x` ile kuyrukta T'yi aç.
- **Beklenen sonuç:**
  - 2. adımda T değişmeden görünür: bildirimler içeriği kendiliğinden gizlemez (ADR-0013 §5.2).
  - 3. adımda `report_count: 3`; üç gerekçe ve her bildirimin anındaki metin (`reported_texts`), güncel metnin
    (`current_text`) yanında görünür. Başlık ve yorumlar düzenlenemediği için ikisi aynıdır; cevapta yenilenen
    cevabın güncel metni boştur (MT-US10-02).

#### MT-US16-11 — Kaldırma bildiriminde bildiren, gerekçe ve moderatör adı yoktur

- **Ön koşul:** MT-US16-01'in 3. adımı yapılmış: `moderator-x`, `ogrenci-a`'nın `ogrenci-b` tarafından bildirilen yorumunu kaldırmış.
- **Adımlar:**
  1. `ogrenci-a` ile bildirim merkezini aç ve kaldırma bildirimini incele.
- **Beklenen sonuç:**
  - Tek bir kaldırma bildirimi vardır (`event_type: content_removed`, `target_type: comment`; MT-US14-02 e satırı).
  - Bildirimde bildiren kişi, gerekçe ve kaldıran moderatörün adı yoktur (`actor: null`; ADR-0013 §5.7).

### US-17 — Yönetim (Must kısmı)

#### MT-US17-01 — Ders listesi CSV'si yüklenir; hatalı satırlar nedenleriyle listelenir

- **Ön koşul:** `admin` web'de giriş yapmış. Beklenen sütunlarla hazırlanmış bir CSV var: çoğu satır geçerli, iki satır hatalı (ör. ders kodu boş, şube numarası metin). **Not:** Bu senaryo güncel dönemi değiştirir; regresyonda duyurulmuş ayrı bir zaman diliminde, tek başına çalıştırılır.
- **Adımlar:**
  1. CSV'yi yükle.
  2. `ogrenci-a` ile ders kataloğunu aç.
- **Beklenen sonuç:**
  - 1. adımda geçerli satırların yüklendiği söylenir; iki hatalı satır nedenleriyle listelenir.
  - 2. adımda geçerli satırlardaki dersler katalogda görünür, hatalı satırlardakiler görünmez.

#### MT-US17-02 — Sütunları yanlış CSV tamamen reddedilir

- **Ön koşul:** `admin` web'de giriş yapmış. Bir sütunu eksik ya da adı farklı bir CSV var.
- **Adımlar:**
  1. CSV'yi yükle.
- **Beklenen sonuç:**
  - Dosyanın tamamı reddedilir ve beklenen sütunlar gösterilir.
  - Katalogda hiçbir değişiklik olmaz.

### US-06 — Dilekçe PDF'i (P2)

#### MT-US06-01 — İmzalayan, kendi imza tarihi, adı ve e-postası yazan PDF'i görüntüler ve indirir

- **Ön koşul:** `ogrenci-a`'nın yayımlanmış bir dilekçesi var; `ogrenci-a` dilekçeyi imzalamış, `ogrenci-b` imzalamamış.
- **Adımlar:**
  1. `ogrenci-b` ile dilekçeyi aç ve PDF seçeneklerini ara.
  2. `ogrenci-b` ile imzala ve "PDF görüntüle"ye bas (mobilde telefonun tarayıcısı açılır).
  3. Açılan PDF'i incele ve sağ üstteki indirme düğmesiyle indir (Android'de ve mobil uygulamadan açılınca PDF, HiveITU'nun kendi PDF sayfasında görünür).
  4. `ogrenci-b` ile imzayı geri çek.
- **Beklenen sonuç:**
  - 1. ve 4. adımda `ogrenci-b` için PDF seçeneği yoktur.
  - 3. adımda PDF tek sayfalık resmî dilekçedir: dersin kodu ve adı ile türe uygun talep doludur; altbilgide sayfadaki güncel imza sayısı yazar. Türkçe karakterler doğru görünür.
  - Altta `ogrenci-b`'nin imza tarihi, adı, e-postası ve boş imza alanı vardır. `ogrenci-a`'nın e-postası yoktur.
  - Fakülte, bölüm, sınıf, öğrenci no, dönem, gerekçe ve telefon elle yazılmak üzere noktalıdır.
  - Dilekçenin uygulamadaki başlığı ve metni PDF sayfasında yoktur.
- **Not:** Dilekçeyi açan kişi de PDF'i almak için önce imzalar. Teslim edilen Requirements Specification v1.1'de (FR-16) PDF
  yalnızca dilekçeyi açana verilir ve dilekçe metnini içerir; bu senaryo #500 ve #505 ile değişen hâli sınar.
  Yeni PDF'le sonuçlar 24 Aralık 2026'dadır (web ve Android geçti, iPhone kısmi); daha önceki kayıtlar #500 öncesi sürümdendir.

### US-11 — İlanlar (P2)

#### MT-US11-02 — İlan oluşturulur ve kategoriye göre filtrelenir

- **Ön koşul:** `ogrenci-a` ve `ogrenci-b` giriş yapmış.
- **Adımlar:**
  1. `ogrenci-a` ile "spor" kategorisinde, yeri, ileri bir saati ve kapasitesi olan bir ilan oluştur.
  2. `ogrenci-a` ile "oyun" kategorisinde ikinci bir ilan oluştur.
  3. `ogrenci-b` ile ilanları "spor" kategorisine göre filtrele.
- **Beklenen sonuç:**
  - 3. adımda yalnızca spor ilanı görünür. İlanın yeri, saati ve boş yer sayısı doğrudur.

#### MT-US11-03 — Geçmiş saatli ilan yayımlanmaz

- **Ön koşul:** `ogrenci-a` giriş yapmış.
- **Adımlar:**
  1. Saati geçmişte olan bir ilan oluşturmayı dene.
- **Beklenen sonuç:**
  - İlan yayımlanmaz ve saatin ileri bir tarih olması gerektiği söylenir.
  - Girilen diğer alanlar korunur.

#### MT-US11-04 — İlan düzenlenir ve iptal edilir

- **Ön koşul:** `ogrenci-a`'nın bir ilanı var ve `ogrenci-b` bu ilana katılmış.
- **Adımlar:**
  1. `ogrenci-a` ile ilanın saatini değiştir.
  2. `ogrenci-b` ile ilanı aç.
  3. `ogrenci-a` ile ilanı iptal et.
  4. `ogrenci-b` ile ilan listesini aç.
- **Beklenen sonuç:**
  - 2. adımda yeni saat görünür.
  - 4. adımda ilan "iptal edildi" olarak görünür ve katılma seçeneği yoktur.

### US-12 — Etkinlikler (P2)

#### MT-US12-01 — Kulüp temsilcisi yalnızca kendi kulübü adına etkinlik yayımlar

- **Ön koşul:** `kulup-temsilcisi` web'de giriş yapmış. K kulübünün temsilcisi; L kulübünün değil.
- **Adımlar:**
  1. K kulübü adına başlık, açıklama, başlangıç ve bitiş saati olan bir etkinlik oluştur ve bir kampüs lokasyonu seç.
  2. L kulübü adına etkinlik oluşturmayı dene.
  3. `ogrenci-a` ile etkinlik takvimini ve haritayı aç.
- **Beklenen sonuç:**
  - 2. adımda L kulübü seçilemez ya da etkinlik reddedilir.
  - 3. adımda K'nin etkinliği kendi tarihinde takvimde ve seçilen lokasyonda haritada görünür.

#### MT-US12-02 — Bitişi başlangıcından önce olan etkinlik yayımlanmaz

- **Ön koşul:** `kulup-temsilcisi` web'de giriş yapmış.
- **Adımlar:**
  1. Bitiş saati başlangıç saatinden önce olan bir etkinlik oluşturmayı dene.
- **Beklenen sonuç:**
  - Etkinlik yayımlanmaz ve nedeni gösterilir.

#### MT-US12-03 — Etkinlik düzenlenir ve iptal edilir; takvim ve harita güncellenir

- **Ön koşul:** K kulübünün yayımlanmış bir etkinliği var.
- **Adımlar:**
  1. `kulup-temsilcisi` ile etkinliğin lokasyonunu ve saatini değiştir.
  2. `ogrenci-a` ile takvimi ve haritayı aç.
  3. `kulup-temsilcisi` ile etkinliği iptal et ve 2. adımı tekrarla.
- **Beklenen sonuç:**
  - 2. adımda etkinlik yeni saatinde ve yeni lokasyonunda görünür.
  - 3. adımda etkinlik iptal edilmiş olarak görünür ya da listeden kalkar.

#### MT-US12-04 — Etkinlikler takvimde ve haritada görünür; ayrıntı açılır

- **Ön koşul:** Bu hafta, farklı lokasyonlarda en az iki etkinlik var. `ogrenci-a` giriş yapmış.
- **Adımlar:**
  1. Etkinlikler sayfasını aç.
  2. Haritada bir etkinliğin işaretine dokun ve ayrıntısını aç.
- **Beklenen sonuç:**
  - 1. adımda bu haftanın takvimi ve haritada her etkinlik için bir işaret görünür.
  - 2. adımda etkinliğin başlığı, saati, açıklaması ve lokasyonu görünür.

#### MT-US12-05 — "Şu an" filtresi yalnızca devam eden etkinlikleri gösterir

- **Ön koşul:** Biri şu an devam eden, biri ileri bir saatte başlayacak iki etkinlik var.
- **Adımlar:**
  1. Etkinlikler sayfasında "şu an" filtresini aç.
- **Beklenen sonuç:**
  - Yalnızca devam eden etkinlik görünür.

#### MT-US12-06 — Etkinlik yokken takvimde mesaj görünür

- **Ön koşul:** Yalnızca yerel ortamda. Bu hafta hiç etkinlik yok.
- **Adımlar:**
  1. Etkinlikler sayfasını aç.
- **Beklenen sonuç:**
  - Bu dönemde etkinlik olmadığını söyleyen bir mesaj görünür.

#### MT-US12-07 — Admin kulüp oluşturur ve kulüp temsilcisi atar (⏳ #218: kulüp oluşturma ve temsilci atama ucu yok)

- **Ön koşul:** `admin` web'de giriş yapmış.
- **Adımlar:**
  1. M adında bir kulüp oluştur.
  2. `ogrenci-b`'ye M kulübünün temsilcisi rolünü ver.
  3. `ogrenci-b` ile M kulübü adına bir etkinlik oluştur.
  4. `admin` ile `ogrenci-b`'nin temsilci rolünü geri al.
- **Beklenen sonuç:**
  - 3. adımda etkinlik yayımlanır.
  - 4. adımdan sonra `ogrenci-b` M adına etkinlik oluşturamaz.

#### MT-US12-08 — Admin lokasyon ekler, düzenler, kaldırır; yaklaşan etkinliği olan lokasyon kaldırılamaz (⏳ #218: admin lokasyon ucu yok)

- **Ön koşul:** `admin` web'de giriş yapmış. Yaklaşan bir etkinliğin bulunduğu bir P lokasyonu var.
- **Adımlar:**
  1. Ad, kategori, koordinat ve check-in yarıçapıyla yeni bir R lokasyonu ekle.
  2. R'nin yarıçapını değiştir.
  3. `kulup-temsilcisi` ile etkinlik oluştururken lokasyon listesine bak.
  4. `admin` ile P'yi kaldırmayı dene.
  5. `admin` ile R'yi kaldır.
- **Beklenen sonuç:**
  - 3. adımda R, lokasyon listesinde görünür.
  - 4. adımda kaldırma reddedilir ve yaklaşan etkinlik olduğu söylenir.
  - 5. adımda R kaldırılır.

### US-13 — Rozetler ve demo modu (P2)

#### MT-US13-04 — İlk check-in lokasyon rozeti verir; aynı lokasyonda tekrar check-in hiçbir rozeti ilerletmez

- **Ön koşul:** `ogrenci-a` mobil uygulamada giriş yapmış. Daha önce hiç check-in yapmadığı bir lokasyonun yarıçapı içinde.
  Rozet koleksiyonundaki ziyaret edilen lokasyon sayısı (`visited_count`) not edilmiş.
- **Adımlar:**
  1. Bu lokasyonda check-in yap.
  2. Rozet koleksiyonunu aç.
  3. Aynı gün aynı lokasyonda yeniden check-in yap ve koleksiyonu yeniden aç.
  4. Ertesi gün (İstanbul saatiyle) aynı lokasyonda yeniden check-in yap ve koleksiyonu yeniden aç.
- **Beklenen sonuç:**
  - 1. adımda check-in kabul edilir (201, `is_repeat: false`) ve lokasyonun rozeti verilir. `ogrenci-a`'nın ilk
    check-in'iyse "İlk Adım" aktivite rozeti de verilir (MT-US13-06).
  - 2. adımda lokasyonun rozeti kazanılmış görünür; ziyaret edilen lokasyon sayısı 1 artmıştır.
  - 3. adımda check-in kabul edilir ama yeni kayıt oluşmaz: 200, `is_repeat: true`, `new_badges: []`,
    `checked_in_at` 1. adımdaki zamandır. Koleksiyon ve ziyaret edilen lokasyon sayısı değişmez.
  - 4. adımda yeni bir check-in kaydı oluşur (201, `is_repeat: false`) ama hiçbir rozet ilerlemez: `new_badges: []`,
    koleksiyon ve ziyaret edilen lokasyon sayısı değişmez (ADR-0010 §3.4: aktivite rozetleri check-in sayısını değil,
    farklı lokasyon sayısını sayar).
  - Gün İstanbul saatine (UTC+3) göre değişir: İstanbul'da 00:00'dan (UTC 21:00) sonra yapılan check-in yeni güne sayılır.
    4. adım aynı test gününde çalıştırılamazsa ertesi günün başında yapılır.

#### MT-US13-05 — Demo modu yalnızca demo hesabında açılır ve seçilen lokasyonla check-in yapar (mobil adımlar ⏳ #30; API: aşağıda)

- **Ön koşul:** `demo` ve `ogrenci-a` hesapları var; `demo` admin tarafından demo hesabı olarak işaretli (§2).
  Test eden kişi kampüs dışında.
- **Adımlar:**
  1. `ogrenci-a` ile mobil uygulamada demo modunu ara.
  2. `demo` ile demo modunu aç, bir kampüs lokasyonu seç ve check-in yap.
- **Beklenen sonuç:**
  - 1. adımda demo modu görünmez ya da açılamaz.
  - 2. adımda check-in, seçilen lokasyonda kabul edilir ve gerekiyorsa rozet verilir. Check-in ve kazanılan rozet
    `is_demo` ile işaretlenir.
- **API karşılığı** (#196; gövdede `latitude` ve `longitude` yoksa istek demo modudur):
  - `ogrenci-a` ile `GET /badges` → 200, `demo_mode: false`. `POST /checkins` `{"location_id": <id>}` → 403
    `DEMO_MODE_FORBIDDEN`, "Konumsuz check-in yalnızca demo hesaplarına açıktır."
  - `demo` ile `GET /badges` → 200, `demo_mode: true`. `POST /checkins` `{"location_id": <id>}` → 201,
    `is_repeat: false`, `is_demo: true`; `new_badges` içindeki her rozette `is_demo: true`. Bu lokasyonda bugün zaten
    check-in yapılmışsa 200, `is_repeat: true`, `new_badges: []`.
  - Yalnızca `latitude` ya da `accuracy_m` konumsuz gönderilirse 422 (enlem ve boylam birlikte, doğruluk yalnızca
    konumla gönderilir).

#### MT-US13-06 — Aktivite rozetleri 1, 5, 10 ve 23 farklı lokasyonda verilir

- **Ön koşul:** Hiç check-in yapmamış, e-postası doğrulanmış yeni bir öğrenci hesabı (aşağıda `ogrenci-d`). `demo`
  hesabı kullanılmaz: MT-US13-05'ten check-in'i vardır. Kampüste en az 23 kaldırılmamış lokasyon (`GET /locations`) var;
  23'ünün `id`'si not edilmiş.
  - **Yöntem:** 23 lokasyonu yürüyerek gezmek pratik değildir. Senaryo API düzeyinde (§1), demo modundaki konumsuz
    check-in'le çalıştırılır (#196, ADR-0010 §4): mesafe kontrolü atlanır; rozet, sayaç ve bildirimler gerçek
    check-in'deki gibidir. Mobilde demo modu gelince (⏳ #30) aynı adımlar oradan da yapılabilir.
  - **Hazırlık:** `admin` ile `GET /admin/users?q=<ogrenci-d e-postası>` → `ogrenci-d`'nin `id`'si.
    `PUT /admin/users/{id}/demo` `{"is_demo": true}` → 200, `is_demo: true`. `ogrenci-d` ile `GET /badges` → 200,
    `demo_mode: true`, `visited_count: 0`.
- **Adımlar** (her check-in `ogrenci-d` ile `POST /checkins` `{"location_id": <id>}`; `latitude`, `longitude` ve
  `accuracy_m` gönderilmez):
  1. Bir lokasyonda check-in yap.
  2. Aynı lokasyonda yeniden check-in yap.
  3. Dört farklı lokasyonda daha check-in yap (toplam 5).
  4. Beş farklı lokasyonda daha check-in yap (toplam 10).
  5. Kalan 13 lokasyonda check-in yap (toplam 23).
  6. Rozet koleksiyonunu (`GET /badges`) ve bildirim merkezini (`GET /notifications`) aç.
  7. (temizlik) `admin` ile `PUT /admin/users/{id}/demo` `{"is_demo": false}` gönder; `ogrenci-d` ile `GET /badges`
     aç.
- **Beklenen sonuç:**
  - 1. adımda 201, `is_repeat: false`, `is_demo: true`; lokasyon rozeti ve "İlk Adım" (eşik 1) verilir: `new_badges`
    içinde ikisi, ikisinde de `is_demo: true`.
  - 2. adımda yeni rozet yoktur (200, `is_repeat: true`, `new_badges: []`, `is_demo: true`, `checked_in_at` 1. adımdaki
    zaman); ziyaret edilen lokasyon sayısı 1 kalır.
  - 3.–5. adımlarda her check-in 201 ve `is_demo: true`. 3. adımın son check-in'inde "Kampüs Gezgini" (eşik 5),
    4. adımın son check-in'inde "Kampüs Kâşifi" (eşik 10), 5. adımın son check-in'inde "Ayazağa Ustası" (eşik 23)
    verilir. Aradaki check-in'ler yalnızca lokasyon rozeti verir.
  - 6. adımda `demo_mode: true`, `visited_count: 23`; dört aktivite rozeti eşik sırasıyla ve kazanılma zamanlarıyla
    görünür; kazanılan bütün rozetlerde `is_demo: true`. Her kazanılan rozet için bir `badge_earned` bildirimi vardır
    (23 lokasyon + 4 aktivite = 27).
  - 7. adımda 200, `is_demo: false`; `GET /badges`'ta `demo_mode: false`. Check-in'ler ve rozetler silinmez (silme ucu
    yoktur) ve `is_demo: true` kalır. Bu hesapla senaryo yeniden çalıştırılamaz: sonraki turda yeni bir hesap
    açılır.

### US-14 — Bildirimler ve profil (P2)

#### MT-US14-01 — Yanıt bildirimi gelir; okununca okunmamış sayısı azalır; tümü okundu işaretlenir (#130)

- **Ön koşul:** X'te `ogrenci-a`'nın bir başlığı var. Bildirim merkezinde okunmamış bildirim yok.
- **Not (#130):** Yanıt bildirimini (`thread_reply`) #130 üretir (PR #131 ile `main`'de). Bildirimi yalnızca başlık sahibi alır; önceki yorumcular almaz, kendi başlığına yazan da almaz.
- **Adımlar:**
  1. `ogrenci-b` ile başlığa iki yorum yaz.
  2. `ogrenci-a` ile bildirim merkezini aç.
  3. Bildirimlerden birini aç.
  4. Bildirim merkezine dön ve "tümünü okundu işaretle"yi seç.
- **Beklenen sonuç:**
  - 2. adımda iki bildirim en yenisi üstte olacak biçimde okunmamış olarak işaretli; okunmamış sayısı 2'dir.
  - 3. adımda ilgili başlık açılır ve okunmamış sayısı 1'e düşer.
  - 4. adımda okunmamış sayısı 0 olur.

#### MT-US14-02 — FR-36'daki her olay doğru kişiye tek bildirim oluşturur (#105)

- **Ön koşul:** Aşağıdaki senaryolar sırasında, olayın tetiklediği kişinin bildirim merkezi açık tutulur.
- **Adımlar ve beklenen sonuç:** Her olay için, tabloda adı geçen kişiye **tam bir** bildirim gelir; başka kimseye gelmez.

| FR-36 | Olay | Tetikleyen senaryo | Bildirimi alan |
|---|---|---|---|
| b | Çalışma grubu daveti | MT-US07-01 | Davet edilen (`ogrenci-b`, `moderator-x`) |
| b | Özel gruba katılma isteği | MT-US07-03 | Grup sahibi (`ogrenci-a`) |
| b | İsteğe onay (`group_request_accepted`, #129) | MT-US07-03 | İsteği onaylanan (`ogrenci-b`) |
| b | İsteğe ret (`group_request_rejected`, #129) | MT-US07-03 | İsteği reddedilen (`moderator-x`) |
| c | Gruptan çıkarılma | MT-US07-04 | Çıkarılan (`ogrenci-b`) |
| d | Açılmayan ders dilekçesinin topluluğu açıldı | MT-US05-04 | İmzalayanlar (`ogrenci-a`, `ogrenci-b`) |
| e | Moderatör içeriği kaldırdı | MT-US16-01, MT-US16-11 | Yorumun sahibi (`ogrenci-a`) |
| f | İlana katılma ve ayrılma | MT-US11-01 | İlan sahibi (`ogrenci-a`) |
| f | Katılınan ilan düzenlendi ya da iptal edildi | MT-US11-04 | Katılımcı (`ogrenci-b`) |
| g | Rozet kazanıldı | MT-US13-04, MT-US13-06 | Rozeti kazanan (MT-US13-04'te `ogrenci-a`, MT-US13-06'da `ogrenci-d`); kazanılan her rozet için bir bildirim (ilk check-in'de lokasyon rozeti ve "İlk Adım": iki) |

- **Regresyonda çalıştırılabilen olaylar:** Bildirim merkezi #105 ile `main`'de. Bir olayın satırı ancak olayı üreten
  özellik de `main`'deyse çalıştırılır; değilse kayıtta "çalıştırılamaz (merge edilmedi)" yazılır.
  2026-12-13 itibarıyla `main`'de bildirim üreten (`notify` çağıran) özellikler: a → yanıtlar (#131),
  b ve c → çalışma grupları (#107), d → dilekçeler (#157), e → moderasyon (#186), g → rozetler (#191).
  f (ilan) → ⏳ #23.

#### MT-US14-03 — Profil rozetleri, toplulukları ve aktif ilanları gösterir (⏳ #31: profil ucu yok)

- **Ön koşul:** `ogrenci-a`'nın en az bir rozeti, bir topluluğu ve bir aktif ilanı var.
- **Adımlar:**
  1. `ogrenci-a` ile kendi profilini aç.
  2. `ogrenci-b` ile `ogrenci-a`'nın profilini aç.
- **Beklenen sonuç:**
  - İki adımda da `ogrenci-a`'nın güncel rozetleri, toplulukları ve aktif ilanları görünür.
  - İptal edilmiş ya da saati geçmiş ilanlar "aktif" listede görünmez.

#### MT-US14-04 — Gizlenen lokasyon rozetleri başkalarına görünmez (⏳ #31: profil ucu ve rozet gizleme ayarı yok)

- **Ön koşul:** `ogrenci-a`'nın en az bir lokasyon rozeti var.
- **Adımlar:**
  1. `ogrenci-a` ile kendi profilinde lokasyon rozetlerini gizle.
  2. `ogrenci-b` ile `ogrenci-a`'nın profilini aç.
  3. `ogrenci-a` ile kendi profilini aç.
- **Beklenen sonuç:**
  - 2. adımda lokasyon rozetleri görünmez; aktivite rozetleri görünür.
  - 3. adımda `ogrenci-a` kendi rozetlerini görmeye devam eder.

#### MT-US14-05 — Artık olmayan bir öğenin bildirimi açılınca mesaj görünür (#130)

- **Ön koşul:** `ogrenci-a`'nın, sonradan moderatörce kaldırılan bir başlığa ait okunmamış bir yanıt bildirimi var. Yanıt bildirimi başlığa bağlıdır (#130, `target_type=thread`); yorumun kaldırılması bildirimi etkilemez.
- **Adımlar:**
  1. `ogrenci-a` ile bildirimi aç.
- **Beklenen sonuç:**
  - Bildirim merkezinde bu bildirimde başlığın adı görünmez (#130: başlık kaldırılınca `target_title` boşalır).
  - Öğenin artık mevcut olmadığını söyleyen bir mesaj görünür; hata sayfası görünmez.
    (API: `GET /api/v1/communities/threads/{id}` → **200**, `is_removed: true`, `title` ve `body` `null`; 404 değil.
    İstemci mesajı `is_removed`'a bakarak gösterir.)
  - Bildirim okundu olarak işaretlenir.

#### MT-US14-06 — Kullanıcı başkasının bildirimini okundu yapamaz (P1, #105)

- **Ön koşul:** `ogrenci-a`'nın okunmamış bir bildirimi var; bildirimin kimliği (`id`) not edildi. `ogrenci-b` giriş yapmış.
  Bildirim, `main`'deki bir özelliğin olayıyla oluşturulur (MT-US14-02 notu). Böyle bir özellik yoksa senaryo kayıtta
  "çalıştırılamaz (merge edilmedi)" olarak işaretlenir.
- **Adımlar:**
  1. `ogrenci-b` ile bu bildirimi okundu işaretlemeyi dene (API: `POST /api/v1/notifications/{id}/read`).
  2. `ogrenci-b`'nin bildirim listesini aç.
  3. `ogrenci-a` ile okunmamış sayısına bak (`GET /api/v1/notifications/unread-count`).
- **Beklenen sonuç:**
  - 1. adımda istek reddedilir: "Bildirim bulunamadı." (API: 404; bildirimin varlığı belli edilmez).
  - 2. adımda `ogrenci-a`'nın bildirimi görünmez.
  - 3. adımda `ogrenci-a`'nın okunmamış sayısı değişmemiştir.

## 6. Notlar

- **Doküman ve asistan senaryoları (MT-US08-*, MT-US09-*, MT-US10-*):** `main`'de yalnızca slayt RAG çekirdeği var
  (#21, PR #92: parçalama, Chroma, cevap); doküman yükleme ve soru sorma endpoint'leri ve ekranları yok. Bunlar
  regresyondan önce gelmezse bu senaryolar kayıtta "çalıştırılamaz (endpoint yok)" olarak işaretlenir.
- **Otomatik teste bırakılanlar:** Oturum süresinin dolması (NFR-02: web'de 1 gün, mobilde 30 gün) ve e-posta
  servisinin çalışmadığı durum (UC-01 E2, NFR-09) manuel turlarda pratik olarak denenemez. Bunlar #46'daki otomatik
  testlerde doğrulanmalıdır. Tur 1'de yalnızca giriş yanıtındaki oturum bitiş zamanı kontrol edilir (§7.3).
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
- **Otomatik teste bırakılanlar:**
  - Check-in kaydında ham koordinat ve konum geçmişi saklanmaması (NFR-10, test stratejisi §4).
  - Mobil oturumun süresi dolunca yeniden giriş istenmesi (UC-17 E2).
  - AI servisi çalışmazken içeriğin kontrolsüz yayımlanması (UC-15 E1, FR-41).
- **Kampüste gerçek yarıçap ölçümü** bu belgede değil, kampüs saha testinde (#38, WBS-9.4) yapılır. MT-US13-01 ve
  MT-US13-02, yarıçapın içi ve belirgin biçimde dışı ile sınırlıdır.
- **Test verisi `TBD`:**
  - MT-US17-01/02 için örnek CSV dosyaları. Sütunlar (PR #177): `course_code`, `course_name`, `crn`, `instructor`
    (UTF-8, en fazla 2 MB, `,` ya da `;` ayraçlı).
  - MT-US16-04 için uygunsuz yorum test metni. Bu metin NFR-06'daki etiketli test setinden seçilebilir.
- **Aktivite rozetlerinin eşikleri (kapandı):** Requirements Specification'da sayı yoktu. ADR-0010 §3.4 ve #191 ile
  belirlendi: check-in yapılan **farklı lokasyon** sayısı 1, 5, 10 ve 23 ("İlk Adım", "Kampüs Gezgini", "Kampüs Kâşifi",
  "Ayazağa Ustası"). Eşikler sabittir; lokasyon eklenip kaldırılınca değişmez, kazanılan rozet geri alınmaz.
  Senaryo: MT-US13-06.
- **Varsayım:** Etkinlik yayımlama ile kulüp ve lokasyon yönetimi yalnızca web'de test edilir. Mobil etkinlik
  ekranları (WBS-8.4) yalnızca görüntüleme içindir.

## 7. Tur 1 — Auth API (#65)

Bu bölüm `main`'in `752243c` commit'indeki (2026-12-07) koduyla karşılaştırılarak yazıldı: #65 (auth API, 2026-12-06'da
merge edildi) ve #79 (refresh token yeniden kullanımı, 2026-12-06'da merge edildi) dahil. Auth kodu değişirse bu bölüm de
güncellenmelidir.

### 7.1 Ortam ve yöntem

- #65 yalnızca backend'dir; web ve mobil kayıt/giriş ekranları henüz yoktur. Bu yüzden Tur 1 senaryoları **API
  üzerinden** çalıştırılır: Swagger arayüzü (`http://localhost:8000/docs`) veya `curl`.
  Kayıt şablonunda (test stratejisi §9) Platform sütununa `API` yazılır.
- Ortam: yerel `docker compose up`, güncel `main` ile. API Railway'de canlı (#43), ancak oradaki sürüm `feat/43`'ten
  deploy edildi ve #65 auth uçlarını içermiyor; Tur 1 güncel `main` ile yerelde yapılır. #87 merge edilip `main`
  deploy edilince Tur 2 prod'da tekrarlanabilir (test stratejisi §7). Yerelde e-posta gönderilmez.
  Doğrulama e-postası backend konsoluna `--- [dev e-posta] ...` başlığıyla yazılır. E-posta kayıtta girilen adı
  içermez; "Merhaba," ile başlar.
- E-postadaki bağlantı `WEB_BASE_URL/verify-email?token=<token>` biçimindedir. Bu web sayfası henüz yoktur.
  `token` değeri kopyalanır ve hesabın şifresiyle birlikte `POST /api/v1/auth/verify-email`'e gönderilir.
- Hata yanıtları tek biçimdedir: `{"error": {"code": ..., "message": ..., "details": {...}}}`.
  Aşağıdaki tablolarda HTTP durumu, `code` ve `message` birlikte kontrol edilir.
- UI'a ait beklenen sonuçlar (ekranın açılması, alanların korunması, yönlendirme) Tur 1'de denenmez.
  Bu sonuçlar web ve mobil ekranlar geldikten sonra, en geç regresyon penceresinde test edilir.

### 7.2 Endpoint'ler

| Endpoint | İstek gövdesi | Başarılı yanıt |
|---|---|---|
| `POST /api/v1/auth/register` | `email`, `password` (8–128 karakter), `full_name` | 201; `user` ve `verification_email_sent` |
| `POST /api/v1/auth/verify-email` | `token`, `password` | 200; `user` (`email_verified: true`) |
| `POST /api/v1/auth/resend-verification` | `email` | 202; "Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi." |
| `POST /api/v1/auth/login` | `email`, `password`, `client` (`web` veya `mobile`) | 200; `access_token`, `refresh_token`, `expires_in`, `session_expires_at` |
| `POST /api/v1/auth/refresh` | `refresh_token` | 200; yeni token çifti. Eski refresh token tekrar gelirse 401 (§7.3, "Refresh token yeniden kullanımı") |
| `POST /api/v1/auth/logout` | — (`Authorization: Bearer <access_token>`) | 204 |
| `GET /api/v1/users/me` | — (`Authorization: Bearer <access_token>`) | 200; `id`, `email`, `full_name`, `roles`, `email_verified` |

### 7.3 Senaryoların Tur 1'deki karşılığı

| Senaryo | Tur 1 | Adım → beklenen yanıt (#65) |
|---|---|---|
| MT-US01-01 | Evet | Kayıt → 201, `verification_email_sent: true`. Doğrulama → 200. Giriş (`client: web`) → 200. `users/me` → `roles: ["student"]`. Çıkış → 204; ardından aynı access token ile `users/me` → 401 `SESSION_EXPIRED`. **NFR-02:** `session_expires_at` girişten yaklaşık 1 gün sonradır; `client: mobile` ile giriş yapılınca yaklaşık 30 gün sonradır. |
| MT-US01-02 | Evet | Üç adres için de 422 `EMAIL_DOMAIN_NOT_ALLOWED`, "Yalnızca @itu.edu.tr uzantılı adreslerle kayıt olunabilir." Ek kontrol: Türkçe karakterli adres (ör. `ayşe@itu.edu.tr`) ve `+` ya da `%` içeren adres (ör. `ayse+1@itu.edu.tr`, `ayse%x@itu.edu.tr`) → 422 `EMAIL_INVALID`, "E-posta adresi geçersiz. İTÜ adresinizi girin." Nokta, alt çizgi ve tire içeren adres (ör. `ayse.yilmaz_1-a@itu.edu.tr`) kabul edilir. |
| MT-US01-03 | Evet | 1. adım → 409 `EMAIL_ALREADY_REGISTERED`, "Bu adresle zaten bir hesap var. Giriş yapabilirsiniz." 2. adım → 201, `user.full_name` yeni ad, `verification_email_sent: true`. Hesap 60 saniyeden önce açıldıysa konsola yeni e-posta düşer ve eski bağlantı geçersiz olur; 3. adımda en son bağlantı kullanılır. 3. adım → eski şifreyle 401 `INVALID_CREDENTIALS`, "Şifre hatalı."; yeni şifreyle 200 (§7.5, madde 1). |
| MT-US01-04 | Evet | 1. adım → 403 `EMAIL_NOT_VERIFIED`, "Giriş yapmadan önce e-posta adresinizi doğrulayın.", `details.can_resend_verification: true`. 2. adım → 400 `VERIFICATION_LINK_EXPIRED`, "Doğrulama linkinin süresi doldu. Yeni bir link e-posta adresinize gönderildi.", `details.new_link_sent: true`; konsola yeni doğrulama e-postası düşer. Aynı eski bağlantı tekrar gönderilirse → 400 `VERIFICATION_LINK_INVALID` ve yeni e-posta gelmez. 3. adım → yeni token ve şifreyle doğrulama 200. Bu adımda `resend-verification` kullanılmaz: 60 saniye içinde 202 döner ama e-posta göndermez. 4. adım → 200. Süresi dolmuş bağlantının nasıl hazırlanacağı `TBD` (§7.4). |
| MT-US01-05 | Evet | İki deneme de 401 `INVALID_CREDENTIALS`, "E-posta adresi veya şifre hatalı." İki mesaj aynı olmalıdır (kayıtlı adres sızdırılmaz). |
| MT-US01-06 | Hayır | Mobil uygulama ekranları yok. |
| MT-US02-01 | Hayır | Moderatör ve admin endpoint'i yok. `require_roles` (403 `FORBIDDEN`) #65'in otomatik testlerinde doğrulanır. |
| MT-US02-02 | Hayır | Topluluk ve duyuru endpoint'leri yok. |
| MT-US02-03 | Hayır | Rol atama endpoint'i yok (yalnızca servis fonksiyonu var). |
| MT-US02-04 | Evet (API karşılığı) | Askıya alma endpoint'i ve ekranı yok; askı `manage_users.py set-status` ile yapılır (§7.4, #95). Web ve mobil oturum iki ayrı girişle (`client: web` / `mobile`) temsil edilir. 1. adım → `set-status <email> suspended` çıkış 0. 2. adım → iki oturumda `users/me` ve mobil oturumda refresh: 403 `ACCOUNT_SUSPENDED`, "Hesabınız askıya alındı." 3. adım → giriş 403 `ACCOUNT_SUSPENDED`. 4. adım → `set-status <email> active`; eski oturumlar geri gelmez (`users/me` ve refresh 401 `SESSION_EXPIRED`), yeni giriş 200. Ekran adımları (giriş ekranına dönüş) regresyon penceresinde. |

Ek olarak Tur 1'de denenebilecek, senaryolarda olmayan kontroller:

- Doğrulama bağlantısı yanlış şifreyle açılırsa → 401 `INVALID_CREDENTIALS`, "Şifre hatalı."
- Geçersiz token ile doğrulama → 400 `VERIFICATION_LINK_INVALID`, "Doğrulama linki geçersiz."
- Aynı bağlantı süresi içinde ikinci kez açılırsa → 200 (hata verilmez).
- `resend-verification` kayıtlı olmayan, doğrulanmış ya da ITU dışı adres için de aynı 202 yanıtını döner.
  60 saniye içinde ikinci istekte yeni e-posta gelmez.
- Süresi dolmuş bağlantı açılırken e-posta servisi çalışmıyorsa → 400 `VERIFICATION_LINK_EXPIRED`, "Doğrulama linkinin
  süresi doldu. Yeni bir link isteyin.", `details.new_link_sent: false`. Yerelde e-posta konsola yazıldığı için bu
  durum Tur 1'de oluşturulamaz; #65'in otomatik testlerinde doğrulanır.

**Refresh token yeniden kullanımı (#79, ADR-0007 §5, NFR-02).** Kullanılmış her refresh token hatırlanır. Hazırlık:
giriş yap (`client: web`) → dönen refresh token'ı **R1** olarak sakla → `POST /auth/refresh` ile R1'i gönder → 200; dönen
yeni token'ları **R2** ve **A2** (access) olarak sakla.

| Adım | Beklenen yanıt |
|---|---|
| 1. R1'i **30 saniye içinde** tekrar gönder | 401 `REFRESH_TOKEN_ROTATED`, "Oturumunuz az önce yenilendi. Lütfen tekrar deneyin." Yeni token verilmez ama oturum açık kalır: R2 ile `refresh` → 200, A2 ile `users/me` → 200. |
| 2. Yeni bir girişle hazırlığı tekrarla; R1'i **30 saniyeden sonra** tekrar gönder | 401 `SESSION_EXPIRED`, "Oturumunuz sona erdi. Lütfen yeniden giriş yapın." Token çalınmış sayılır ve **oturumun tamamı** kapanır: R2 ile `refresh` ve A2 ile `users/me` da 401 `SESSION_EXPIRED`. Yeniden giriş → 200. |
| 3. Hiç verilmemiş, uydurma bir refresh token gönder | 401 `SESSION_EXPIRED`. Açık başka oturum varsa etkilenmez (onun token'larıyla istekler 200). |

Notlar: 30 saniye, token'ın **kendi** değiştirildiği andan sayılır. Eşzamanlı iki yenilemede yalnızca biri yeni token
alır; bunu elle üretmek güvenilir değildir, #79'un otomatik testlerinde doğrulanır. Adım 2'de backend loguna, token
içermeyen bir uyarı (oturum ve kullanıcı id'siyle) düşer; Tur 1'de isteğe bağlı kontrol.

### 7.4 Tur 1 için eksikler

- **Süresi dolmuş doğrulama bağlantısı** (MT-US01-04, 2. adım): Bağlantı 24 saat geçerlidir. 24 saat beklemek yerine
  **yerel veritabanında `expires_at` geçmişe çekilir** (karar: M-05, 2026-12-07). Yalnızca yerelde yapılır; prod'da
  yapılmaz. Kayıttan sonra, bağlantı açılmadan önce:

  ```bash
  docker compose exec db mysql -uhive -phive hiveitu -e "
    UPDATE auth_email_verifications v JOIN users u ON u.id = v.user_id
    SET v.expires_at = UTC_TIMESTAMP() - INTERVAL 1 MINUTE
    WHERE u.email = '<adres>' AND v.used_at IS NULL;"
  ```

  Sorgu, o hesabın kullanılmamış bütün bağlantılarını etkiler; konsoldaki **son** bağlantı kullanılır. `expires_at`
  UTC tutulur, bu yüzden `NOW()` değil `UTC_TIMESTAMP()` kullanılır.
- **Rol ve askı senaryoları** (MT-US02-01 … MT-US02-04): Admin endpoint'leri gelene kadar ekran üzerinden
  çalıştırılamaz; MT-US02-01 … MT-US02-03 Tur 1 dışıdır ve regresyon penceresinde çalıştırılır. MT-US02-04'ün API
  karşılığı #95 merge edildikten sonra Tur 1'e eklendi (§7.3; 2026-12-07, `main` `cd5d666`, 11/11 geçti, PR #99).
- **Test hesapları** (§2): Moderatör, kulüp temsilcisi ve admin hesapları #81'in komut satırı aracıyla hazırlanır:
  `services/api/scripts/manage_users.py` (#95 ile `main`'de). Hesap önce normal kayıt ve
  e-posta doğrulamasıyla açılır; araç hesap açmaz ve şifre almaz. Sonra `services/api` klasöründen:
  `python scripts/manage_users.py set-roles <email> student community_moderator` (roller verilen kümeyle değişir; `student`
  da yazılmalı), `set-status <email> active|suspended`, `show <email>`. Ayrıntılar: `docs/qa/test-accounts.md` (#95).

### 7.5 Requirements Specification ile #65 arasındaki farklar (kararlar)

Üç fark için ekip kararı #65'teki yanıtta verildi (2026-12-05). Senaryolar bu kararlara göre yazıldı. Gerekçe ADR-0007'de:
#68 ile 2026-12-06'da `main`'e merge edildi (`docs/decisions/0007-authentication-and-sessions.md`). Durumu hâlâ
"Proposed"; WBS-17.4 tasarım incelemesinde gözden geçirilecek.

1. **UC-01 A1 (doğrulanmamış adresle yeniden kayıt): bilinçli sapma.** Spec "bağlantıyı yeniden gönderme seçeneği
   sunulur" diyor. #65'te kayıt 201 döner, mevcut doğrulanmamış hesabın adı ve şifresi yenilenir ve yeni bağlantı
   otomatik gönderilir. Son bağlantı 60 saniye içinde gönderildiyse yeni e-posta gelmez; önceki bağlantı yeni şifreyle
   çalışır. Gerekçe: ADR-0007 §3.4 (account pre-hijacking). MT-US01-03 buna göre yazıldı.
2. **UC-01 A2 (süresi dolmuş bağlantı): artık fark yok.** Spec'teki gibi sistem yeni bağlantıyı kendisi gönderir
   (#65, `2f13f60`). MT-US01-04 buna göre yazıldı.
3. **Doğrulamada şifre: bilinçli sapma.** Spec'te doğrulama bağlantısı yalnızca açılır. #65'te bağlantı hesabın
   şifresiyle birlikte gönderilmelidir (ADR-0007 §3.4). Web (#8) ve mobil (#9) doğrulama ekranı şifre alanı içermeli
   ve `VERIFICATION_LINK_EXPIRED` yanıtında `details.new_link_sent`'e göre "yeni bağlantı gönderildi" ya da "yeni
   bağlantı iste" göstermelidir. Ekranların ayrıntısı #8 ve #9'un işidir.

## 8. P1 senaryolarının API karşılığı (regresyon)

Ekran yoksa (§1) P1 senaryoları bu tabloya göre API'den çalıştırılır. Tüm uçlar `/api/v1` altındadır; hata yanıtı
`{"error": {"code", "message", "details"}}` biçimindedir ve tabloda `durum KOD` olarak yazılır. Tablo `main`'in
2026-12-14 hâline göre yazıldı (`contracts/openapi.json`); bir uç değişirse bu tablo da güncellenir. ⏳ olan satırlar
bağlı iş merge edilene kadar "çalıştırılamaz (merge edilmedi)" olarak kaydedilir (§1).

| Senaryo | İstek → beklenen yanıt |
|---|---|
| MT-US01-01 … 05 | §7.3'teki Tur 1 tablosu. MT-US01-01 2. adım: `POST /auth/verify-email` token **ve şifreyle** → 200; yanlış şifre → 401 `INVALID_CREDENTIALS`. |
| MT-US01-06 | Mobil ekran adımı; API karşılığı: `client: mobile` girişinde `session_expires_at` yaklaşık 30 gün sonra (§7.3). |
| MT-US02-01 | Öğrenciyle `GET /moderation/queue` → 403 `FORBIDDEN`. Admin uçları için de öğrenci rolüyle istek → 403 `FORBIDDEN`. |
| MT-US02-02 | Kendi topluluğunda `POST /communities/{id}/announcements` → 201; moderatör olmadığı toplulukta → 403 `FORBIDDEN`. `GET /communities/{id}/announcements` → 200, yeni duyuru ilk sırada. |
| MT-US02-03 | `PUT /communities/{id}/moderators/{user_id}` → 204; aynı access token ile duyuru → 201. `DELETE …/moderators/{user_id}` → 204; aynı token ile duyuru → 403 `FORBIDDEN`. |
| MT-US02-04 | §7.3. |
| MT-US03-01 | `GET /courses?q=<kod ya da ad parçası>` → 200, ders `items` içinde. `GET /courses/{id}` → 200, şubeler, eğitmenler, talep ve eğitmen tercih sayıları. |
| MT-US03-02, 03 | `PUT /courses/{id}/demand` (`crn`) → 200. `GET /courses/demands/me` → 200. `DELETE /courses/{id}/demand` → 204. Sayılar `GET /courses/{id}` ile okunur. |
| MT-US03-04 | Yalnızca yerelde, ders listesi yokken `GET /courses` → 404 `COURSE_LIST_NOT_AVAILABLE`, "Bu dönemin ders listesi henüz yüklenmedi." |
| MT-US03-05 | Aynı `crn` ile ikinci `PUT /courses/{id}/demand` → 200; `GET /courses/demands/me`'de ders bir kez. |
| MT-US03-06 | Başka dersin ya da var olmayan CRN → 422 `SECTION_INVALID`. |
| MT-US04-01 | Üye değilken `GET /communities/{id}` ve `…/announcements` → 200 (`is_member: false`); `…/threads` → 403 `COMMUNITY_MEMBERS_ONLY`. `PUT /communities/{id}/membership` → 200; sonra `…/threads` → 200. |
| MT-US04-02 | `POST /communities/{id}/threads` → 201; `POST /communities/threads/{thread_id}/comments` → 201; `GET …/comments` → 200, yorum listede. |
| MT-US04-03 | `GET /communities/threads/{thread_id}/comments` (yanıttaki `next_since` ile `?since=`) her 5 saniyede bir; yeni yorum en geç 10 saniye içinde döner (FR-12, ADR-0009). |
| MT-US04-04 | Boş ya da yalnızca boşluk başlık/yorum → 422 `VALIDATION_ERROR`; kayıt oluşmaz. |
| MT-US04-05 | `DELETE /communities/{id}/membership` → 204; sonra `…/threads` ve `GET /communities/threads/{thread_id}` → 403 `COMMUNITY_MEMBERS_ONLY`. |
| MT-US04-06 | `admin` ile `POST /communities/{id}/announcements` → 201. |
| MT-US04-07 | 1. ve 3. adım → 204; 2. adım → 201; 4. adım → 403 `FORBIDDEN`; 5. adım → 204, `ogrenci-c`'nin rollerinde `community_moderator`. 6. adım → `DELETE …/moderators/{user_id}` 204, sonra `PUT /admin/users/{user_id}/roles` (`["student"]`) 200. |
| MT-US05-01 | `POST /petitions` (`type`, `course_id`, `title`, `body`) → 201, `signature_count: 0`. `GET /petitions?course_id=<Z>` → 200, iki dilekçe listede. |
| MT-US05-02 | `POST /petitions/draft` (`type`, `course_id`; açılmayan derste `course_code` + `course_name`; `reason`) → 200, `{title, body}` (en fazla ~60 sn). Taslak saklanmaz: `GET /petitions?course_id=<Z>` değişmez. Düzenlenmiş metinle `POST /petitions` (`type`, `course_id`, `title`, `body`) → 201, `body` düzenlenmiş metin. AI yoksa → 503 `LLM_UNAVAILABLE`; olmayan ders → 404 `COURSE_NOT_FOUND`; kullanılmış açılmayan ders kodu → 409 `PETITION_DUPLICATE_COURSE`. |
| MT-US05-03 | `PUT /petitions/{id}/signature` → 200, `signature_count` +1, `my_signature: true`. Tekrar → 409 `PETITION_ALREADY_SIGNED`, "Bu dilekçeyi zaten imzaladınız."; sayı değişmez. `DELETE /petitions/{id}/signature` → 204; `GET /petitions/{id}` → `signature_count` −1, `my_signature: false`. |
| MT-US05-04 | Ön koşul (`admin`): `GET /admin/petition-threshold` → 200, `threshold`, `source` (`admin`, `config` ya da `unset`); `PUT /admin/petition-threshold` (`threshold: 2`) → 200, `source: admin`, `opened_communities` (eşiği zaten geçmiş dilekçeler için açılan topluluk sayısı). Öğrenciyle → 403 `FORBIDDEN`; `threshold: 0` → 422 `VALIDATION_ERROR`. `POST /petitions` (`type: unoffered_course`, yeni `course_code`, `course_name`) → 201; kullanılmış kod → 409 `PETITION_DUPLICATE_COURSE`. İkinci imzadan sonra `GET /petitions/{id}` → `signature_count: 2`, `community_id` dolu; `GET /communities/mine` (iki öğrenci) → yeni topluluk listede. 5. adım: not edilen değerle `PUT /admin/petition-threshold` → 200. |
| MT-US05-05 | Eşik MT-US05-04'teki gibi `PUT /admin/petition-threshold` ile. İmza + geri çekme + ikinci öğrencinin imzası sonrası `GET /petitions/{id}` → `signature_count: 1`, `community_id: null`. |
| MT-US07-01 … 05 | `POST /study-groups` → 201; davet `POST /study-groups/{id}/invitations` → 204; kabul/ret `…/invitation/accept` ya da `decline` → 204. Açık gruba `PUT /study-groups/{id}/membership` → 200; özel gruba → 403 `GROUP_PRIVATE`. Özel gruba istek `POST …/join-requests` → 204; açık gruba → 409 `GROUP_PUBLIC`; karar `…/join-requests/{user_id}/accept` ya da `reject` → 204. Çıkarma `DELETE …/members/{user_id}` → 204; çıkarılanın `GET …/messages` isteği → 403 `NOT_GROUP_MEMBER`, yeniden katılma → 403 `REMOVED_FROM_GROUP`. Üye olmayanın `GET …/messages` → 403 `NOT_GROUP_MEMBER`; topluluk dışından davet → 422 `NOT_COMMUNITY_MEMBER`. |
| MT-US07-06 | `PUT /study-groups/{id}/owner` → 200; üye olmayana devir → 422 `TARGET_NOT_GROUP_MEMBER`. Eski sahip `DELETE /study-groups/{id}/membership` → 204; yeni sahip → 409 `OWNER_CANNOT_LEAVE`. |
| MT-US08-01 | `POST /slides/courses/{course_id}/documents` (multipart: `file`, `title`, `share_consent=true`) moderatörle → 201; öğrenciyle → 403 `NOT_COMMUNITY_MODERATOR`. `GET /slides/courses/{course_id}/documents` → 200, doküman listede. |
| MT-US08-02 | Onaysız → 422 `SHARE_CONSENT_REQUIRED`; `.docx` → 422 `DOCUMENT_NOT_PDF`; 20 MB üstü → 413 `DOCUMENT_TOO_LARGE`. |
| MT-US08-03 | `PUT /slides/documents/{id}/file` → 200, `document_version` +1. Aynı soru → 200, `document_version` yeni sürüm, eskisinden farklı yeni bir `qa_id`; API logunda `qcache hit` yok, yeni bir `AI kullanımı: module=slides operation=answer` satırı var (cevap "kapsanmıyor" ise AI çağrılmaz, satır yazılmaz). Eski sürümün sorusu yeniden kullanılmaz (FR-26). ("Önceki sürüm" işareti ⏳ #42.) |
| MT-US08-04 | `DELETE /slides/documents/{id}` → 204; sonra `GET /slides/courses/{course_id}/documents`'ta doküman yok, `POST /slides/documents/{id}/questions` → 404 `DOCUMENT_NOT_FOUND`. |
| MT-US09-01 | `POST /slides/documents/{id}/questions` → 200, `is_not_covered: false`, `page_refs` en az bir sayfa. Soru listesi ⏳ #42. |
| MT-US09-02 | → 200, `is_not_covered: true`, `page_refs: []`, `answer_text` "Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."; AI çağrılmaz (`AI kullanımı` satırı yok). 2. adım (`ogrenci-b`) → 200, aynı `qa_id` ve `answer_text`, `is_not_covered: true`; API logunda `qcache hit kind=exact qa_id=<aynı>`. |
| MT-US09-03 | Aynı soru (aynı doküman sürümü; büyük/küçük harf, noktalama ve boşluk farkı aynı soru sayılır) → 200, aynı `qa_id`, `answer_version`, `answer_text` ve `page_refs`, 1 saniye içinde; API logunda `qcache hit kind=exact qa_id=<aynı>`, yeni `AI kullanımı` satırı yok. |
| MT-US09-04 | Üye olmayan: `GET /slides/courses/{course_id}/documents` ve `POST /slides/documents/{id}/questions` → 403 `NOT_COMMUNITY_MEMBER`. |
| MT-US10-01 | `GET /slides/documents/{id}/questions` (`ogrenci-b`) → 200; `ogrenci-a`'nın soruları `answer_text` dolu olarak listede. S2 için `POST /slides/documents/{id}/questions` iki kez → 200. Aynı `GET` → S2'nin `ask_count` değeri artmış ve S2, S1'den önce (güncel sürümün soruları en çok sorulan önce gelir). |
| MT-US10-02 | Soru yanıtında `qa_id`, `answer_version`. `POST /reports` (`item_type: answer`, `item_id: <qa_id>`, `answer_version`, `reason`) → 201. `POST /moderation/items/{id}/remove` → 200, `state: removed`. Aynı soru → 200, yeni cevap, aynı `qa_id`, `answer_version` +1. Eski sürümle `POST /reports` → 409 `ANSWER_VERSION_OUTDATED`. `answer` dışında `answer_version` vermek ya da `answer`'da vermemek → 422 `VALIDATION_ERROR`. |
| MT-US11-01 | `POST /listings` (`ogrenci-a`; `category`, `title`, `place`, ileri `starts_at`, `capacity: 1`) → 201. `POST /listings/{id}/join` (`ogrenci-b`) → 200, `participant_count: 1`. Aynı istek (`ogrenci-c`) → 409 `LISTING_FULL`, "İlanın kapasitesi doldu.". `POST /listings/{id}/leave` (`ogrenci-b`) → 200, `participant_count: 0`. `POST /listings/{id}/join` (`ogrenci-c`) → 200, `participant_count: 1`. |
| MT-US13-01 | `POST /checkins` (`location_id`, `latitude`, `longitude`, isteğe bağlı `accuracy_m`) yarıçap içinde → 201, `is_repeat: false`, `new_badges` (ilk ziyarette lokasyon rozeti). |
| MT-US13-02 | Yarıçap dışında → 422 `OUTSIDE_CHECKIN_RADIUS`, "Bu noktaya yaklaşık {d} m uzaktasınız. Check-in için en fazla {r} m yakında olmalısınız."; `details.distance_m` 10'a yukarı yuvarlanmış, `details.checkin_radius_m`. `GET /badges` değişmez. Kaldırılmış ya da olmayan lokasyon → 404 `LOCATION_NOT_FOUND`. |
| MT-US13-03 | Mobil izin akışı (⏳ #30). API karşılığı yok; konum yalnızca istek gövdesinde gelir ve saklanmaz. |
| MT-US14-06 | `POST /notifications/{id}/read` başkasının bildirimi → 404 `NOTIFICATION_NOT_FOUND`, "Bildirim bulunamadı."; `GET /notifications/unread-count` (`ogrenci-a`) değişmez. |
| MT-US15-01, 02 | ⏳ #12 (mobil WebView). |
| MT-US16-01, 03 | `POST /reports` (`item_type: thread` ya da `comment`, `item_id`, `reason`) → 201. `GET /moderation/queue` (`moderator-x`) → 200, öğe `state: open`, `reports` gerekçeleriyle. `POST /moderation/items/{id}/remove` → 200, `state: removed`; `GET /communities/threads/{thread_id}/comments` → yorum `is_removed: true`, `body: null`. `POST /moderation/items/{id}/dismiss` → 200, `state: dismissed`; kaldırılmış öğede → 409 `ITEM_REMOVED`. |
| MT-US16-02 | `POST /reports` (`ogrenci-b`; `item_type: listing`, `item_id`, `reason`) → 201. `GET /moderation/queue` (`moderator-x`) → ilan listede yok; (`admin`) → ilan `item_type: listing` olarak listede. `POST /moderation/items/{id}/remove` (`admin`) → 200, `state: removed`. `GET /listings` → ilan yok; `GET /listings/{ilan_id}` → 200, `is_removed: true`, `title` boş. |
| MT-US16-04 | `POST /communities/threads/{thread_id}/comments` → 201 (kontrol arka planda, yanıtı bekletmez). `GET /communities/threads/{thread_id}/comments` (`ogrenci-b`) → yorum `is_removed: false`, `body` dolu. AI skoru `MODERATION_FLAG_THRESHOLD` (varsayılan 0.5) ve üstündeyse `GET /moderation/queue` (`moderator-x`) → öğe `item_type: comment`, `state: open`, `report_count: 0`, `reports: []`, `ai_score` ≥ eşik, `ai_category` ve `ai_reason` dolu. Kontrol yapılamadıysa yorum kuyrukta değil, `GET /moderation/unchecked`'te görünür: senaryo "çalıştırılamaz (AI kontrolü yapılamadı)" olarak kaydedilir. |
| MT-US16-05 | Moderatör kendi öğesinde `…/remove` ya da `…/dismiss` → 403 `CANNOT_MODERATE_OWN_ITEM`; admin → 200. Admin kendi öğesini kaldırınca `GET /notifications`'ta `content_removed` yok. |
| MT-US16-06 | Kendi öğesi → 409 `CANNOT_REPORT_OWN_ITEM`; ikinci bildirim → 409 `ALREADY_REPORTED`; üye olmayan → 403 `COMMUNITY_MEMBERS_ONLY`; kaldırılmış öğe → 409 `ITEM_REMOVED`; olmayan öğe → 404 `ITEM_NOT_FOUND`. |
| MT-US16-07 | Reddedilmiş öğede aynı kullanıcı → 409 `ALREADY_REPORTED`; başka kullanıcı → 201, kuyrukta `state: open`, `report_count` +1. |
| MT-US16-08 | `GET /moderation/queue?community_id=<atanmadığı topluluk>` → 403 `FORBIDDEN`; atanmamış moderatör → 200, `items: []`; admin → 200, her topluluk. Olmayan öğeye karar → 404 `MODERATION_ITEM_NOT_FOUND`. |
| MT-US16-09 | Kaldırılmış başlıkta `GET /communities/threads/{thread_id}` → `is_removed: true`, `title`/`body` boş; yorumlar `body: null`. Yorumu bildirmek → 409 `ITEM_REMOVED`. |
| MT-US16-10 | Kuyruk öğesi: `report_count`, `reports`, `reported_texts` (`content_version`, `text`), `current_text`. |
| MT-US16-11 | `GET /notifications` (yazar) → bir `content_removed`, `actor: null`; yanıtta bildiren, gerekçe ya da moderatör alanı yok. |
| MT-US17-01 | **Güncel dönemi değiştirir; regresyonda duyurulmuş ayrı zaman diliminde, tek başına çalıştırılır.** Önce `GET /courses/terms/current` → `code` not edilir. `POST /admin/courses/import` (multipart: `file`, **yeni bir test dönemi** `term_code` + `term_name`, `make_current=true`) → 200, `term_code`, `courses_loaded`, `sections_loaded` geçerli satırlar kadar, `skipped_rows` iki satır (`line`, `reason`: ör. `Boş alan: course_code.`, `Geçersiz CRN: 'abc'.`). `GET /courses?q=<kod>` (`ogrenci-a`) → geçerli dersler listede, hatalı satırdakiler yok. Temizlik: `PUT /admin/terms/current` (`term_code`: not edilen kod) → 200. Güncel dönemin koduyla yüklenmez: o dönemde dosyada olmayan ders ve şubeler pasifleşir (`courses_deactivated`). Öğrenciyle → 403 `FORBIDDEN`. |
| MT-US17-02 | Eksik ya da adı farklı sütunla `POST /admin/courses/import` → 422 `CSV_INVALID`, "Dosyada gerekli sütunlar eksik: … Beklenen sütunlar: course_code, course_name, crn, instructor.", `details.expected_columns`, `details.missing_columns`. `GET /courses/terms/current` ve `GET /courses` değişmez. |
