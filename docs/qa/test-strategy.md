# HiveITU Test Stratejisi ve Test Planı

> **Issue:** #45 (Q-05) · **WBS:** WBS-14.1 · **Sahip:** M-05 · **Durum:** Taslak
> **Son güncelleme:** 2026-12-02
>
> `TBD` ile işaretli alanlar ekip kararı bekler. Hepsi dolmadan PR draft kalır.

---

## 1. Amaç ve Kapsam

Bu belge, HiveITU'nun code freeze'e (25 Aralık) kadar nasıl test edileceğini tanımlar:
hangi test seviyelerinin kullanılacağını, kuralları, ortamları, cihazları, manuel test
turlarını ve regresyon penceresini.

- **Kapsam:** Requirements Specification v1.1'deki kullanıcı hikâyeleri (US-01 … US-17),
  backend API, web uygulaması (embed modu dahil) ve mobil uygulama.
- **Kapsam dışı:** Aşağıdaki özellikler ürün kapsamında yoktur; bu nedenle test edilmez.

| Özellik | Kaynak |
|---|---|
| Çalışma gruplarında gerçek zamanlı sohbet ve dosya paylaşımı | `docs/backlog.json` T-05.1 |
| Sosyal ilanlarda kitap PDF paylaşımı ve ödeme | `docs/backlog.json` T-07.1 |
| Eğitmen puanlama ve yorum (tercih yalnızca sayaçtır) | `docs/backlog.json` T-02.1 |
| Moderasyon ve admin ekranlarının mobil sürümü (yalnızca web) | `docs/architecture.md` §1 |
| Ders özellikleri için native mobil ekranlar (mobilde WebView ile açılır) | `apps/mobile/AGENTS.md` |

## 2. Önemli Tarihler

| Tarih | Olay | Kaynak |
|---|---|---|
| `TBD` | Sprint sonları (manuel test turları) | Project Plan v1.2 (`TBD`) |
| 13 Aralık | Software Design Report | #51 |
| 14–18 Aralık | Regresyon penceresi | #45, #50 |
| 25 Aralık | Code freeze | #50 |

## 3. Test Seviyeleri ve Araçlar

| Seviye | Araç | Konum | İlgili issue | CI'da |
|---|---|---|---|---|
| Backend birim / modül | pytest | `services/api/tests/modules/<modül>/test_*.py` | Her backend görevi | Evet |
| Backend entegrasyon | pytest + MySQL test DB | `services/api/tests/integration/` | #46 (Q-06) | Evet |
| Mimari kurallar | pytest (AST) | `services/api/tests/test_architecture.py` | — | Evet |
| API sözleşmesi | `export_openapi.py --check`, generated tip kontrolü | `contracts/openapi.json`, `packages/shared` | #4 (F-04) | Evet |
| Web bileşen / hook | Vitest + React Testing Library | `apps/web/src/**/*.test.tsx` | Web görevleri | Evet (F-05 sonrası) |
| Web E2E | Playwright (API `page.route` ile mock) | `apps/web/e2e/` | #37 (Q-02) | `TBD` |
| Mobil bileşen | jest-expo + React Native Testing Library | `apps/mobile/src/**` | Mobil görevler | Evet (F-06 sonrası) |
| Mobil UI akışı | Maestro | `apps/mobile/.maestro/` | #37 (Q-02)¹ | `TBD` |
| AI yanıt kalitesi | Değerlendirme seti + insan rubriği | `docs/evaluations/`, `services/api/tests/evaluation/` | #36 (Q-01) | `TBD` |
| Manuel fonksiyonel / keşif | Test senaryoları | `docs/qa/manual-test-cases.md` | #47 (Q-07), #48 (Q-08) | Hayır |
| Kullanılabilirlik | 3–5 öğrenciyle oturum | `TBD` | #49 (Q-09) | Hayır |
| Kampüs saha testi | Gerçek cihaz, Ayazağa | `docs/qa/campus-field-test.md` | #38 (Q-03) | Hayır |

¹ `docs/backlog.json` Maestro'yu Q-02'ye, `apps/mobile/AGENTS.md` Q-03'e bağlıyor. Bu belgede Q-02 varsayıldı.

## 4. Test-First Kuralları

Mevcut proje kuralları (bağlayıcı):

- Her backend endpoint'i için en az şu testler yazılır: **başarılı yol, 401 (kimliksiz),
  403 (yanlış rol), 422 (geçersiz girdi)**. Kaynak: `services/api/AGENTS.md`.
- Testler silinmez, `skip` edilmez, zayıflatılmaz; coverage düşürülmez. Kaynak: `AGENTS.md` altın kural 3.
- Testlerde ağ yok: LLM için `fake` sağlayıcı, e-posta için konsol/fake gönderici, embedding için sahte vektörleyici.
- Her rol, korumalı endpoint'lere doğrudan istekle test edilir (NFR-01, #46).
- Check-in kaydında ham koordinat veya konum geçmişi tutulmadığı test edilir (`services/api/AGENTS.md`, T-09.1).
- Mobilde konumun yalnızca ön planda ve check-in anında okunduğu test edilir (`apps/mobile/AGENTS.md`, T-09.2).
- `@itu.edu.tr` dışındaki e-posta adreslerinin sunucu tarafında reddedildiği test edilir (`services/api/AGENTS.md`, T-01.1).

Bu planla eklenen kurallar:

- **Test aynı PR'da:** Yeni veya değişen her davranışın testi, kodla aynı PR'da gelir.
  Testi koddan önce yazmak teşvik edilir, zorunlu değildir. İnceleyen kişi bunu
  PR şablonundaki "Nasıl Test Edildi?" bölümünden kontrol eder.
- **Her hata düzeltmesinde regresyon testi:** Düzeltmeden önce hatayı yeniden üreten ve
  başarısız olan bir otomatik test eklenir. Hata otomatik testle yakalanamıyorsa
  (ör. görsel bir sorun) `docs/qa/manual-test-cases.md` dosyasına bir manuel senaryo eklenir.

## 5. İsimlendirme ve Konumlar

| Alan | Kural | Örnek |
|---|---|---|
| Python test fonksiyonu | `test_<davranış>_<koşul>` | `test_join_listing_returns_409_when_full` |
| Python test dosyası | `tests/modules/<modül>/test_<konu>.py` | `tests/modules/listings/test_join.py` |
| Web birim | Test edilen dosyanın yanında `*.test.tsx` | `ListingCard.test.tsx` |
| Web E2E | `apps/web/e2e/<akış>.spec.ts` | `register-to-petition.spec.ts` |
| Mobil UI akışı | `apps/mobile/.maestro/<akış>.yaml` | `checkin.yaml` |
| Manuel senaryo kimliği | `MT-US<no>-<sıra>` | `MT-US05-01` |

**Manuel senaryo kimliği kuralları:**

- Kimlik, senaryonun ana kullanıcı hikâyesine göre verilir (US-01 … US-17). Böylece her hikâyenin
  en az bir senaryosu olduğu (#47 kabul kriteri) kimliklerden görülür.
- Birden fazla hikâyeyi kapsayan akışlar ana hikâyenin numarasını alır; diğer hikâyeler
  `docs/qa/manual-test-cases.md` içindeki **İlgili US** sütununa yazılır.
- Platform (web, Android, iOS) kimliğe eklenmez; senaryo tablosunda ayrı sütunda işaretlenir.
- Bir kimlik bir kez verildikten sonra değiştirilmez ve başka senaryoya verilmez; kaldırılan
  senaryonun kimliği boş bırakılır.

## 6. Coverage Hedefleri

| Alan | Hedef | Zorunlu mu? | Kaynak |
|---|---|---|---|
| Backend (`services/api/app`) | ≥ %70 (branch coverage) | Evet, CI'da `fail_under = 70` | `services/api/pyproject.toml` |
| Web | `TBD` | `TBD` | — |
| Mobil | `TBD` | `TBD` | — |

`app/modules/_template/` coverage hesabına dahil değildir.

## 7. Test Verisi ve Ortamlar

- **Backend test veritabanı:** MySQL 8.4; veritabanı adı `_test` ile biter (CI: `hiveitu_test`).
  Her test bir transaction içinde çalışır ve sonunda geri alınır. Bu fixture ve `db` marker'ı
  PR #55'te öneriliyor; merge edildikten sonra bu bölüm güncellenecek.
- **AI:** `LLM_PRIMARY_PROVIDER=fake` (CI ve yerel testlerde zorunlu).
- **Mock API:** Web ve mobil ekranlar, API'leri hazır olmadan mock sunucuya karşı test edilir (#44, F-08).
- **Seed verisi:** Migration'da değil, idempotent seed script'lerinde (`app/modules/<modül>/seed.py`).
- **Manuel testlerin yapılacağı ortam:**

| Dönem | Ortam | Backend | AI sağlayıcı |
|---|---|---|---|
| Railway deploy hazır olana kadar (#43) | Her testçinin yerel ortamı | `docker compose up`; telefonlar Expo Go ile LAN IP üzerinden (`.env.example`) | `fake` |
| Railway deploy hazır olduktan sonra | Ortak Railway ortamı | `main`'den otomatik deploy | Gerçek sağlayıcı (aylık 20 USD sınırı, #43) |

  - Kampüs saha testi (#38) ve 14–18 Aralık regresyonu **yalnızca Railway ortamında** yapılır.
    Bu nedenle #43 regresyon penceresinden önce tamamlanmalıdır.
  - Railway ortamında her test kaydına test edilen commit SHA'sı yazılır (§9).
  - Railway'de ayrı bir test ortamı yoktur; test verisi canlı veritabanına yazılır.
    Sürüm öncesinde (Q-04, #39) veritabanı sıfırlanır ve yalnızca seed verisi yüklenir.

## 8. CI ve Yerel Doğrulama

- **Yerel (PR öncesi zorunlu):** `python scripts/verify.py`; migration varsa `python scripts/verify.py --db`.
- **CI işleri** (`.github/workflows/ci.yml`):
  - `pr-governance`: PR'daki AI Kullanım Raporu
  - `backend`: ruff, OpenAPI kontrolü, Alembic upgrade → downgrade → upgrade, pytest + coverage
  - `frontend`: generate drift, lint, typecheck, test, build
- **Bilinen sorun:** `frontend` işi `pnpm-lock.yaml` olmadığı için şu an her PR'da kırmızı (F-01, #1).
- Kırmızı CI ile merge yapılıp yapılmayacağı: `TBD` (açık soru 6, §15)

## 9. Manuel Test Turları

- **Zamanlama:** Her sprint sonunda (#48). Sprint tarihleri: `TBD`
- **Senaryolar:** `docs/qa/manual-test-cases.md` (#47)
- **Bulunan hatalar:** `[bug]` issue şablonuyla açılır.
- **Kayıt şablonu** (her tur için, #48 kabul kriteri):

| Tur | Tarih | Testçi | Platform | Cihaz / OS sürümü | Commit / sürüm | Expo SDK · Expo Go / dev build | Senaryo | Sonuç | Hata issue |
|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | |

## 10. Cihaz Matrisi

### 10.1 Platform kapsamı

| Platform | Kapsam | Dayanak |
|---|---|---|
| Web (masaüstü) | Tam | `apps/web/AGENTS.md` |
| Web (mobil tarayıcı, 360px) ve `/embed/*` | Tam | `AGENTS.md` DoD, T-11.2 |
| Android (Expo) | Tam | #45, #47, #48 |
| iOS (Expo) | `TBD` (Tam / Yalnızca manuel / Kapsam dışı) | #45, #47, #48 · Karar: `TBD` |

### 10.2 Cihazlar

| Platform | Ortam | Kimde | Kullanım |
|---|---|---|---|
| Web | Chrome (güncel), masaüstü | Tüm ekip | Manuel turlar, Playwright |
| Web | Safari iOS ve Chrome Android, 360px | `TBD` | Responsive ve embed kontrolü |
| Android | Gerçek cihaz, Android `TBD`, Expo Go | `TBD` | Manuel turlar, saha testi |
| Android | Emülatör | `TBD` | Maestro |
| iOS | Gerçek iPhone, iOS `TBD`, Expo Go | `TBD` | Manuel turlar, saha testi, auth handoff |
| iOS | Simülatör (macOS + Xcode) | `TBD` | Maestro (yalnızca Mac varsa) |

## 11. Öncelik Kuralları

Varsayılan öncelik, Requirements Specification v1.1'deki gereksinim önceliğinden (MoSCoW) gelir.
Aşağıdaki riskli akışlar ise gereksinim önceliğinden bağımsız olarak **her zaman P1** sayılır.

| Öncelik | Tanım | Ne zaman, hangi platformda |
|---|---|---|
| P1 | **Must** hikâyeleri + aşağıdaki riskli akışlar | Her turda; web, Android ve iOS (kapsamdaysa) |
| P2 | **Should** hikâyeleri | Her turda web ve Android; iOS'ta (kapsamdaysa) regresyondan önce en az bir kez |
| P3 | **Could** hikâyeleri; görünüm, filtreleme/sıralama, boş ekranlar, metinler | Yalnızca web; regresyon penceresinde |

**Her zaman P1 olan riskli akışlar:**

- Kayıt ve giriş, rol bazlı erişim (T-01)
- Auth handoff ve WebView ile ders özelliklerine erişim (T-11)
- Check-in, geofence doğrulaması ve konum gizliliği (T-09)
- Dilekçe imzalama; aynı kişinin ikinci kez imzalayamaması (T-04)
- İlan kapasitesi; kapasite dolunca yeni katılımın reddedilmesi (T-07)

### Kullanıcı hikâyeleri ve öncelikleri

Bir hikâyenin önceliği, bağlı gereksinimlerin (FR) önceliğidir.
Kaynak: Requirements Specification v1.1 §2.1 (FR önceliği) ve §3.2 "User Stories Linked to the Project Plan"; Project Plan v1.2 §1.1 "Priorities within the scope".

| US | Hikâye (özet) | Gereksinimler | Öncelik | Test önceliği |
|---|---|---|---|---|
| US-01 | ITU adresiyle kayıt, doğrulama, web/mobil giriş | FR-01–FR-03, FR-05 | Must | P1 |
| US-02 | Her işlemin doğru rollerle sınırlanması | FR-04, FR-43 | Must | P1 |
| US-03 | Almak istenen dersleri işaretleme ve talebi görme | FR-06–FR-08 | Must | P1 |
| US-04 | Duyuru ve tartışmaları takip; yorumların kendiliğinden yenilenmesi (web/mobil) | FR-09–FR-12, FR-39 | Must | P1 |
| US-05 | Taslak metinle dilekçe oluşturma ve imzalama | FR-13–FR-15, FR-17, FR-46 | Must | P1 |
| US-06 | Dilekçenin PDF'i | FR-16 | Should | P2 |
| US-07 | Açık/özel çalışma grupları, davet ve katılım istekleri | FR-18–FR-21 | Must | P1 |
| US-08 | Ders dokümanı ekleme ve değiştirme (moderatör) | FR-22, FR-26 | Must | P1 |
| US-09 | Dokümandan referanslı cevap; daha önce sorulduysa anında | FR-23, FR-24, FR-27 | Must | P1 |
| US-10 | Başkalarının aldığı cevapları görme ve bildirme | FR-25, FR-40 | Must | P1 |
| US-11 | Aktivite ilanı oluşturma ve katılma | FR-28, FR-29 | Should | P2 (kapasite: P1) |
| US-12 | Kulüp etkinliklerini takvim ve haritada yayınlama | FR-30–FR-32, FR-45, FR-47 | Should | P2 |
| US-13 | Kampüste check-in ve rozet toplama | FR-33–FR-35 | Should | P2 (check-in ve konum gizliliği: P1) |
| US-14 | Bildirimler ve profil | FR-36–FR-38, FR-48 | Should | P2 |
| US-15 | Ders özelliklerinin mobilde yeniden giriş olmadan açılması | FR-39 | Must | P1 |
| US-16 | Bildirilen ve işaretlenen içeriğin moderatöre toplanması | FR-40–FR-42 | Must | P1 |
| US-17 | Kullanıcı, rol, kulüp, ders listesi, lokasyon ve eşik yönetimi (web) | FR-43–FR-47 | Must (kulüp ve lokasyon: Should) | P1 (kulüp ve lokasyon: P2) |

- "Test önceliği" sütunu bu bölümdeki P1–P3 tanımından gelir. Parantez içindekiler yukarıdaki "her zaman P1" akışlarıdır.
- Should hikâyeleri, takvim kayarsa Product Owner ve TA onayıyla ilk çıkarılacak işlerdir. 18 Aralık'a kadar bitmemiş ve regresyondan geçmemiş Should işi v1.0.0'a girmez (Project Plan v1.2 §5.2). Çıkarılan bir hikâyenin senaryoları turlardan da çıkarılır.
- `docs/qa/manual-test-cases.md` (#47) bu önceliği kullanır.

## 12. Regresyon Penceresi ve Code Freeze

### Takvim

| Tarih | Aşama |
|---|---|
| 14–18 Aralık | Regresyon penceresi (#50) |
| 19–24 Aralık | Regresyonda bulunan hataların düzeltilmesi ve yeniden test edilmesi |
| 25 Aralık | Code freeze |

### Giriş kriterleri (14 Aralık)

- Tüm **Must** özellikleri `main`'e merge edilmiştir.
- Railway ortamı çalışır durumdadır (§7, #43).
- Açık Kritik hata bulunması regresyonun başlamasını engellemez; bu hatalar regresyon sırasında düzeltilir.

### Çıkış kriterleri (18 Aralık)

- Tüm **P1 ve P2** senaryoları geçmiştir.
- Açık **Kritik** veya **Yüksek** hata yoktur.
- Backend coverage ≥ %70'tir (§6).
- Orta ve Düşük hatalar issue olarak açılmış ve triyajda kabul edilmiştir (#50).

### Code freeze (25 Aralık) sonrası

- Yalnızca **Kritik** hatalar düzeltilir.
- Her düzeltme bir regresyon testiyle gelir (§4) ve ardından tüm P1 senaryoları yeniden test edilir.

### Hata önem dereceleri

| Derece | Tanım | Code freeze öncesi düzeltilmeli mi? |
|---|---|---|
| Kritik | Bir P1 akışı çalışmıyor ve geçici çözüm yok; veri kaybı; güvenlik veya gizlilik ihlali (yetkisiz erişim, konum verisinin saklanması, token sızması); uygulama açılmıyor | Evet (freeze sonrasında da düzeltilir) |
| Yüksek | Bir Must veya Should akışı bozuk ama geçici çözüm var; ya da bir P1 akışı yalnızca tek bir platformda bozuk | Evet (çıkış kriteri) |
| Orta | Akış çalışıyor ama davranış yanlış veya eksik (ör. yanlış sayaç, yanlış hata mesajı); ya da bir P2/P3 akışı bozuk | Hayır; triyajda karar verilir |
| Düşük | Görünüm, metin veya hizalama sorunu; işlevi etkilemiyor | Hayır; triyajda karar verilir |

## 13. Sorumluluklar

Issue'lardaki "Suggested owner" alanına göre:

| İş | Issue | Sahip |
|---|---|---|
| Test stratejisi | #45 (Q-05) | M-05 |
| Backend entegrasyon ve sözleşme testleri | #46 (Q-06) | M-01 |
| Manuel test senaryoları | #47 (Q-07) | M-05, M-02 |
| Manuel test turları | #48 (Q-08) | Tüm ekip |
| Kullanılabilirlik testi | #49 (Q-09) | M-04, M-02 |
| Hata triyajı ve regresyon | #50 (Q-10) | M-01, M-02, M-04 |
| AI yanıt kalitesi | #36 (Q-01) | Dev-2 (M-0x eşlemesi `TBD`) |
| Web E2E, mobil UI, yük, OWASP | #37 (Q-02) | Dev-4 (M-0x eşlemesi `TBD`) |
| Kampüs saha testi | #38 (Q-03) | Dev-5 (M-0x eşlemesi `TBD`) |

## 14. Riskler

| Risk | Etki | Önlem |
|---|---|---|
| iOS WebView (WKWebView) çerez kısıtları auth handoff akışını bozabilir | Mobilde ders özelliklerine erişilemez | Handoff akışı iOS'ta P1 olarak test edilir (iOS kapsamdaysa) |
| Ekipte Mac yok | iOS simülatörü ve iOS Maestro kullanılamaz | iOS yalnızca gerçek cihazda manuel test edilir |
| Expo Go yalnızca güncel Expo SDK'yı destekler | Eski SDK ile iOS'ta test yapılamaz | SDK yükseltmesi regresyon penceresinden önce yapılır |
| `frontend` CI işi kırmızı | Web ve mobil testleri CI'da doğrulanmaz | F-01 (#1) ile lock dosyası eklenir |
| Sprint tarihleri belirsiz | Manuel turlar planlanamaz | Açık soru 1 |

## 15. Açık Sorular

1. Sprint bitiş tarihleri ne? (Project Plan v1.2)
2. iOS "Must" mı, "Should" mı? (Ürün sahibi kararı)
3. Kimde iPhone, Mac ve Android cihaz var; sürümleri ne?
4. Web ve mobil için zorunlu coverage eşiği olacak mı?
6. Bir PR, CI'daki bir iş kırmızıyken merge edilebilir mi? (Şu an `frontend` işi her PR'da kırmızı; §8.)
7. Web E2E (Playwright), Maestro ve AI değerlendirme testleri CI'da çalışacak mı? Kullanılabilirlik
   testi kayıtları nerede tutulacak? (§3; karar Q-01 #36, Q-02 #37 ve Q-09 #49 sahiplerinin)
8. Eski issue'lardaki Dev-1 … Dev-5 rolleri hangi ekip üyelerine (M-01 … M-05) karşılık geliyor? (§13)
