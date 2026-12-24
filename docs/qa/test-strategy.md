# HiveITU Test Stratejisi ve Test Planı

> **Issue:** #45 (Q-05) · **WBS:** WBS-14.1 · **Sahip:** M-05 · **Durum:** Taslak
> **Son güncelleme:** 2026-12-10
>
> `TBD` ile işaretli alanlar ekip kararı bekler (§15). `TODO` ile işaretli alanlar yalnızca eksik bilgidir
> (ör. cihaz sürümü); karar gerektirmez ve öğrenildiğinde doldurulur.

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
| 6 Aralık | Sprint 4 sonu; WBS-14.6 penceresine (23 Kasım – 16 Aralık) düşen tek sprint sonu (manuel test turu, §9) | Project Plan v1.2 §3, §5.3 |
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
| Web E2E | Playwright (API `page.route` ile mock) | `apps/web/e2e/` | #37 (Q-02) | Evet (Project Plan v1.2 §2 WBS-14.3; §1.2 D-06 "All tests green in CI") |
| Mobil bileşen | jest-expo + React Native Testing Library | `apps/mobile/src/**` | Mobil görevler | Evet (F-06 sonrası) |
| Mobil UI akışı | Maestro | `apps/mobile/.maestro/` | #37 (Q-02)¹ | Yalnızca Android emülatöründe². iOS akışları M-01'in Mac'inde elle koşulur (Project Plan v1.2 §2 WBS-14.3; §1.2 D-06; ekip kararı 2026-12-05) |
| AI yanıt kalitesi | Değerlendirme seti + insan rubriği | `docs/evaluations/`, `services/api/tests/evaluation/` | #36 (Q-01) | Hayır; değerlendirme çoğunlukla manuel (Project Plan v1.2 Changelog v1.1, §2 WBS-6.5) |
| Manuel fonksiyonel / keşif | Test senaryoları | `docs/qa/manual-test-cases.md` | #47 (Q-07), #48 (Q-08) | Hayır |
| Kullanılabilirlik | 3–5 öğrenciyle oturum | `docs/qa/usability-test.md` (katılımcılar P1–P5 olarak anonim; isim, e-posta, ses ve görüntü yok; §15) | #49 (Q-09) | Hayır |
| Kampüs saha testi | Gerçek cihaz, Ayazağa | `docs/qa/campus-field-test.md` | #38 (Q-03) | Hayır |

¹ `docs/backlog.json` Maestro'yu Q-02'ye, `apps/mobile/AGENTS.md` Q-03'e bağlıyor. Bu belgede Q-02 varsayıldı.
² iOS için CI'da macOS runner gerekir; Project Plan v1.2 §2 WBS-14.3 platform belirtmediği için CI yalnızca Android ile sınırlandı.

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
- **Backend'de test-first zorunlu:** Davranış ekleyen ya da değiştiren her backend PR'ında testler koddan
  önce, ayrı bir commit'te gelir ve o commit'te kırmızıdır ("önce kırmızı"). Ardından kodu getiren commit
  testleri yeşile çevirir. Kaynak: Project Plan v1.2 §2, "Unit tests are part of each implementation
  activity (test-first)". İnceleyen kişi bunu commit sırasından ve PR şablonundaki "Nasıl Test Edildi?"
  bölümünden kontrol eder. Backend PR'ları (#65, #78, #98, #102, #107, #117, #121) bu sırayla geliyor.
- **Web ve mobilde test-first önerilir:** Testi koddan önce yazmak önerilir, zorunlu değildir; testin
  kodla aynı PR'da gelmesi zorunludur. Bu, Plan'daki test-first kuralından bilinçli bir sapmadır:
  ekran ve bileşen davranışı çoğu zaman tasarımla birlikte netleşir ve web ve mobil testleri #1 (F-01)
  gelene kadar CI'da koşmaz (§8). (M-05 önerisi, PR #58 incelemesinde onaylanır)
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
| Web | Eşik yok; coverage raporlanır | Hayır (yine de düşürülemez) | M-05 önerisi (2026-12-03), PR #58 incelemesinde onaylanır; Project Plan v1.2 §1.2 D-06, §2 WBS-14.4 |
| Mobil | Eşik yok; coverage raporlanır | Hayır (yine de düşürülemez) | M-05 önerisi (2026-12-03), PR #58 incelemesinde onaylanır; Project Plan v1.2 §1.2 D-06, §2 WBS-14.4 |

`app/modules/_template/` coverage hesabına dahil değildir.

Project Plan yalnızca backend için eşik koyar (D-06: "backend coverage ≥ 70%"). Web ve mobil coverage'ı
WBS-14.4'teki coverage raporunda yayımlanır. Eşik olmasa da `AGENTS.md` altın kural 3 gereği coverage düşürülemez.

## 7. Test Verisi ve Ortamlar

- **Backend test veritabanı:** MySQL 8.4; veritabanı adı `_test` ile bitmek zorundadır (CI: `hiveitu_test`).
  Kaynak: `services/api/tests/conftest.py` (F-02, PR #55).
  - **`_test` koruması:** `DATABASE_URL`'deki veritabanı adı `_test` ile bitmiyorsa DB testleri çalışmadan
    durur. Böylece dev verisi yanlışlıkla silinmez.
  - **İzolasyon:** `db` fixture'ı her testi bir dış transaction içinde çalıştırır. Koddaki `commit()` yalnızca
    bir SAVEPOINT'i kapatır; test sonunda her şey geri alınır. Testlerde DDL (CREATE/ALTER/DROP) çalıştırılmaz,
    çünkü MySQL'de DDL örtük commit yapar.
  - **`db` marker'ı:** `db` veya `db_engine` fixture'ını kullanan testler otomatik olarak `db` ile işaretlenir.
    MySQL'e erişilemezken bir DB testi çalıştırılırsa test **skip edilmez**, açık bir hatayla düşer.
  - **Yerel kurulum (tek seferlik):**
    `docker compose up -d db`, ardından `hiveitu_test` veritabanını oluşturup `hive` kullanıcısına yetki verin
    (komut `conftest.py` içindeki yardım metninde) ve
    `DATABASE_URL=mysql+pymysql://hive:hive@localhost:3306/hiveitu_test` tanımlayın.
- **AI:** `LLM_PRIMARY_PROVIDER=fake` (CI ve yerel testlerde zorunlu).
- **Mock API:** Web ve mobil ekranlar, API'leri hazır olmadan mock sunucuya karşı test edilir (#44, F-08).
- **Seed verisi:** Migration'da değil, idempotent seed script'lerinde (`app/modules/<modül>/seed.py`).
- **Manuel testlerin yapılacağı ortam:**

| Dönem | Ortam | Backend | AI sağlayıcı |
|---|---|---|---|
| Railway deploy hazır olana kadar (#43) | Her testçinin yerel ortamı | `docker compose up`; telefonlar Expo Go ile LAN IP üzerinden (`.env.example`) | `fake` |
| Railway deploy hazır olduktan sonra | Ortak Railway ortamı | `main`'de CI yeşil olunca CI'ın test ettiği commit deploy edilir (#87, ADR-0012 §3.1) | Gerçek sağlayıcı (aylık 20 USD sınırı, #43) |

  - Kampüs saha testi (#38) ve 14–18 Aralık regresyonu **yalnızca Railway ortamında** yapılır.
    Bu nedenle #43 regresyon penceresinden önce tamamlanmalıdır.
  - Railway ortamında her test kaydına test edilen commit SHA'sı yazılır (§9). Yayındaki SHA,
    `GET /api/v1/health` yanıtındaki `commit` alanından okunur (#100, #88).
  - Railway'de ayrı bir test ortamı yoktur; test verisi canlı veritabanına yazılır.
    Sürüm öncesinde veritabanı sıfırlanmaz (karar 2026-12-24, ADR-0012 §1, #479). Test kalıntıları
    Q-04'te (#39) temizlenir: test içerikleri kaldırılır, test hesapları askıya alınır, demo
    hesaplarına dokunulmaz.

## 8. CI ve Yerel Doğrulama

### Yerel doğrulama (PR öncesi zorunlu)

| Komut | Ne koşar | Ne zaman |
|---|---|---|
| `python scripts/verify.py` | ruff format/lint, OpenAPI kontrolü, `pytest --cov -m "not db"` (DB testleri **hariç**), frontend kontrolleri (kuruluysa) | Her PR'dan önce; MySQL gerekmez |
| `python scripts/verify.py --db` | Yukarıdakiler + Alembic tek head + upgrade → downgrade → upgrade + `db` testleri (**tüm** testler) | Migration veya DB'ye dokunan kod varsa; MySQL çalışıyor ve `DATABASE_URL` `_test` ile biten bir DB'yi gösteriyor olmalı (§7) |
| `cd services/api && pytest -m "not db"` | Yalnızca DB gerektirmeyen backend testleri | Hızlı yerel döngü |

`db` testleri hariç tutulduğunda (`-m "not db"`) bu testler **seçim dışı** kalır, skip sayılmaz.
Yerelde `verify.py` yeşil olsa bile CI kırmızı olabilir: CI `db` testlerini de koşar.
DB'ye dokunan bir değişiklikte PR'dan önce `--db` ile çalıştırın.

### CI işleri (`.github/workflows/ci.yml`)

- `pr-governance`: PR'daki AI Kullanım Raporu
- `backend`: MySQL 8.4 servisiyle (`hiveitu_test`, `ENV=test`, `LLM_PRIMARY_PROVIDER=fake`) ruff, OpenAPI kontrolü,
  Alembic tek head + upgrade → downgrade → upgrade ve filtresiz `pytest --cov`. Yani `db` testleri dahil
  **tüm** testler koşar. Backend coverage %70'in altına düşerse iş kırmızı olur (`fail_under = 70`, §6).
- `frontend`: generate drift, lint, typecheck, test, build
- **Bilinen sorun:** `pnpm-lock.yaml` henüz yok (F-01, #1). #69'dan beri `frontend` işi lock dosyası yokken pnpm
  adımlarını **atlıyor** ve yalnızca bir uyarıyla **yeşil** bitiyor. Yani `frontend` yeşil olsa da web ve mobil
  lint, typecheck, test ve build CI'da **çalışmıyor**. Lock dosyası gelince adımlar kendiliğinden çalışır.
  O zamana kadar web ve mobil PR'larında testlerin yerelde koşulduğu "Nasıl Test Edildi?" bölümünde gösterilir.

### Merge kuralları

- **Kırmızı CI:** Tüm CI işleri yeşil olmadan merge yapılmaz. #1 gelene kadar `frontend`'in yeşil olması web ve
  mobil kontrollerinin geçtiği anlamına gelmez (yukarıdaki "Bilinen sorun"). (M-05 önerisi, PR #58 incelemesinde onaylanır)
- **Onaysız merge yok:** GitHub, ücretsiz organizasyondaki özel repolarda branch protection'a izin vermediği için
  `main` teknik olarak korunmuyor. Bu nedenle ekip kuralı: hiçbir PR, PR sahibi dışında en az bir ekip üyesinin
  onayı (Approve) olmadan merge edilmez. CODEOWNERS'taki onaylayıcı kuralları da bu kurala dahildir.
  AI agent'lar PR onaylamaz ve merge etmez (`AGENTS.md` altın kural 10). (M-05 önerisi, PR #58 incelemesinde onaylanır)

## 9. Manuel Test Turları

- **Zamanlama:** Her sprint sonunda (#48). WBS-14.6 (manuel fonksiyonel ve keşif testleri) 23 Kasım – 16 Aralık arasındadır (Project Plan v1.2 §5.3).
  Bu pencereye yalnızca bir sprint sonu (6 Aralık) düştüğü için iki tur yapılır (ekip kararı, 2026-12-05):

| Tur | Tarih | Kapsam | Koşul |
|---|---|---|---|
| Tur 1 | 7 Aralık (yapıldı; plan 6 Aralık, Sprint 4 sonu) | Auth API (T-01.1): kayıt, doğrulama, giriş, roller | #65 6 Aralık'ta merge edildiği için bir gün kaydı. Yerelde, `main` `752243c` ile yapıldı: 54/54 kontrol geçti; MT-US02-04 eki (#95, `main` `cd5d666`) 11/11; toplam 65/65, hata yok. Kayıt #99, özet #48. |
| Tur 2 | 14–18 Aralık | Regresyon penceresi (§12) Tur 2'nin yerine geçer | — |

- **Başlangıç:** Turlar, senaryo tasarımı (#47, WBS-14.5) bittikten sonra başlar. Project Plan v1.2 §5.1: "test case design
  precedes the manual test rounds"; #48, #47'ye bağlıdır.
- **Sprint takvimi:** Sprintler iki haftadır ve Sprint 1, 12 Ekim'de başlar (Project Plan v1.2 §1.1).
  Sprint 3 ve 4'ün bitiş tarihleri planda açıkça yazılıdır (§3, §7). Diğer tarihler iki haftalık döngüden hesaplanmıştır.

| Sprint | Tarihler | Kaynak |
|---|---|---|
| Sprint 1 | 12 – 25 Ekim | Plan §1.1 (hesaplanan bitiş) |
| Sprint 2 | 26 Ekim – 8 Kasım | Hesaplanan |
| Sprint 3 | 9 – 22 Kasım | Plan §3 ("end of Sprint 3 (22 Nov)") |
| Sprint 4 | 23 Kasım – 6 Aralık | Plan §3, §7 ("end of Sprint 4 (2026-12-06)") |
| Sprint 5 | 7 – 20 Aralık | Hesaplanan |
| Sprint 6 | 21 – 28 Aralık (plan 28 Aralık'ta biter) | Plan §1.1 |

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
| iOS (Expo) | Tam (Expo Go ile; mağaza yayını kapsam dışı) | Requirements Specification v1.1 §2.2 NFR-11; Project Plan v1.2 §1.2 D-03 ve D-06, §2 WBS-11.1 ve WBS-14.6, §1.1 "Out of scope" |

### 10.2 Cihazlar

M-05 önerisi (2026-12-03), PR #58 incelemesinde onaylanır: minimum set, yani her platform için bir gerçek cihaz. Mobil tarayıcı testleri aynı telefonlarda yapılır.
Web tarayıcıları Requirements Specification v1.1 §2.2 NFR-11'den gelir: güncel Chrome, Firefox ve Safari; masaüstü ve mobil.
Cihaz sahipleri ekip grup mesajından alınmıştır (2026-12-05). `TODO` alanları yalnızca eksik bilgidir (belgenin başındaki nota bakın).

| Platform | Ortam | Sorumlu | Kullanım |
|---|---|---|---|
| Web | Chrome (güncel), masaüstü | Tüm ekip | Manuel turlar, Playwright |
| Web | Firefox (güncel), masaüstü (Windows) | M-03 (Hamza) | Manuel turlar |
| Web | Safari (güncel), masaüstü (macOS) | M-01 (Yusuf) | Manuel turlar |
| Web | Safari iOS ve Chrome Android, 360px | Aşağıdaki iOS ve Android cihazların sorumluları | Responsive ve embed kontrolü |
| Android | 1 gerçek cihaz, Android `TODO` (sürüm), Expo Go | M-03 (Hamza) | Manuel turlar, saha testi |
| Android | 1 emülatör | CI (`TODO`: yerelde koşacak üye) | Maestro (CI'da yalnızca Android, §3) |
| iOS | iOS simülatörü (Xcode), Expo Go | M-01 (Yusuf) | Manuel turlar, iOS Maestro akışlarının elle testi, auth handoff |
| iOS | 1 gerçek iPhone, iOS `TODO` (sürüm), Expo Go | `TODO` (sahibi) | Saha testi (check-in konum gerektirir), auth handoff |

- Simülatör gerçek konum vermez; check-in ve geofence (P1, §11) gerçek iPhone'da test edilmelidir. Gerçek iPhone
  bulunana kadar iOS check-in'i simülatörün konum simülasyonuyla ve mobil demo moduyla (T-09.2) test edilir.

## 11. Öncelik Kuralları

Varsayılan öncelik, Requirements Specification v1.1'deki gereksinim önceliğinden (MoSCoW) gelir.
Aşağıdaki riskli akışlar ise gereksinim önceliğinden bağımsız olarak **her zaman P1** sayılır.

| Öncelik | Tanım | Ne zaman, hangi platformda |
|---|---|---|
| P1 | **Must** hikâyeleri + aşağıdaki riskli akışlar | Her turda; web, Android ve iOS (yalnızca özelliğin bulunduğu platformlarda; ör. admin ve moderasyon ekranları yalnızca web'de, §1) |
| P2 | **Should** hikâyeleri | Her turda web ve Android; iOS'ta regresyondan önce en az bir kez |
| P3 | Görünüm, filtreleme/sıralama, boş ekranlar, metinler (belgelerde Could önceliği yoktur; Requirements Specification v1.1 §2.1) | Yalnızca web; regresyon penceresinde |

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
| 19 Aralık | Must işleri ve testleri biter; regresyonda bulunan hataların son düzeltme ve yeniden test günü (Project Plan v1.2 §5.3: "Must work and tests done 2026-12-19") |
| 20–24 Aralık | Buffer; release hazırlığı (WBS-13.4, 21–24 Aralık) bu sürede yapılır (Project Plan v1.2 §5.2) |
| 25 Aralık | Code freeze |

### Regresyondan sonra biten testler

WBS-14.4 (performans ve güvenlik, 16–19 Aralık) ve WBS-14.7 (kullanılabilirlik, 6–19 Aralık), regresyon çıkışından
(18 Aralık) sonra biter (Project Plan v1.2 §5.3). Bu testlerin bulguları **19 Aralık'a kadar** düzeltilir ve yalnızca
ilgili senaryolar yeniden test edilir; tüm regresyon tekrarlanmaz. (Ekip kararı, 2026-12-05)

### Giriş kriterleri (14 Aralık)

- Tüm **Must** özellikleri `main`'e merge edilmiştir.
- Railway ortamı çalışır durumdadır (§7, #43).
- Açık Kritik hata bulunması regresyonun başlamasını engellemez; bu hatalar regresyon sırasında düzeltilir.

### Çıkış kriterleri (18 Aralık)

- Tüm **P1 ve P2** senaryoları geçmiştir.
- Açık **Kritik** veya **Yüksek** hata yoktur.
- Backend coverage ≥ %70'tir (§6).
- Orta ve Düşük hatalar issue olarak açılmış ve triyajda kabul edilmiştir (#50).
- 18 Aralık'a kadar bitmemiş ve regresyondan geçmemiş Should hikâyeleri v1.0.0'a girmez. Bu hikâyelerin P2 senaryoları
  çıkış kriterinden çıkarılır (Project Plan v1.2 §5.2).

### Code freeze (25 Aralık) sonrası

- Yalnızca **Kritik** hatalar düzeltilir.
- Her düzeltme bir regresyon testiyle gelir (§4) ve ardından tüm P1 senaryoları yeniden test edilir.
- **İstisna:** Kampüs saha testi (WBS-9.4, #38) 25 Aralık'a kadar sürer ve yalnızca check-in yarıçaplarını
  (konfigürasyon verisi) değiştirir. Bu değişiklik yeni regresyon gerektirmez (Project Plan v1.2 §5.2).

### Hata önem dereceleri

| Derece | Tanım | Code freeze öncesi düzeltilmeli mi? |
|---|---|---|
| Kritik | Bir P1 akışı çalışmıyor ve geçici çözüm yok; veri kaybı; güvenlik veya gizlilik ihlali (yetkisiz erişim, konum verisinin saklanması, token sızması); uygulama açılmıyor | Evet (freeze sonrasında da düzeltilir) |
| Yüksek | Bir Must veya Should akışı bozuk ama geçici çözüm var; ya da bir P1 akışı yalnızca tek bir platformda bozuk | Evet (çıkış kriteri) |
| Orta | Akış çalışıyor ama davranış yanlış veya eksik (ör. yanlış sayaç, yanlış hata mesajı); ya da bir P2/P3 akışı bozuk | Hayır; triyajda karar verilir |
| Düşük | Görünüm, metin veya hizalama sorunu; işlevi etkilemiyor | Hayır; triyajda karar verilir |

## 13. Sorumluluklar

Sahipler, issue'nun WBS numarasına göre Project Plan v1.2 §4.2'den (Member-to-Activity Assignment) alınmıştır.
İlk isim sahiptir, diğerleri ortak sahiptir.

| İş | Issue | WBS | Sahip | Yedek |
|---|---|---|---|---|
| Test stratejisi | #45 (Q-05) | WBS-14.1 | M-05 | M-01 |
| Backend entegrasyon ve sözleşme testleri | #46 (Q-06) | WBS-14.2 | M-01 | M-05 |
| Manuel test senaryoları | #47 (Q-07) | WBS-14.5 | M-05, M-02 | M-01 |
| Manuel test turları | #48 (Q-08) | WBS-14.6 | Tüm ekip | — |
| Kullanılabilirlik testi | #49 (Q-09) | WBS-14.7 | M-04, M-02 | M-05 |
| Hata triyajı ve regresyon | #50 (Q-10) | WBS-14.8 | M-01, M-02, M-04 | M-05 |
| AI yanıt kalitesi | #36 (Q-01) | WBS-6.5 | M-03, M-04 | M-01 |
| Web E2E ve mobil UI testleri | #37 (Q-02) | WBS-14.3 | M-04, M-02, M-05 | M-01 |
| Yük testi, OWASP kontrolleri, coverage raporu | #37 (Q-02) | WBS-14.4 | M-02 | M-04 |
| Kampüs saha testi | #38 (Q-03) | WBS-9.4 | M-01, M-04 | M-05 |

Eski issue'lardaki `Dev-1` … `Dev-5` rolleri Project Plan'da tanımlı değildir ve belirli bir kişiye karşılık gelmez.
Bu nedenle sahip, rolden değil WBS numarasından bulunur.

## 14. Riskler

| Risk | Etki | Önlem |
|---|---|---|
| iOS WebView (WKWebView) çerez kısıtları auth handoff akışını bozabilir | Mobilde ders özelliklerine erişilemez | Handoff akışı iOS'ta P1 olarak test edilir |
| Ekipte gerçek iPhone sahibi henüz belli değil (§10.2) | iOS'ta check-in ve geofence gerçek konumla test edilemez | Sahibi bulunana kadar simülatörde konum simülasyonu ve demo modu kullanılır; saha testinden (#38) önce bir iPhone ayarlanır |
| Tek Mac M-01'de | iOS simülatörü ve masaüstü Safari testleri tek kişiye bağlı | iOS ve Safari senaryoları M-01'in tur planına önceden konur; M-01 yoksa bu senaryolar bir sonraki tura kayar |
| Expo Go yalnızca güncel Expo SDK'yı destekler | Eski SDK ile iOS'ta test yapılamaz | SDK yükseltmesi regresyon penceresinden önce yapılır |
| `frontend` CI işi lock dosyası olmadan testleri atlıyor (§8) | Web ve mobil testleri CI'da doğrulanmaz; iş yine de yeşil görünür | F-01 (#1) ile lock dosyası eklenir; o zamana kadar testler yerelde koşulur ve PR'da gösterilir |

## 15. Açık Sorular

1. ~~Kullanılabilirlik testi kayıtları nerede tutulacak? (§3; karar Q-09 #49 sahiplerinin, M-04 ve M-02)~~
   **Karar (M-04, 2026-12-07, [#58 yorumu](https://github.com/AI-Victims/hiveitu/pull/58#issuecomment-7467997662)):**
   kayıtlar tek dosyada, `docs/qa/usability-test.md` içinde tutulur (#49'un kapsamı). Oturum başına: tarih,
   kolaylaştırıcı, anonim katılımcı kodu (P1–P5), cihaz/tarayıcı, görev, adım sayısı, süre, sonuç, bulgu ve issue
   linki. İsim, e-posta, ses ve görüntü repoya girmez; onam formları repo dışında saklanır.

Açık soru yok.
