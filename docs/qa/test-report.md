# HiveITU Yazılım Test Raporu

> **Issue:** #237 (Q-11) · **WBS:** WBS-15.5 (Project Plan v1.2) · **Sahip:** M-05 (Cenk) · **Yedek:** M-01 (Yusuf) · **Durum:** Teslim sürümü (24 Aralık 2026)
> **Son güncelleme:** 2026-12-24 · **Teslim:** 24 Aralık
>
> **Kaynaklar:** Requirements Specification v1.1 (`docs/RequirementsSpec.md`, tag `requirements-spec-v1.1`:
> §2.1 FR'ler ve öncelikleri, §2.2 NFR'ler, §3.2 kullanıcı hikâyeleri, §3.4 use case'ler); Project Plan v1.2
> (`docs/ProjectPlan.md`, tag `project-plan-v1.2`);
> test stratejisi `docs/qa/test-strategy.md` (#45, PR #58); manuel test senaryoları `docs/qa/manual-test-cases.md`
> (#47, PR #60, PR #197).
>
> Bu rapor `main` `c2262ba` (2026-12-14) hâline göre yazıldı; §2.1, §2.2, §4, §7 ve §9 `main` `c4c143e`
> (2026-12-16) hâline göre güncellendi; §2.1, §2.2, §5, §7, §8, §9 (bağımlılık ve E2E) ve §10 `main` `8f02fd0`
> (2026-12-23) hâline göre güncellendi; §3, §7'deki durumlar ile §4.4, §6, §8, §9 ve §11'in ilgili yerleri `main` `a8ea008`
> (2026-12-24) hâline göre güncellendi; §4.4'teki elle koşuların commit'leri, biliniyorsa, §4.4'te yazılıdır. Raporun her sayısı kaynağını (commit, CI koşusu,
> dosya veya issue) yanında yazar. Sonucu olmayan konular
> "24 Aralık itibarıyla sonuç bildirilmedi" notu taşır. Kampüs saha testinin kaynağı `docs/qa/campus-field-test.md`
> (#38, PR #486), kullanılabilirlik testinin kaynağı `docs/qa/usability-test.md` (#49, PR #494) dosyasıdır.

---

## 1. Amaç ve Kapsam

Bu rapor, HiveITU v1.0.0'ın code freeze (24 Aralık; Project Plan v1.2'de 25 Aralık) öncesindeki test sonuçlarını özetler: hangi testlerin
yapıldığını, sonuçlarını, bulunan hataları, gereksinimlerin testlerle nasıl karşılandığını, kalan riskleri ve
test çalışmasında AI kullanımını.

- **Kapsam:** Requirements Specification v1.1'deki 17 kullanıcı hikâyesi (US-01 … US-17) ve bağlı fonksiyonel
  gereksinimler (FR-01 … FR-48); backend API, web uygulaması (embed modu dahil) ve mobil uygulama. Kapsam tanımı
  test stratejisinin §1 bölümüyle aynıdır.
- **Kapsam dışı:** Ürün kapsamında olmayan özellikler test edilmez (test stratejisi §1 tablosu): çalışma
  gruplarında gerçek zamanlı sohbet ve dosya paylaşımı (`docs/backlog.json` T-05.1), ilanlarda kitap PDF'i ve
  ödeme (T-07.1), eğitmen puanlama (T-02.1), moderasyon ve admin ekranlarının mobil sürümü
  (`docs/architecture.md` §1), ders özellikleri için native mobil ekranlar (`apps/mobile/AGENTS.md`).
- **Dönem:** Test çalışması Sprint 1'in başından (12 Ekim) code freeze'e (24 Aralık) kadar sürer. Manuel turlar:
  Tur 1 (7 Aralık) ve 14–18 Aralık regresyon penceresi (test stratejisi §9, §12; #48, #50).
- **Okuyucu:** Ders ekibi (TA), Product Owner ve proje ekibi.

## 2. Test Stratejisi Özeti

Strateji `docs/qa/test-strategy.md` dosyasındadır (#45, PR #58). Bu bölüm yalnızca raporu okumak için gereken
özeti verir.

**Test seviyeleri** (test stratejisi §3):

| Seviye | Araç | CI'da |
|---|---|---|
| Backend birim / modül ve entegrasyon | pytest + MySQL test DB (`services/api/tests/`) | Evet |
| Mimari kurallar (modül sınırları) | pytest, AST (`services/api/tests/test_architecture.py`) | Evet |
| API sözleşmesi | `export_openapi.py --check`, üretilen TS tiplerinin kontrolü | Evet |
| Web bileşen ve E2E | Vitest + RTL; Playwright (#37) | Evet |
| Mobil bileşen ve UI akışı | jest-expo + RNTL; Maestro (yalnızca Android emülatörü) (#37) | Kısmen |
| AI yanıt kalitesi | Değerlendirme seti + insan rubriği (`docs/evaluations/`, #36) | Hayır |
| Manuel fonksiyonel ve keşif | `docs/qa/manual-test-cases.md` (#47, #48) | Hayır |
| Kullanılabilirlik | 3–5 öğrenciyle oturum (`docs/qa/usability-test.md`, #49) | Hayır |
| Kampüs saha testi | Gerçek cihaz, Ayazağa (#38) | Hayır |

**Temel kurallar:**

- **Test-first:** Yeni davranış önce kırmızı testle gelir; testler silinmez, atlanmaz, zayıflatılmaz
  (`AGENTS.md` altın kural 3; test stratejisi §4).
- **Coverage:** Backend ≥ %70 branch coverage, CI'da `fail_under = 70` (`services/api/pyproject.toml`; Project
  Plan v1.2 §1.2 D-06). Web ve mobil için eşik yoktur, coverage raporlanır ve düşürülemez (test stratejisi §6).
  Bu raporda web ve mobil coverage ölçülmedi; backend coverage §3'tedir.
- **Yerel doğrulama:** Her PR öncesi `python scripts/verify.py` yeşil olmalıdır; CI aynı kontrolleri koşar
  (test stratejisi §8).
- **Öncelik:** P1 = Must hikâyeleri ve her zaman P1 sayılan riskli akışlar (kayıt/giriş ve roller, auth handoff
  ve WebView, check-in ve konum gizliliği, dilekçe imzası, ilan kapasitesi); P2 = Should hikâyeleri; P3 = görünüm
  ve metin kontrolleri. MoSCoW önceliği Requirements Specification v1.1 §2.1 ve §3.2'den gelir (test stratejisi §11).
- **Turlar ve regresyon:** Tur 1 (7 Aralık, yalnızca auth API) ve Tur 2'nin yerine geçen regresyon penceresi
  (14–18 Aralık). Regresyon yalnızca Railway ortamında yapılır; ekranı olmayan özellikler API düzeyinde
  (Swagger veya `curl`) test edilir (test stratejisi §7, §9, §12; `manual-test-cases.md` §1).
- **Çıkış kriterleri (18 Aralık):** Tüm P1 ve P2 senaryoları geçmiş; açık Kritik veya Yüksek hata yok; backend
  coverage ≥ %70; Orta ve Düşük hatalar triyajda kabul edilmiş (test stratejisi §12; #50).
- **Hata önem dereceleri:** Kritik, Yüksek, Orta, Düşük; tanımlar test stratejisi §12'dedir. Hatalar `[bug]`
  issue şablonuyla açılır.

### 2.1 Test Ortamları

| Ortam | Ne için | Backend ve veritabanı | AI sağlayıcı | Kaynak |
|---|---|---|---|---|
| Yerel | Geliştirme, PR öncesi `verify.py`, Tur 1, API regresyonunun yerel provası | `docker compose`: MySQL 8.4 ve API. Otomatik testler adı `_test` ile biten ayrı bir veritabanında koşar (`_test` koruması, `services/api/tests/conftest.py`). Regresyon provası boş ve ayrı bir veritabanında (`hiveitu_regr`) yapıldı | `fake` (ağ yok) | Test stratejisi §7; `docs/qa/regression.md` §2 (PR #251); 23 Aralık'taki yerel elle koşular §4.4'tedir |
| CI (GitHub Actions) | Her PR ve `main` push'u | `ci.yml` `backend` işi: `ubuntu-latest`, MySQL 8.4 servisi, `hiveitu_test`. `frontend` işi: pnpm kurulumu, üretilen tiplerin drift kontrolü, lint, typecheck, test ve web build. `e2e` işi (`Web E2E (Playwright · Chromium)`): yalnızca Chromium, Vite dev sunucusu, API `page.route` ile mock'lanır (veritabanı ve AI sağlayıcısı kullanılmaz); CI'da 2 yeniden deneme, hata olursa `test-results` artefaktı yüklenir | `fake` | `.github/workflows/ci.yml`; test stratejisi §8 |
| Railway (prod) | Regresyonun resmî koşusu, kampüs saha testi, demo | `main`'de CI yeşil olunca `deploy.yml` API'yi (ve değiştiyse web'i) deploy eder; deploy sonrası `/api/v1/health` ve web `/version.json` yeni SHA ile kontrol edilir. Railway MySQL (8.4), Chroma volume'u `/data/chroma`. Ayrı bir test ortamı yoktur | `anthropic` (2026-12-15'ten beri; `AI_MONTHLY_TOKEN_BUDGET` 30000000 (24 Aralık'ta Railway panelinden okundu; 15 Aralık'ta 4000000 idi)) | `.github/workflows/deploy.yml`; `docs/deploy/railway.md` §3, §4; test stratejisi §7 |

### 2.2 Test Türleri ve Araçlar

| Tür | Araç / komut | Ne kontrol eder | Nerede koşar |
|---|---|---|---|
| Backend birim, modül ve entegrasyon | `pytest` (`services/api/tests/`) | Uçlar, servisler, işler; başarılı yol, yetkisiz, yasak rol ve validasyon (`AGENTS.md` §6). DB gerektiren testler `db` marker'ı taşır | Yerel, CI |
| Mimari kurallar | `pytest` (`test_architecture.py`) | Modüller arası import yalnızca `app.modules.<x>.public` | Yerel, CI |
| Coverage | `pytest --cov`, `fail_under = 70` (`services/api/pyproject.toml`) | Backend branch coverage ≥ %70 | CI (yerelde `verify.py --db`) |
| Birleşik yerel doğrulama | `python scripts/verify.py` (`--db`, `--area`, `--all`) | Ruff format ve lint, OpenAPI sözleşmesi güncel mi, pytest ve coverage; `--db` ile Alembic tek head ve upgrade → downgrade → upgrade ve `db` testleri (yalnızca `_test` veritabanında); frontend kuruluysa üretilen tiplerin drift'i, lint, typecheck, test | Yerel (her PR öncesi zorunlu) |
| Sözleşme | `export_openapi.py --check`, `pnpm -r run generate` + `git diff --exit-code packages/shared` | `contracts/openapi.json` ve üretilen TS tipleri koda uygun mu | Yerel, CI |
| Web bileşen | Vitest + RTL (`apps/web`) | Bileşen, sayfa ve rota keşfi | Yerel, CI `frontend` işi |
| Web E2E | `pnpm --filter @hiveitu/web e2e` (Playwright, `apps/web/e2e/`) | 8 test: giriş, kayıt, ders arama ve talep, dilekçe imzalama, slayt sorusu, ilan oluşturma, rozetler ve açılış smoke testi. API mock'ludur; web'in gerçek backend ile çalıştığını **doğrulamaz**. `verify.py` E2E koşmaz | Yerel (elle), CI `e2e` işi |
| Mobil | jest-expo + RNTL; Maestro (#37) | Mobil kod `main`'de (iskelet #6, PR #199; check-in #30, PR #345; ders WebView #12, PR #325). Mobil test sayısı §3'tedir. **Mobil kodun** coverage'ı ölçülmedi (backend coverage ayrıca ölçülür: §3; §9 R1) | — |
| API regresyonu | `docs/qa/test-rounds/regresyon_api.py` (PR #251) | `manual-test-cases.md` §5, §7.3 ve §8'deki API adımlarını senaryo senaryo çalıştırır, sonucu JSON'a yazar (`docs/qa/test-rounds/`). Hedef `--base-url` ile verilir (yerel ya da Railway) | Yerel (prova), Railway (resmî koşu) |
| Manuel senaryolar | `docs/qa/manual-test-cases.md` (87 senaryo); kayıt şablonu test stratejisi §9 | Ekran adımları, betiğin yapamadığı adımlar (ertesi gün, uygulamayı kapatıp açma), log kontrolleri | Railway; Tur 1 ve 23 Aralık'taki elle koşuların bir kısmı yerelde (§4.4) |
| AI kalitesi, kullanılabilirlik, saha | `docs/evaluations/` (#36), `usability-test.md` (#49), `campus-field-test.md` (#38) | §6 | CI dışında |

## 3. Otomatik Testler ve Coverage

Sayılar son kod PR'ından (#505) sonraki `main` `a8ea008` üzerindeki CI koşusunun loglarından alınmıştır: [CI #927](https://github.com/AI-Victims/hiveitu/actions/runs/51647264453) (24 Aralık 2026, üç iş de başarılı).

| Test takımı | CI işi | Sonuç | Coverage |
|---|---|---|---|
| Backend (`pytest`, mimari kurallar dahil) | `backend` | 3247 geçti, 1 atlandı | **%99,33** (eşik %70) |
| Web (Vitest) | `frontend` | 1050/1050 test, 102 dosya | ölçülmedi |
| Mobil (jest-expo) | `frontend` | 503/503 test, 44 suite | ölçülmedi |
| `packages/tokens` | `frontend` | 150/150 test | ölçülmedi |
| `packages/shared` | `frontend` | 33/33 test | ölçülmedi |
| `packages/mock-api` | `frontend` | 34/34 test | ölçülmedi |
| **Web E2E** (Playwright, Chromium, mock API) | `e2e` | **8/8 geçti** | ölçülmedi |

`python scripts/verify.py` Web E2E testlerini koşmaz; E2E yalnızca CI'daki `e2e` işinde ya da elle (`pnpm --filter @hiveitu/web e2e`) çalışır.

## 4. Manuel Test Sonuçları (Tur 1 ve Regresyon)

**Sonuç durumları** (`docs/qa/regression.md` §1, PR #251): **geçti**; **geçti (kısmi)**: betiğin yapamadığı bir adım
var (ekran adımı, ertesi gün, ⏳ işi), adım kayıtta yazılıdır; **kaldı**; **çalıştırılamaz**: bu ortamda
çalıştırılamaz, nedeni yazılıdır ve çıkış kriterine sayılmaz (`manual-test-cases.md` §1).

| Koşu | Tarih | Ortam | Commit | Kapsam | Kontrol sonucu | Kaynak |
|---|---|---|---|---|---|---|
| Tur 1 | 2026-12-07 | Yerel `docker compose`, `ENV=dev`, API | `752243c`; ek `cd5d666` | Auth API (T-01.1): kayıt, doğrulama, giriş, roller; ek MT-US02-04 | **65/65** geçti, hata yok | `docs/qa/test-rounds/2026-12-07-tur1.json` (`summary`); PR #99; #48 |
| API regresyonu, yerel prova | 2026-12-15 | Yerel, boş `hiveitu_regr` veritabanı, `LLM_PRIMARY_PROVIDER=fake`, API | `ce8daef` | 74 senaryo (`manual-test-cases.md` §5, §7.3, §8) | **342/345** geçti; 3 kontrol kaldı (B1); 8 adım betikte çalıştırılmadı | `docs/qa/test-rounds/2026-12-15-regresyon-yerel.json` (`summary`); `regression.md` §2 (PR #251) |
| API regresyonu, Railway | 2026-12-17 | Railway (prod), gerçek AI sağlayıcısı, API | `08d40c8` (`/health`) | 74 senaryo (`manual-test-cases.md` §5, §7.3, §8) | **312/313** geçti; 1 kontrol kaldı (MT-US09-03, süre); 9 adım betikte çalıştırılmadı | `docs/qa/test-rounds/regr_prod_2026-12-17.json` (`summary`; PR #251) |
| API regresyonu, Railway (yalnızca slayt) | 2026-12-21 | Railway (prod), gerçek AI sağlayıcısı, API | `0343c54` (`/health`) | 8 slayt senaryosu (MT-US08-01..04, MT-US09-01..04) | **31/31** kontrol geçti; 8/8 senaryo geçti (3'ü kısmi); 4 adım betikte çalıştırılmadı | `docs/qa/test-rounds/regr_prod_2026-12-21.json` (`summary`); §4.3 |
| Web manuel senaryolar (kısmi tur) | 2026-12-23 | Canlı web, Chrome | `e51557a` | 7 P1 senaryo, elle (M-05) | 6 geçti, 1 kısmi | §4.4 |
| 360 px yatay kayma kontrolü | 2026-12-24 | Canlı web, Chrome cihaz görünümü | `be94af1` | 10 ekran (M-05) | 10 ekranda yana kayma yok | §4.4 |
| Embed görünüm kontrolü (senaryo koşusu değil) | 2026-12-24 | Canlı web, Chrome 159, masaüstü genişliği | Ayrıca bakılmadı | 5 embed sayfası (M-05) | 5 sayfa logo ve menü olmadan açıldı, içerik geldi | §4.4 |
| Embed ve web, 360 px betik kontrolü (M-01; Claude Code; elle koşu değil) | 2026-12-24 | Yerel, gerçek API ve MySQL, masaüstü Chrome 360×740 | `1b4c168` (1.0.0) | 18 embed sayfası, 16 embed akışı, 34 web sayfası | Embed: taşma yok, 16/16 akış geçti; normal web: 32/34 temiz (#490) | §4.4 |
| Elle senaryolar, web ve Android (M-04) | 2026-12-23 | **Yerel** (canlı değil); web Chrome, Android Expo Go | Bildirilmedi | 18 senaryo | 18 geçti | §4.4 |
| Elle senaryolar, iPhone (M-01) | 2026-12-18 | iPhone, Expo Go, canlı API | `7393b42` | 4 senaryo | 2 geçti, 2 kısmi | §4.4 |
| Dilekçe PDF'i, iPhone (M-01; MT-US06-01) | 2026-12-23 | iPhone, Expo Go, **yerel** API | PR #456 dalı | 1 senaryo | 1 kısmi; **#500 öncesi sürümde**, eski PDF ile (Android'deki hata #493, PR #495 ile düzeltildi) | §4.4 |
| Dilekçe PDF'inin yeni hâli, web (M-05; MT-US06-01) | 2026-12-24 | Canlı web, Mac'te Chrome | `a8ea008` (deploy #273) | 1 senaryo | Geçti | §4.4 |
| Dilekçe PDF'inin yeni hâli, Android (M-03; MT-US06-01) | 2026-12-24 | Samsung S24 FE, Android 17, Expo Go, canlı API | `a8ea008` | 1 senaryo | Geçti | §4.4 |
| Dilekçe PDF'inin yeni hâli, iPhone (M-01; MT-US06-01) | 2026-12-24 | iPhone, Expo Go, canlı API | `a8ea008` | 1 senaryo | 1 kısmi | §4.4 |
| Kampüs saha testi, check-in (M-03; senaryo koşusu değil) | 2026-12-24 | Ayazağa, Android, Expo Go, canlı API | Kaydedilmedi | 5 lokasyon | 23 kayıtlı deneme: 12 kabul, 11 ret; ayrıca yaklaşık 3–4 beklenmedik ret | §6.2; PR #486 |
| Kullanılabilirlik testi (kolaylaştırıcı M-03; senaryo koşusu değil) | 2026-12-24 | Samsung S24 FE, Android 17; Expo Go ve telefon tarayıcısı | Kaydedilmedi | 3 öğrenci, 3 görev | Görevlerin hepsi tamamlandı. En fazla 3 adım: ilan 3/3, dilekçe 3/3, check-in 2/3 | §6.2; PR #494 |
| Demo modunda check-in, iPhone (M-05; senaryo koşusu değil) | 2026-12-24 | iPhone, Expo Go, canlı API, demo modu (konum okunmaz) | `e8d56d3` | 1 deneme | Geçti | §4.4 |

### 4.1 Tur 1 (7 Aralık)

Auth API'ye ait senaryolar yerelde, `main` `752243c` ile çalıştırıldı (testçi M-05, Alembic head `80a5940289ed`).
#95 (`manage_users.py`) merge edildikten sonra MT-US02-04 eklendi (`cd5d666`, §7.4). Toplam 65 kontrolün 65'i geçti;
hata bulunmadı. Kaynak: `2026-12-07-tur1.json` (`summary: {checks: 65, passed: 65}`), test stratejisi §12 Tur 1
satırı, PR #99.

### 4.2 API regresyonu: yerel prova (15 Aralık)

Railway koşusundan önce `regresyon_api.py` yerelde, boş ve ayrı bir veritabanında denendi (`ce8daef`, Alembic
`bd2195460829`, AI `fake`). Kaynak: `2026-12-15-regresyon-yerel.json` ve `regression.md` §2 (PR #251, 18 Aralık'ta merge edildi).

- **74 senaryo:** 63 geçti, 7 geçti (kısmi), 3 kaldı, 1 çalıştırılamaz.
- **Kontroller:** 345 kontrolden 342'si geçti. Kalan 3 kontrolün üçü de B1'dir (§7). 8 adım betikte
  çalıştırılmadı (geçti (kısmi) senaryolarındaki adımlar).
- **Kaldı (B1):** MT-US08-03 (2/3), MT-US09-02 (2/3), MT-US09-03 (1/2). Üçü de log kontrolüdür: `qcache hit` ve
  `AI kullanımı` satırları beklenirken hiç log yazılmadı. Neden uygulamada log yapılandırmasının olmamasıydı; #252 ile
  düzeltildi (§7).
- **Geçti (kısmi):** MT-US01-06 (uygulamayı kapatıp açma), MT-US05-04 (eşiği geri al), MT-US09-01 (sayfa
  referansı), MT-US12-06 (takvimde mesaj), MT-US13-01 (NFR-07, en fazla 3 adım), MT-US13-04 (ertesi gün aynı
  lokasyon), MT-US14-02 (f: ilan olayları). Bu adımlar Railway koşusuna ya da ekranlar geldikten sonraki elle koşulara bırakıldı (§4.3, §4.4).
- **Çalıştırılamaz:** MT-US16-04. `fake` sağlayıcıyla AI kontrolü yapılamadı; yorum `/moderation/unchecked`'te kaldı.
  Gerçek sağlayıcının olduğu 17 Aralık Railway koşusunda çalıştırıldı ve geçti (§4.3).
- **MT-US06-01 (dilekçe PDF'i):** 4/4 kontrol geçti, ama **#500 öncesi sürümde**, eski PDF ve eski yetki kuralıyla (§4.4).
- **Not:** Yerel prova `fake` AI ile yapıldığı için resmî sonuç değildir; test stratejisi §7'ye göre regresyon
  Railway'de yapılır.

### 4.3 API regresyonu: Railway koşusu

Resmî koşu `regresyon_api.py` ile Railway'de (`ENV=prod`, gerçek AI sağlayıcısı) 2026-12-17'de yapıldı (11:41–11:56
UTC, testçi M-05). Test edilen commit `/health`'e göre `08d40c8`, betiğin commit'i `9e6e108`. Kaynak:
`docs/qa/test-rounds/regr_prod_2026-12-17.json` (PR #251).

- **74 senaryo:** 67 geçti (60 geçti, 7 geçti (kısmi)), 1 kaldı, 5 çalıştırılamaz, 1 ayrı koşulacak (MT-US17-01).
- **Kontroller:** 313 kontrolden 312'si geçti, 1'i kaldı. 9 adım betikte çalıştırılmadı.
- **Kaldı:** MT-US09-03 (P1). Aynı soru tekrar sorulunca aynı cevap döndü (200, aynı cevap), ama süre 1,09 sn oldu.
  Hedef ≤ 1 sn. Railway logunda bu soru için `qcache hit` satırı elle görüldü, yani cevap saklanan cevaptan geldi ve
  senaryo işlevsel olarak geçti. Süreyi ölçen istemci Railway'e internet üzerinden bağlandığı için ağ gecikmesi de
  sürenin içindedir. NFR-04 değerlendirmesinde sunucu dışı süre ayrıca ölçülmedi (§6.1).
- **Geçti (kısmi):** MT-US01-06 (uygulamayı kapatıp açma: mobil ekran), MT-US05-04 (eşiği geri al: önceki eşik boştu,
  silme ucu yok), MT-US09-02 ve MT-US08-03 (Railway logunda elle bakılan adımlar; MT-US08-03'te "önceki sürüme
  dayalı" işareti, o tarihte #42 bekleniyordu), MT-US13-01 (NFR-07: mobil ekran, o tarihte #30 bekleniyordu),
  MT-US13-04 (ertesi gün aynı lokasyon), MT-US14-02 (f: ilan olayları, o tarihte #23 bekleniyordu). Üç issue da
  sonradan kapandı (§9 R2).
- **Çalıştırılamaz:** MT-US03-04 ve MT-US12-06 yalnızca yerelde yapılabilir (boş katalog, boş takvim gerekir; prod'da
  veri var). MT-US01-01, MT-US01-03 ve MT-US01-04 Railway'de yeni bir posta kutusu gerektirir (yeni kayıt,
  kayıtlı adresle ikinci kayıt, doğrulanmamış hesap).
- **Atlandı:** MT-US17-01 (ders listesi CSV yükleme, P1) bu koşuda atlandı (`--skip-us17-01`). Yerel provada geçti
  (15 Aralık, 6/6; `2026-12-15-regresyon-yerel.json`); **prod'da koşulmadı**.
- **MT-US06-01 (dilekçe PDF'i):** 4/4 kontrol geçti, ama **#500 öncesi sürümde**, eski PDF ve eski yetki kuralıyla (§4.4).
- Yerel provada `fake` AI yüzünden çalıştırılamayan MT-US16-04 (otomatik moderasyon) burada geçti (3/3).
- **MT-US08/09 prod regresyonu (21 Aralık, #360 deploy sonrası):** `regresyon_api.py --only` ile 8 senaryo Railway'de
  koşuldu (`ENV=prod`, test edilen commit `/health`'e göre `0343c54`, etiket `prod1221`). Kaynak:
  `docs/qa/test-rounds/regr_prod_2026-12-21.json`. **8/8 geçti** (5 geçti, 3 geçti (kısmi)); 17 Aralık'ta kalan
  MT-US09-03 bu koşuda geçti (aynı soru 0,10 sn; 17 Aralık'ta 1,09 sn). Diğer 7 senaryonun durumu ve adım sayıları
  17 Aralık'la aynı. MT-US08-03'ün 2. adımı ("önceki sürüme dayalı" işareti), kayıtta #42'ye (soru listesi) bağlı göründüğü için
  çalıştırılmadı. Log adımları Railway logundan elle işaretlendi:
  - MT-US09-02: ogrenci-b'nin aynı sorusu `qcache hit kind=exact qa_id=30` ✓ (ilk soru için tek AI satırı).
  - MT-US09-03: harf/noktalama farklı soru `qcache hit kind=exact qa_id=29` ✓, araya yeni AI satırı girmedi ✓.
  - MT-US08-03: v2'de `qcache hit` yok ✓; `AI kullanımı: ... document_version=2` satırı var ✓.
  - **Not 1:** ilk deneme MT-US08-01'in 3. adımında durdu (`GET /slides/courses/2/documents` → 403
    `NOT_COMMUNITY_MEMBER`, ogrenci-a). Neden betikteki `--only` hazırlık eksikliğiydi (hazırlık ogrenci-a'yı X
    topluluğundan çıkarıyor, tam koşuda MT-US04-01 yeniden katıyor); uygulama hatası değil. Betik düzeltildi (ogrenci-a
    yalnızca slayt senaryoları seçilince X'e katılır, ogrenci-c hiç katılmaz) ve koşu yeniden yapıldı.
  - **Not 2:** ilk denemede yüklenen bir test dokümanı (moderator-x, etiket `prod1221`) prod'da kaldı; bu yüzden
    ikinci koşuda "kütüphanede yeni doküman yok" adımı 2 doküman gösteriyor (17 Aralık'ta 1). Doküman silinmedi.

### 4.4 Web ve mobil manuel senaryolar

#### Web: canlı ortamda elle P1 turu (23 Aralık)

Canlı web, commit `e51557a`, Chrome 159.0.8154.113 (macOS arm64), testçi M-05 (Cenk). Saatler TSİ'dir ve adımın
bittiği bildirilen saattir.

| Senaryo | Sonuç | Saat | Not |
|---|---|---|---|
| MT-US01-03 | geçti (kısmi) | 18.06 | Yalnızca 1. adım koşuldu (kayıtlı adresle kayıt reddedildi). Diğer adımlar koşulmadı: kayıtsız İTÜ adresi yoktu |
| MT-US03-01 | geçti | 18.10 | — |
| MT-US09-01 | geçti | 18.15 | Cevaplar doğru slayta referans verdi; tekrar sorulan soruda aynı cevap hızlı geldi |
| MT-US10-01 | geçti | 18.18 | — |
| MT-US05-03 | geçti | 18.19 | İmza sonra geri çekildi |
| MT-US11-01 | geçti | 18.24 | Sapma: `ogrenci-c` canlıda askıda olduğu için 3. kullanıcı olarak `moderator-x` kullanıldı |
| MT-US16-02 | geçti | 18.29 | Bildirilen ilan moderatör kuyruğunda görünmedi; admin kuyruğunda göründü ve kaldırıldı. İlan listeden çıktı; "Bu ilan bir moderatör tarafından kaldırıldı" yazısı yalnızca ilanın kendi sayfasında. FR-42 ile uyumlu; senaryonun beklenen sonucu buna göre düzeltildi |

Koşu sonunda test dokümanı ve ilan kaldırıldı.

#### 360 px yatay kayma kontrolü (24 Aralık)

Canlı web, commit `be94af1`, Chrome 159 cihaz görünümü, yaklaşık 15.00–15.03 TSİ, testçi M-05 (Cenk). Ekranlar:
Etkinlikler, Dersler, İlanlar, Bildirimler, Topluluklar, Dilekçeler, Çalışma Grupları, Slayt Asistanı, Profil,
Rozetlerim. **Hiçbirinde yana kayma yok** (NFR-08). Embed modu bu kontrolde yoktu; embed ve boşluksuz çok uzun kelime
durumu aşağıdaki yerel betik kontrolünde denendi.

#### Embed görünüm kontrolü (24 Aralık)

Canlı web, Chrome 159, masaüstü genişliği, yaklaşık 15.56–15.58 TSİ, testçi M-05 (Cenk). Sayfalar:
`/embed/courses`, `/embed/communities`, `/embed/petitions`, `/embed/study-groups`, `/embed/slides`. **Beşi de logo ve
menü olmadan açıldı ve içerik geldi.** Sürüm yaklaşık 15.00'te `be94af1` olarak görülmüştü; embed kontrolü sırasında
ayrıca bakılmadı. Bu kontrolde 360 px genişliğe bakılmadı (360 px için aşağıdaki yerel betik kontrolü). Bu bir görünüm kontrolüdür, senaryo koşusu
değildir; aşağıdaki senaryo sayılarına dahil edilmedi.

#### Embed ve web: 360 px betik kontrolü, yerel ortam (24 Aralık)

M-01 (Yusuf). **Yerel ortam (canlı değil):** `main` `1b4c168` (1.0.0), gerçek API ve MySQL, masaüstü Chrome 360×740.
Tarayıcıyı **Claude Code betikle** kullandı. Bu bir elle koşu değildir; elle koşu sayılarına dahil edilmedi.

- **Embed 360 px:** 18 sayfa, öğrenci ve moderatörle 36 açılış. Üst menü ve gezinme çubuğu yok, yana taşma yok, embed
  dışına çıkan bağlantı yok.
- **Embed akışları:** 16/16 geçti (giriş aktarımı, bölümler arası geçiş, bağlantı kesilmesi, listeye ders ekleme, uzun
  soru, dilekçe yayımlama). MT-US04-01 … 05, MT-US05-03, MT-US06-01 (yalnızca PDF düğmesinin uygulamaya mesajı; #500 öncesi sürümde),
  MT-US07-01, 07-02 ve MT-US09-04 adımlarının bir kısmı ya da tamamı denendi; bir kısmı API ile hazırlandı. Bunlar
  senaryo sonucu olarak sayılmaz.
- **Normal web 360 px:** 34 sayfanın 32'si temiz. `/notifications` ve `/profile` boşluksuz çok uzun kelimede yana
  taşıyor (NFR-08; #490, önerilen derece Düşük, §7).
- **Denenmeyen:** gerçek telefon ve uygulama içi (MT-US15-01, 02), Safari, Firefox, slayt asistanının cevap üretmesi,
  doküman yükleme.

#### Web ve Android: elle senaryolar, yerel ortam (23 Aralık)

Testçi M-04 (Furkan). **Yerel ortam (canlı değil).** Web: Chrome 159.0.8154.113. Android: Xiaomi 14T Pro, Android 16
(BP2A.250605.031.A3), Expo Go. Commit: **bildirilmedi**.

| Platform | Senaryolar | Sonuç |
|---|---|---|
| Web ve Android (Expo Go) | MT-US01-01, 01-04, 01-05, 02-01, 05-03, 14-06, 11-02, 11-03, 11-04, 12-04, 12-05 | hepsi geçti |
| Yalnızca Android | MT-US01-06 | geçti |
| Yalnızca web | MT-US03-01, 03-02, 03-03, 03-08, 10-01, 12-03 | hepsi geçti |

#### iPhone: elle deneme (18 Aralık)

Testçi M-01 (Yusuf), iPhone (iOS 27.2.1), Expo Go, canlı API, uygulama `main` `7393b42`. Kaynak: #28
yorumu. Testçi senaryoları adım adım izlemedi; aşağıdaki sonuçlar denediklerinin senaryolarla sonradan
eşleştirilmesidir.

| Senaryo | Sonuç | Not |
|---|---|---|
| MT-US12-04 | geçti | — |
| MT-US12-05 | geçti | — |
| MT-US01-05 | geçti (kısmi) | Yalnızca 1. adım |
| MT-US01-06 | geçti (kısmi) | Yalnızca 1. ve 2. adım |

#### iPhone: dilekçe PDF'i, yerel API (23 Aralık)

Testçi M-01 (Yusuf), iPhone (iOS 27.2.1), Expo Go, **yerel API (canlı değil)**, PR #456 dalı. Bu bölümdeki iPhone ve
Android denemelerinin hepsi **#500 öncesi sürümde**, eski PDF ile yapıldı.

| Senaryo | Sonuç | Not |
|---|---|---|
| MT-US06-01 (mobil) | geçti (kısmi) | PR #456 öncesinde PDF inmiyordu (#452). PDF indi ve kaydedildi; Türkçe karakterler ve imza sayısı doğruydu. Uçak modunda ilk denemede düğme takılı kaldı; düzeltildi ve aynı gün yeniden denendi, uyarı çıktı. #456'nın son düzeltmesinden sonra bir kez daha sorunsuz indi |

**Android:** Aynı düğme Android'de hiçbir şey yapmıyordu (#493); PR #495 ile düzeltildi. PR #495'e göre düzeltmeden sonra
gerçek bir Android telefonda (Expo Go) paylaş/kaydet penceresi açıldı ve API'ye giden istek 200 döndü. Bu eski sürüm,
PR #495'ten sonra iPhone'da yeniden denenmedi. Bu deneme aşağıdaki sayılara dahil değildir.

#### Dilekçe PDF'inin son hâli (#499; PR #500, #504, #505; 24 Aralık)

Yukarıdaki denemelerden sonra PDF'in kimlere açık olduğu, içeriği ve açılışı değişti:

- **Kim alır:** dilekçeyi imzalayan herkes. Dilekçeyi açan kişi de önce imzalar; imzasını geri çeken artık alamaz.
- **İçerik:** tek sayfalık resmî dilekçe formu. Ders, türe uygun talep cümlesi, öğrencinin imza tarihi, adı ve e-postası
  dolu gelir; altbilgide güncel imza sayısı yazar. Fakülte, bölüm, sınıf, öğrenci numarası, dönem, gerekçe, telefon ve
  imza elle doldurulur. Dilekçenin uygulamadaki başlığı ve metni sayfada yer almaz.
- **Açılış:** "PDF görüntüle" PDF'i tarayıcıda açar, oradan indirilir. Android tarayıcısında ve mobil uygulamada
  HiveITU'nun kendi PDF sayfası (`/embed/petitions/pdf`) açılır; mobil uygulama bu sayfayı telefonun tarayıcısında açar.

Teslim edilen Requirements Specification v1.1'den farkı §8'dedir. Otomatik testler geçti (§3). PR #500 ve #505'e göre yeni
akış geliştirme sırasında bilgisayardaki tarayıcıda denendi.

**MT-US06-01, yeni PDF'le canlı web sonucu: geçti.** 24 Aralık 2026, yaklaşık 22.15 TSİ, testçi M-05 (Cenk), Mac'te Chrome,
canlı web, `regr1.demo` hesabı. Canlıdaki commit `a8ea008`: son başarılı deploy
([Deploy to Railway #273](https://github.com/AI-Victims/hiveitu/actions/runs/51648304401)) bu commit'i yayımladı; API ve web
için "yeni SHA" kontrolleri 22.02 TSİ'de geçti.

- MAT 103 kontenjan artırma dilekçesinde imzalamadan önce "PDF görüntüle" yoktu, imzaladıktan sonra çıktı.
- PDF tarayıcıda açıldı ve indirildi. Tek sayfa; ders, imza tarihi, ad ve e-posta dolu, diğer alanlar boş; Türkçe
  karakterler düzgün; altbilgide imza sayısı var.
- Deneme imzası sonra geri çekildi. Geri çektikten sonra düğmenin kaybolup kaybolmadığı (4. adım) bildirilmedi.

Gerçek telefonda, Expo Go ve canlı API ile (24 Aralık, `a8ea008`):

- **Android (M-03, Samsung S24 FE, Android 17): geçti.** PDF tarayıcıda açıldı ve indi; imza geri çekilince alınamadı.
- **iPhone (M-01, 22.19 TSİ): kısmi.** PDF Safari'de açıldı; ders, tarih, ad, e-posta ve imza sayısı doğruydu. "İndir"
  dosyayı doğrudan kaydetmedi, PDF'i Safari'nin görüntüleyicisinde açtı. İmzasız hesap ve imzayı geri çekme denenmedi.

#### iPhone: demo modunda check-in, canlı API (24 Aralık)

18.58 TSİ, iPhone, Expo Go, canlı API, **demo modu**, testçi M-05 (Cenk), canlıdaki commit `e8d56d3`. Kimya-Metalurji Fakültesi
seçilerek check-in yapıldı, "Yeni rozet!" ekranı çıktı ve rozet Rozetlerim'de göründü. **Geçti.**

Demo modunda konum okunmaz ve mesafe kontrol edilmez (ADR-0010 §4); bu deneme gerçek konumla check-in'i (FR-33)
doğrulamaz. MT-US13-05'in yalnızca 2. adımına karşılık gelir; senaryo koşusu olarak sayılmadı.

#### Elle koşu kapsamı (P1)

`manual-test-cases.md` §4'te ilgili platform sütunu ✓ olan P1 senaryoları; aynı senaryoyu iki kişi koştuysa bir kez
sayılmıştır. Tablo canlı ve yerel koşuları birlikte sayar: web'deki 14'ün 7'si canlı (M-05, 23 Aralık), 7'si yalnızca
yerelde (M-04); Android'deki 7'nin tamamı yereldedir; iOS'taki 2 canlı API iledir (18 Aralık). Embed görünüm kontrolü ve
360 px betik kontrolü sayılmadı.

| Platform | P1 toplam | Elle koşulan | Sonuç | Koşu kaydı olmayan |
|---|---|---|---|---|
| Web | 58 | 14 | 13 geçti, 1 kısmi | 44 |
| Android | 48 | 7 | 7 geçti | 41 |
| iOS | 48 | 2 | 2 kısmi | 46 |

Web'de elle koşulmayanların API düzeyindeki sonuçları için §4.2 ve §4.3'e bakılır. P2'den web'de 8 (MT-US03-08, 06-01,
11-02, 11-03, 11-04, 12-03, 12-04, 12-05), Android'de 6 (MT-US06-01, 11-02, 11-03, 11-04, 12-04, 12-05) senaryo geçti;
iPhone'da 2'si geçti (MT-US12-04, 12-05), 1'i kısmi (MT-US06-01: 23 Aralık'ta yerel API, #500 öncesi sürümde;
24 Aralık'ta yeni PDF'le canlı API).

Kampüs saha testinde (#38) check-in gerçek cihazda denendi (§6.2); senaryo koşusu olmadığı için yukarıdaki sayılara
dahil edilmedi.

Kullanılabilirlik testi (#49) tamamlandı; sonuçları §6.2'dedir ve yukarıdaki sayılara dahil değildir.

> **24 Aralık itibarıyla sonuç bildirilmedi:** Maestro akışları (#37). Akış dosyaları `main`'de (PR #454), henüz koşulmadı.

## 5. Manuel Senaryo Kapsamı ve Bekleyen (⏳) Senaryolar

**Kapsam:** `docs/qa/manual-test-cases.md` 87 senaryo içerir (§4 Senaryo Özeti'ndeki satır sayısı ve §5'teki
`#### MT-` başlık sayısı; `main` `c2262ba`). Hikâye → senaryo eşlemesi aynı dosyanın §3 bölümündedir.

**⏳ işareti** (`manual-test-cases.md` §1): Senaryo ya da senaryonun bir adımı, henüz `main`'de olmayan bir işe
(merge edilmemiş PR veya PR'ı olmayan issue) bağlıdır. Bağlı iş regresyondan önce merge edilmezse senaryo (ya da
o adım) kayıtta "çalıştırılamaz (merge edilmedi)" olarak işaretlenir ve çıkış kriterine sayılmaz.

### 14 Aralık durumu

Aşağıdaki tablo, `manual-test-cases.md` dosyasındaki (`main` `c2262ba`) tüm ⏳ işaretlerini senaryo bazında
listeler. "Bağlı işin durumu" sütunu 2026-12-14 tarihinde GitHub'dan okunmuştur. Eskimiş işaretler #240 (PR #245)
ile kaldırıldı; bu senaryoların API adımları ve beklenen yanıtları `manual-test-cases.md` §8'e `main`'deki uçlardan
yazıldı.

| Senaryo | Başlık | Öncelik | ⏳ kapsamı | Bağlı iş | Bağlı işin durumu (2026-12-14) |
|---|---|---|---|---|---|
| MT-US05-02 | AI taslağı düzenlenerek yayımlanır | P1 | Senaryonun tamamı | #154 | Kapandı: PR #209 merge edildi (2026-12-14). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `POST /petitions/draft` → 200 `{title, body}` |
| MT-US05-04 | Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır | P1 | Eşik ekranı / ucu (ön koşul) | #34 | Kapandı: eşik ucu PR #177 ile merge edildi (`f77922c`, 2026-12-12). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `GET`/`PUT /admin/petition-threshold` |
| MT-US05-05 | Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz | P1 | Eşik ön koşulu | #34 | Kapandı (PR #177). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `PUT /admin/petition-threshold` |
| MT-US08-03 | Doküman değiştirilince eski cevaplar kullanılmaz ve işaretlenir | P1 | 2. adım (soru listesi); 3. adım (saklanan cevap) | #42; PR #147 | 14 Aralık'ta #42 açıktı (2. adım bekliyordu); PR #230 aynı gün merge edildi. PR #147 merge edildi (`c283147`, 2026-12-12); 3. adımın işareti #240'ta kaldırıldı (PR #245): yeni sürümde yeni `qa_id`, `qcache hit` yok |
| MT-US09-01 | Dokümana sorulan soru sayfa referanslı cevap alır | P1 | Soru listesine ekleme | #42 | #42 açık; PR #230 (14 Aralık'ta merge edildi) |
| MT-US09-02 | Dokümanda olmayan soru "kapsanmıyor" cevabı alır | P1 | 2. adım (saklanan cevap) | PR #147 | Merge edildi (`c283147`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: aynı `qa_id`, logda `qcache hit kind=exact` |
| MT-US09-03 | Aynı soru tekrar sorulunca saklanan cevap anında döner | P1 | Senaryonun tamamı | PR #147 | Merge edildi (`c283147`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: aynı `qa_id`, yeni `AI kullanımı` satırı yok |
| MT-US10-01 | Başkasının sorusu listede görünür; tekrar sorulan soru yukarı çıkar | P1 | Senaryonun tamamı | #42 | #42 açık; PR #230 (14 Aralık'ta merge edildi) |
| MT-US10-02 | Bildirilen cevap moderatörce kaldırılınca aynı soru yeni cevap alır | P1 | "Kaldırıldı" görünümü (soru listesi) | #42 | #42 açık; PR #230 (14 Aralık'ta merge edildi) |
| MT-US11-01 | Kapasitesi dolan ilana katılım reddedilir; ayrılan kişinin yeri açılır | P1 | Senaryonun tamamı | #23 | Açık; PR yok |
| MT-US13-01 | Yarıçap içinde check-in yapılır | P1 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US13-02 | Yarıçap dışında check-in reddedilir ve mesafe gösterilir | P1 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US13-03 | Konum izni yokken izin istenir; konum yalnızca check-in anında okunur | P1 | Senaryonun tamamı (API karşılığı yok) | #30 | Açık; PR yok |
| MT-US13-05 | Demo modu yalnızca demo hesabında açılır ve seçilen lokasyonla check-in yapar | P2 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US14-02 | FR-36'daki her olay doğru kişiye tek bildirim oluşturur | P2 | f olayı (ilan) | #23 | Açık; PR yok |
| MT-US15-01 | Ders özellikleri uygulamada aynı hesap ve verilerle açılır | P1 | Senaryonun tamamı | #12 | Açık; PR yok (mobil iskelet #6, PR #199 o tarihte merge edilmemişti) |
| MT-US15-02 | Bağlantı yokken ders özelliği yeniden denemeyi önerir | P1 | Senaryonun tamamı | #12 | Açık; PR yok (mobil iskelet #6, PR #199 o tarihte merge edilmemişti) |
| MT-US16-02 | Bildirilen ilan yalnızca admin kuyruğuna düşer | P1 | Senaryonun tamamı | #23 | Açık; PR yok |
| MT-US16-04 | Otomatik kontrol uygunsuz yorumu işaretler; yorum görünür kalır | P1 | Senaryonun tamamı | #34 | Kapandı: PR #202 (`07d7534`) ve #222 (`128fe87`) merge edildi. İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: kuyrukta `report_count: 0`, `ai_score` ≥ eşik |
| MT-US17-01 | Ders listesi CSV'si yüklenir; hatalı satırlar nedenleriyle listelenir | P1 | Senaryonun tamamı | #34 | Kapandı: CSV ucu PR #177 ile merge edildi (`f77922c`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `POST /admin/courses/import` → 200, `skipped_rows` |
| MT-US17-02 | Sütunları yanlış CSV tamamen reddedilir | P1 | Senaryonun tamamı | #34 | Kapandı (PR #177). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: 422 `CSV_INVALID`, `details.expected_columns` |

**14 Aralık özeti:** `c2262ba`'da 21 senaryoda ⏳ işareti vardı (19 P1, 2 P2). #240 (PR #245) sonrası 13 senaryoda
kalır (11 P1, 2 P2).

- **İşareti kaldırıldı, çalıştırılabilir:** 8 senaryo ve bir adım (MT-US05-02, MT-US05-04, MT-US05-05, MT-US09-02, MT-US09-03,
  MT-US16-04, MT-US17-01, MT-US17-02 ve MT-US08-03'ün 3. adımı). Bağlı işler (#154, #34, PR #147) `main`'de; işaretler
  #240 (PR #245) ile kaldırıldı ve §8'e API adımları eklendi. Ekran olmadığı için regresyonda API düzeyinde
  çalıştırılırlar (`manual-test-cases.md` §1).
- **14 Aralık'ta bekleyen işler:** #42 (4 senaryo), #23 (PR yok: 3 senaryo), #30 (PR yok: 4 senaryo),
  #12 (PR yok: 2 senaryo).

### Güncel durum (24 Aralık)

`manual-test-cases.md` dosyasında **10 senaryonun başlığında** ⏳ işareti var; ayrıca **4 senaryoda** (MT-US08-03,
MT-US09-01, MT-US10-02, MT-US14-02) adım düzeyinde işaret duruyor. 10 başlık: #30 (MT-US13-01, 02, 03, 05), #12
(MT-US15-01, 02), #218 (MT-US12-07, 08), #31 (MT-US14-03, 04). #218 ve #31'e bağlı işaretler 14 Aralık'tan sonra
eklendi (PR #253). Bağlı dört issue'nun hepsi kapalı; bu işaretler dosyada henüz güncellenmedi. Bu 10 senaryodan
MT-US13-01, 02 ve 05'in API adımları regresyonda koşuldu; diğer 7'si (MT-US13-03, 15-01, 15-02, 12-07, 12-08, 14-03,
14-04) regresyon betiğinde yoktu (`regression.md` §1) ve koşu kaydı yoktur.

Başlık işareti kaldırılanlar: MT-US10-01, MT-US11-01 ve MT-US16-02 (23 Aralık canlı web turu, M-05); MT-US11-02, 03
ve 04 (23 Aralık'ta M-04 tarafından yerel ortamda web ve Android'de koşuldu ve geçti; canlıda koşulmadı) (§4.4).

## 6. Diğer Testler (AI Kalitesi, Performans ve Güvenlik, Kullanılabilirlik, Saha)

### 6.1 AI kalitesi değerlendirmesi (#36)

Ölçüm modeli Claude Haiku 5.5. Moderasyon ve dilekçe 15 Aralık 2026'da, asistan 16 Aralık 2026'da ölçüldü. Kaynaklar:
`docs/evaluations/README.md` "Sonuçlar" (PR #302), ADR-0006 Implementation notes (d) ve ADR-0013 madde 15 (PR #303).
Set boyutları: asistan 54 soru (37 kapsam içi, 10 kapsam dışı, 7 benzer), moderasyon 120 içerik (45 uygunsuz,
75 uygun), dilekçe 11 girdi.

| Ölçüm | Hedef | Sonuç | Not |
|---|---|---|---|
| NFR-04: süre | %95'i sınır içinde (yeni 10 sn, kayıtlı 1 sn) | 16 Aralık: yeni 47/47 (en uzun 9,51 sn), kayıtlı 47/47 (en uzun 0,02 sn). Prompt v2 (#360, r2): yeni 46/47 (%97,9); sınırı aşan tek soru asst-001 (10,43 sn); medyan 1,88 sn. Karşılandı | Yerelde, tek koşuda ölçüldü. Süre yalnızca `documents.ask` çağrısının süresidir, sunucuda ölçülmedi |
| NFR-05: cevap ve sayfa | En az %80 | 33/37 (%89,2); kapsam dışında "dokümanda yok" 10/10; karşılandı | Aynı set aramanın iyileştirilmesinde de kullanıldı, sonuç iyimser olabilir |
| NFR-06: moderasyon | TPR ≥ %80, FPR ≤ %10 | Eşik 0.5'te TPR %100 (45/45), FPR %1,3 (1/75); karşılandı, eşik 0.5 korundu | Set uydurma ve bilerek ılımlı (ADR-0013 madde 15) |
| NFR-13: yanlış yeniden kullanım | En fazla %5 | Eşik 0.90'da 16 Aralık'ta 2 yeniden kullanım, 0 yanlış; 21 Aralık ön denemesinde (#305, PR #402) 9 yeniden kullanım, 1 yanlış; birlikte 1/11 (%9,1); eşik 0.90 korundu | Hedef ne kanıtlandı ne çürütüldü: 1/11 için tek taraflı %95 üst sınır %36,4. Ön denemede tek puanlayıcı (`docs/evaluations/results/2026-12-21-pilot/pilot_report.md`; ADR-0006 (d)) |
| Dilekçe rubriği (1–3) | Sayısal hedef yok | 11 taslak: resmî dil 3,00, birinci çoğul 3,00, yalnızca verilen bilgi 2,00, hitap ve kapanış 3,00, uzunluk 2,91, talebin netliği 2,45 | — |

Asistan puanlarını Hamza ve Yusuf birbirinden bağımsız verdi. Puanlayıcı uyuşması 106 hücrenin 101'inde (%95,3,
Cohen's kappa 0,84); 5 farklı hücre ikisinin ortak kararıyla çözüldü. Moderasyon etiketlerini Hamza ve Furkan
verdi.

#### #358 slayt asistanı (Haiku 5.5, yerel koşular, PR #360)

Soru komutları (`[slayt N]`, `[basit]`, `[ai]`, `[yeni]`) ve prompt v2 yerelde, Claude Haiku 5.5 ile ölçüldü.
Kaynak: [PR #360](https://github.com/AI-Victims/hiveitu/pull/360) açıklaması. Sonuç dosyaları repo dışındadır. 46/47: r2 sonuç dosyasından, Hamza doğruladı (dosya repo dışında).
Koşular: r2 19 Aralık, `6d44da3` (rebase sonrası `3ff21fa`, kod aynı); r5 20 Aralık, `ce051da`.
Puanlayıcıların toplam hücre farkı (14) #358 kapanış notundandır; 4 ve 10 ayrımının ve PDF parçalarının madde
ortasından bölünmesinin (asst-006, a03) kaynağı puanlama notlarıdır (repo dışında).

**54 soru (#36 seti, r2)**

| Ölçüm | Sonuç | Not |
|---|---|---|
| Doğru cevap | 33/37 (%89,2) | NFR-05 (en az %80) karşılandı |
| Doğru sayfa | 37/37 | — |
| Kapsam dışı ("dokümanda yok") | 10/10 | — |
| Puanlanan benzer soru çifti | 21; kayıtlı cevap 9'unda yeni soruyu karşılıyor | — |

Puanlayıcılar Hamza ve Yusuf; 4 hücrede farklıydılar, hepsi birlikte karara bağlandı.

**Soru komutları (r5, 31 istek)**

| Ölçüm | Sonuç |
|---|---|
| Asıl cevap slayta sadık | 27/27 |
| `[basit]`: yeni bilgi eklemiyor | 8/8 |
| `[ai]` bölümü: doğru | 16/16 |
| `[ai]` bölümü: konuyla ilgili | 16/16 |
| `[ai]` bölümü: slaytla çelişmiyor | 16/16 |
| `[ai]` bölümü: başlık | 16/16 |
| `[ai]` bölümü: slaytı temel alıyor | 16/16 |
| `[ai]` bölümü: soruyu doğrudan cevaplıyor | 12/13 |

Puanlayıcılar 10 hücrede farklıydı, hepsi karara bağlandı.

**Sınırlamalar**

- a03'te `[ai]` bölümü kapsam dışı listesini vermedi, "kesin söyleyemem" dedi (`[ai]` bölümü: soruyu doğrudan
  cevaplıyor 12/13).
- PDF parçaları bazen madde ortasından bölünüyor (asst-006, a03).

> **Bulgu (önem: orta):** `[ai]` istekleri 10 sn'yi aşabiliyor (r5'te 11,06 sn); değerlendirme setinde
> olmadıkları için (11,06 sn'lik istek 47 sorunun içinde değil) NFR-04 sonucunu değiştirmiyor. Ölçüm yerel. 21 Aralık prod koşusunda (§4.3) komutsuz bir soru
> 3,7 sn'de cevaplandı (MT-US09-01; 17 Aralık'ta 46,7 sn), saklanan cevap 0,10 sn'de döndü (MT-US09-03); süreler
> istemci tarafında, internet üzerinden ölçüldü. 24 Aralık'ta canlıda 5 `[ai]` isteği ölçüldü (`e8d56d3`; tarayıcının
> istek süresi, ağ dahil): dördü 5,22–8,69 sn, biri 11,45 sn. **Bilinen sınırlama** olarak kalıyor.

### 6.2 Performans, güvenlik, kullanılabilirlik ve saha

> Yük testi ve güvenlik kontrolleri (WBS-14.4, #37) aşağıda yerel koşu olarak, kampüs saha testi (#38) canlı API ile
> var. **NFR-03 canlıda doğrulanmadı.** Kullanılabilirlik testi (#49) 24 Aralık'ta 3 öğrenciyle tamamlandı.

#### Kullanılabilirlik testi (#49, WBS-14.7)

Kolaylaştırıcı M-03 (Hamza), 24 Aralık, proje ekibinin dışından 3 öğrenci (P1–P3). Samsung S24 FE, Android 17: check-in ve
ilan mobil uygulamada (Expo Go), dilekçe telefonun tarayıcısındaki web sitesinde. Saat, süre ve uygulama sürümü
kaydedilmedi. Kaynak: `docs/qa/usability-test.md` (PR #494).

| Görev | P1 | P2 | P3 | En fazla 3 adım (NFR-07) |
|---|---|---|---|---|
| Check-in | **9** (ipucuyla) | 2 | 2 | 2/3 |
| İlana katılma | 3 | 3 | 2 | 3/3 |
| Dilekçe imzalama | 1 (sayfayı bulması ayrıca 4 adım) | 3 | 1 | 3/3 |

Üç katılımcı da bütün görevleri tamamladı. **NFR-07:** ilan ve dilekçe üç katılımcıda da 3 adımı aşmadı. Check-in'in en
kısa yolu 2 adımdır, ama bir katılımcı doğru lokasyonu ararken 9 adım attı; hedef check-in'de üç katılımcının ikisinde
tutturuldu.

**Bulgular** (öncelikler kullanılabilirlik önceliğidir, hata önem derecesi değildir):

- **Yüksek:** check-in yapılacak doğru lokasyonu bulmak zor olabiliyor (1/3 katılımcı). #501, sürüm sonrası.
- **Orta:** Dilekçeler sayfasını bulmak zor olabiliyor (1/3 katılımcı). #502, sürüm sonrası.
- **Orta:** mobil "Hızlı geçiş" menüsünde Dilekçeler ve Topluluklar yoktu (#491); PR #497 ile düzeltildi (§7).

**Sınırlamalar:** 3 katılımcı, tek gün, tek telefon; başlangıç ekranları farklıydı. İlana katılma web'de, dilekçe imzalama
mobil uygulamada katılımcılarla denenmedi; bilgisayarda ve iPhone'da denenmedi.

#### Kampüs saha testi (#38, WBS-9.4)

Testçi M-03 (Hamza), 24 Aralık, 14.24–15.47 TSİ, İTÜ Ayazağa. Samsung S24 FE, Android 17, Expo Go, mobil veri, canlı
API; commit kaydedilmedi. Kaynak: `docs/qa/campus-field-test.md` (PR #486).

Lokasyonlar: Merkezi Derslik A, Merkezi Derslik B, Bilgisayar ve Bilişim, Elektrik-Elektronik, Kimya-Metalurji; ayrıca
Gölet Yurtları'ndan ve bina aralarından uzaktan denemeler yapıldı.

| Ölçüm | Sonuç |
|---|---|
| Sonucu kayıtlı deneme | 23 |
| Kabul | 12 (5 yeni check-in, 7 aynı gün tekrar) |
| Ret | 11; hepsi yarıçap dışında, doğru ret |
| Sayıma dahil olmayan beklenmedik ret | Merkezi Derslik B kapısında yaklaşık 3–4, sonra kabul (§7, SAHA-1) |

**Spec'teki ölçüte göre durum**

- **FR-33** (yarıçap içinde check-in başarılı, dışında reddedilir): yarıçap dışı retler doğruydu. Merkezi Derslik B
  kapısındaki beklenmedik retlerin nedeni ve mesafesi bilinmediği için ölçütün **tam karşılandığı söylenemez**.
- **NFR-07** (check-in en fazla 3 adım; adım sayımı ve kullanılabilirlik testiyle doğrulanır): saha testinde adım
  sayılmadı; ölçüm kullanılabilirlik testindedir (yukarıda): check-in'de 2/3.

**Yapılmadı ve sınırlamalar:** Merkezi Derslik B'nin içinde ölçüm yapılamadı; kullanıcı geri bildirim turu yapılmadı.
Tek Android telefon, tek kişi, tek gün; iOS'ta denenmedi; 23 lokasyonun 5'i denendi; yarıçapın hemen dışındaki
mesafeler denenmedi (en küçük ret mesafesi 110 m, yarıçap 80 m).

#### Yük testi (#37, WBS-14.3)

**Yöntem.** `docs/qa/test-rounds/load_test.py` (httpx + asyncio; yeni bağımlılık yok). Her sanal kullanıcı bekleme
olmadan şu istekleri sırayla döner: `GET /health`, katalog listesi, katalog araması, ders ayrıntısı, dilekçe
listesi ve `POST /auth/login`. Bekleme olmaması gerçek kullanıcıdan daha sert bir yüktür. Kademeler: 10, 25 ve 50
eşzamanlı sanal kullanıcı, her biri 60 sn. Sanal kullanıcılar 4 öğrenci hesabını paylaşır. Her kademeden önce API
yeniden başlatıldı (giriş istek sınırı sayaçları sıfırlansın). Gecikme yalnızca 2xx yanıtlardan hesaplanır;
429 ve hatalar ayrıca sayılır. Hedef NFR-03: liste ve ayrıntı verisinin %95'i 500 ms içinde, 50 eşzamanlı kullanıcıyla.

**Ortam (yerel).** Apple M3, 8 çekirdek, Docker Desktop (8 CPU, 3,8 GB). API: tek `uvicorn` süreci (`--workers`
yok), MySQL 8.4, boş ve ayrı `hiveitu_load` veritabanı, `LLM_PRIMARY_PROVIDER=fake`. Yük üreticisi aynı makinede
çalıştı. Veri: 300 ders (600 şube), 40 dilekçe, 4 öğrenci hesabı. Sonuç: `docs/qa/test-rounds/load_local_2026-12-21.json`.

**Sonuçlar (50 eşzamanlı kullanıcı, 60 sn).** Hata oranı bütün kademelerde ve bütün senaryolarda %0 (5xx yok).

| Senaryo | İstek | p50 (ms) | p95 (ms) | p99 (ms) | NFR-03 (p95 ≤ 500 ms) |
|---|---|---|---|---|---|
| Katalog listesi | 3530 | 174,9 | 405,3 | 540,2 | Bu koşuda eşik altında; canlıda doğrulanmadı |
| Katalog araması | 3528 | 173,4 | 400,4 | 568,9 | Bu koşuda eşik altında; canlıda doğrulanmadı |
| Ders ayrıntısı | 3525 | 166,2 | 390,0 | 561,5 | Bu koşuda eşik altında; canlıda doğrulanmadı |
| Dilekçe listesi | 3521 | 176,3 | 400,0 | 590,7 | Bu koşuda eşik altında; canlıda doğrulanmadı |
| `GET /health` | 3524 | 24,9 | 46,6 | 143,8 | — (sayfa değil) |
| `POST /auth/login` | 3517 (50 başarılı, 3467 429) | 458,8 | 744,2 | 978,3 | — (yalnızca ilk 50 istek ölçülür) |

Kademelere göre liste ve ayrıntı uçlarının p95 değeri (ms): 10 kullanıcıda 51–59, 25 kullanıcıda 147–161, 50
kullanıcıda 390–405. Toplam hız her kademede yaklaşık 350–370 istek/sn; kullanıcı sayısı arttıkça gecikme artıyor,
verim artmıyor (tek süreç doygun). 50 kullanıcıda bu koşudaki p95 değerleri eşiğin yaklaşık %80'inde.

**İkinci yerel ölçüm (NFR-03).** M-01 (Yusuf), 21 Aralık, #395 yorumu: Mac M3, 50 kullanıcı, 25 sn, tek koşu, boş
veritabanı, hata %0. p95 (ms): ders ayrıntısı 1270, dilekçe listesi 1272, katalog araması 1230, katalog listesi
1352. Dört uçta da 500 ms eşiğinin **üstündedir**; yukarıdaki koşuda aynı uçlar 390–405 ms'dir (yaklaşık üçte biri).
Bilinen kurulum farkları: süre 25 sn (yukarıda kademe başına 60 sn) ve #395 yorumuna göre API Docker dışında
çalıştı. Farkın nedeni incelenmedi; iki yerel ölçüm NFR-03 için sonuç vermez. **NFR-03 canlıda doğrulanmadı.**

**Giriş ucu.** IP başına 5 dakikada 50 giriş sınırı (`limits.py`) yük altında da çalıştı: her kademede ilk 50 giriş
başarılı, kalanı 429 döndü. Bu yüzden giriş gecikmesi yalnızca bu 50 istek için ölçülebildi; giriş için NFR hedefi
yoktur (NFR-03 liste ve ayrıntı sayfalarını kapsar).

**Sınırlamalar.**
- Yerel ve tek makine: yük üreticisi ve API aynı CPU'yu paylaştı. Railway Hobby planında ölçülmedi; NFR-03'ün
  doğrulama yöntemi "dağıtılmış sistemde yük testi"dir (`RequirementsSpec.md`). Bu sonuç ön ölçümdür, Railway'de
  yeniden koşulmalıdır (prod'a yük bu çalışmada gönderilmedi).
- Veri küçük (300 ders, 40 dilekçe). Gerçek katalog ve dilekçe sayısı büyükse sorgu süreleri artabilir.
- 4 hesap paylaşıldı; tüm kullanıcıların token'ı farklı olsa da sunucudaki iş aynıdır.
- Yalnızca okuma ağırlıklı uçlar ölçüldü; yazma uçları (dilekçe imzası, ilan katılımı, check-in) ve AI asistanı
  (sahte sağlayıcıyla anlamsız olur) kapsam dışı.
- Kapalı döngü ve bekleme yok: gerçek kullanıcı davranışına göre kötümser.

#### Güvenlik testi (#37, WBS-14.4)

**Yöntem.** `docs/qa/test-rounds/security_check.py`; uçlar `contracts/openapi.json`'dan otomatik listelenir (109
uç: 102 korumalı, 7 herkese açık). Ortam yük testiyle aynıdır (yerel, boş `hiveitu_load`, sahte LLM). Sonuç:
`docs/qa/test-rounds/security_local_2026-12-21.json`. Kontroller OWASP API Güvenliği ve ASVS odaklıdır ve NFR-01,
NFR-02 ile ilgilidir.

| Kontrol | Kapsam | Sonuç |
|---|---|---|
| a. Token'sız erişim | 102 korumalı uç (gövde ve yol parametreleri sahte) | 102/102 → 401 |
| b. Rol atlama | Öğrenci rolüyle bütün `admin` ve `moderation` uçları (21 uç; `/reports` öğrenci ucu olduğu için dışarıda) | 21/21 → 403 |
| c. IDOR ve yetki | Başkasının ilanını değiştirme ve iptal; üyesi olmadığı özel çalışma grubunu okuma, yazma, üye çıkarma, sahiplik alma (topluluk üyesi ama grup üyesi değil); duyuru ve kendini moderatör yapma; başkasının bildirimi; yönetici kaynağı | 14/14 → 403/404; ilan değişmedi, özel grup mesajı sızmadı |
| d. JWT | Rastgele metin, boş, imzası bozuk, `alg=none`, yanlış anahtar, süresi dolmuş, var olmayan oturum ve kullanıcı, `typ=refresh`, refresh token'ı access yerine, yanlış şema, çıkıştan sonra eski token ve refresh token. Kontrol: doğru imzalı geçerli token 200 | 14/14 → 401 |
| e. Giriş istek sınırı | Aynı e-postaya yanlış şifre; tek IP'den farklı e-postalar | 11. denemede 429 (`Retry-After: 899`); tek IP'de 26. denemede 429 (testin önceki girişleriyle birlikte 50 sınırı) |
| f. SQL injection ve XSS | Bütün GET uçlarının string sorgu parametreleri × 9 yük (297 deneme); giriş alanları; konu, dilekçe ve ilan metin alanları | 28/28 kontrol: 5xx yok, sızıntı yok, ham yansıma yok; `' OR '1'='1` araması tüm dersleri döndürmedi; metinler aynen saklandı (parametreli sorgu) |
| g. CORS | `https://evil.example`, `null`, `http://localhost:5173.evil.example` (preflight ve GET); izinli origin kontrolü | İzinsiz origin'e `Access-Control-Allow-Origin` yok; izinli origin çalışıyor |
| h. Hata sızıntısı | Bozuk JSON, yanlış tür, devasa sayı, NUL bayt, 5000 karakterli arama, olmayan uç, yanlış yöntem, geçersiz UTF-8, 5000 derinlikte JSON | 14/14: 5xx yok, stack trace ve iç yol yok |

Toplam: **200/200 kontrol geçti, 0 bulgu.**

**Notlar (bulgu değil).**
- XSS yükleri API'de temizlenmeden saklanır ve JSON olarak olduğu gibi döner (`application/json`). Çıktı kaçışı
  istemcide: `apps/web/src` altında `dangerouslySetInnerHTML`/`innerHTML` kullanılmıyor; mobil WebView yalnızca
  sabit bir şema betiği enjekte ediyor (`injectedJavaScriptBeforeContentLoaded`).
- Yerel koşuda yanıtlarda `server: uvicorn` başlığı vardı; `X-Content-Type-Options`, `X-Frame-Options` ve HSTS
  başlıkları yoktu. 21 Aralık prod kontrolünde de başlıklar yoktu ve `/docs` 200 döndü. #399 / PR #401 ile düzeltildi;
  22 Aralık'ta prod'da doğrulandı (aşağıdaki bilgi notu).
- Yerel API'nin JWT anahtarı 18 bayttı (yerel `.env`). Prod'da yapılandırma en az 32 bayt ister; prod değeri bu
  çalışmada okunmadı.

**Sınırlamalar.**
- Yerel koşu, Railway'de çalıştırılmadı. Prod'da `env=prod`, gerçek AI sağlayıcısı ve e-posta ayarları farklıdır;
  CORS listesi (`CORS_ORIGINS`) prod'da ayrıca doğrulanmalıdır; `/docs` kapalılığı ve güvenlik başlıkları (#399)
  prod'da 22 Aralık'ta ayrıca kontrol edildi (aşağıdaki bilgi notu).
- PR #500 ile eklenen iki PDF ucu (`POST /petitions/{id}/pdf-link` ve girişsiz `GET /petitions/pdf/{token}`; adres 5
  dakika geçerli) 21 Aralık'taki bu kontrolde yoktu; yalnızca otomatik backend testleriyle sınandı.
- Otomatik kontroldür, sızma testi değildir. Yarış durumları, dosya yükleme (PDF, CSV) içerikleri, iş mantığı
  atlatmaları, e-posta doğrulama akışı ve istek sınırının çok replikalı çalışması kapsam dışıdır (sayaçlar
  bellekte, tek süreç; ADR-0012).
- IDOR kontrolleri ilan, çalışma grubu, topluluk ve bildirim kaynaklarını kapsar; etkinlik ve slayt belgesi
  kaynakları (kulüp temsilcisi ve ders yükleme gerektirir) bu koşuda sınanmadı.
- Her kontrol ilgili uçlara tek bir yetki bağlamı ve tek veri kümesiyle uygulandı.

**Bilgi notu (güvenlik, #37 → #399):** Bulgu: 21 Aralık prod kontrolünde `/docs` 200 döndü ve güvenlik başlıkları yoktu. #399 / PR #401 ile düzeltildi: prod'da `/docs`, `/redoc`, `/openapi.json` kapatılır (404); her yanıta `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, prod'da ayrıca HSTS eklenir; uvicorn `--no-server-header` ile başlar. Testlerle doğrulandı. Prod kontrolü (22 Aralık 2026, `/health` commit `b602a4a`, PR #401 merge commit'i): `/docs` 404; `GET /api/v1/health` yanıtında `strict-transport-security: max-age=31536000; includeSubDomains`, `x-content-type-options: nosniff`, `x-frame-options: DENY` var; `server: railway-hikari` (uvicorn değil). `/redoc`, `/openapi.json` ve `Referrer-Policy` prod'da ayrıca kontrol edilmedi.

## 7. Bulunan Hatalar

Durumlar 24 Aralık 2026'da GitHub'dan okunmuştur. Hata issue'larında önem derecesi etiketi **yoktur**; bu yüzden
aşağıdaki bütün dereceler test stratejisi §12 tanımlarına göre **öneridir**, #50 triyajında kesinleşir. Tur 1'de
(7 Aralık, 65/65) hata bulunmadı (PR #99, #48). "Kapandı" issue'nun kapandığını gösterir; B1, B2, #399, #452 (§4.4, iPhone), #491, #492 ve #493 dışındakiler için
bu raporda ayrı bir yeniden test kaydı yoktur.

### Regresyon ve değerlendirme bulguları

| # | Bulgu | Önem (öneri) | Durum | Kaynak |
|---|---|---|---|---|
| B1 | Uygulamanın INFO logları yazılmıyordu; MT-US08-03, MT-US09-02 ve MT-US09-03'ün log kontrolleri yerel provada kaldı | Orta | Düzeltildi (#252, PR #257, 15 Aralık). Log satırları Railway'de 17 ve 21 Aralık koşularında görüldü | `regression.md` §6; §4.3 |
| B2 | MT-US09-03: saklanan cevap Railway'de 1,09 sn (hedef ≤ 1 sn), süre istemci tarafında | Düşük | Kabul edildi, issue açılmadı. 21 Aralık'ta 0,10 sn ile geçti | `regression.md` §6; §4.3 |
| AI-10s | `[ai]` komutlu istekler 10 sn'yi aşabiliyor (yerel r5'te 11,06 sn); 24 Aralık'ta canlıda 5 istekten dördü 5,22–8,69 sn, biri 11,45 sn (NFR-04) | Orta | **Açık**, bilinen sınırlama; ayrı issue'su yok | §6.1 |
| SAHA-1 | Merkezi Derslik B kapısında check-in yaklaşık 3–4 kez reddedildi, sonraki denemede kabul edildi. Mesafe kaydedilmedi. Olası neden konumun geç güncellenmesi; **doğrulanmadı** | Orta | **Açık** (#489) | §6.2; PR #486 |

### Issue olarak açılan hatalar

| Issue | Hata | Önem (öneri) | Durum |
|---|---|---|---|
| #261 | Slayt araması aralıklı olarak `SLIDES_INDEX_UNAVAILABLE` veriyor; nedeni bilinmiyor. Yalnızca yerel koşularda görüldü | Orta | **Açık** |
| #445 | Test betiği (`regresyon_api.py`): yeni hesaplarla hazırlıkta `409 CLUB_ROLE_MANAGED` | Düşük | **Açık** |
| #489 | Merkezi Derslik B kapısında check-in ilk denemelerde reddedildi (SAHA-1); neden **doğrulanmadı** | Orta | **Açık** |
| #490 | Web: `/notifications` ve `/profile` 360 px'te boşluksuz çok uzun kelimede yana kayıyor (NFR-08) | Düşük | **Açık** |
| #493 | Android: Dersler sekmesinde "PDF indir" hiçbir şey yapmıyor (FR-16) | Orta | Kapandı (PR #495, 24 Aralık); gerçek Android telefonda paylaş/kaydet penceresi açıldı (#500 öncesi sürümde; bu akış sonra değişti, §4.4) |
| #492 | Mobil: ilan formunda tarih seçici uygulama temasına uymuyor ve klavyenin arkasında kalıyor | Orta | Kapandı (PR #496, 24 Aralık); iPhone simülatöründe denendi; Android'de canlıda geçti (M-03, Samsung S24 FE, 24 Aralık): ilan formunda tarih seçici ve klavye düzgün |
| #491 | Mobil: hızlı geçiş menüsünde Dilekçeler ve Topluluklar yok | Düşük | Kapandı (PR #497, 24 Aralık); iPhone simülatöründe denendi (Topluluklar'ın açılışı yalnızca otomatik testle); Android'de canlıda geçti (M-03, Samsung S24 FE, 24 Aralık): menüde Topluluklar ve Dilekçeler var |
| #452 | Mobil: Dersler sekmesinde dilekçe PDF'i inmiyor (FR-16) | Orta | Kapandı (PR #456); iPhone'da indi (#500 öncesi sürümde; bu akış sonra değişti, §4.4). Android'deki ayrı hata #493'tür |
| #399 | Prod'da `/docs` açıktı, güvenlik başlıkları yoktu (#37 bulgusu) | Orta | Kapandı (PR #401); 22 Aralık'ta prod'da doğrulandı (§6.2) |
| #426 | Web: oturum açıkken giriş sayfası yeniden giriş formu gösteriyor | Orta | Kapandı (22 Aralık) |
| #418 | Mobil `app.test.tsx` CI'da ara sıra zaman aşımına uğruyor (test hatası) | Düşük | Kapandı (22 Aralık) |
| #410 | Web Dersler sayfası 360 px'te yatay taşıyor (NFR-08) | Orta | Kapandı (21 Aralık) |
| #392 | Mobil Keşfet: etkinlik listesi kesiliyor, harita koyu moda uymuyor | Orta | Kapandı (21 Aralık) |
| #346 | Mobil ilanlar: kaldırılmış ilandan ayrılma ve tarih üst sınırı | Orta | Kapandı (18 Aralık) |
| #301 | Ad aramasında "i" yazınca "ı" içeren adlar bulunmuyor | Orta | Kapandı (17 Aralık) |
| #274 | AI'ın işaretlediği eski sürüm metni, düzenlemeden sonra kayboluyor | Orta | Kapandı (17 Aralık) |
| #270 | Çok uzak saat dilimli tarih 422 yerine 500 veriyor | Orta | Kapandı (17 Aralık) |
| #252 | INFO logları yazılmıyor (B1) | Orta | Kapandı (15 Aralık) |
| #167 | `verify.py --db` hedef veritabanı `_test` değilken de Alembic çalıştırıyor (geliştirme aracı) | Orta | Kapandı (12 Aralık) |
| #161 | OpenAPI'de 422 yanıtı gerçek hata zarfıyla tanımlı değil | Orta | Kapandı (12 Aralık) |
| #103 | Railway deploy ayarları (`preDeployCommand`, `healthcheckPath`) uygulanmıyor | Orta | Kapandı (9 Aralık) |
| #75 | API temeli inceleme bulguları (test DB koruması, cursor doğrulaması, 500'de CORS, Türkçe mesajlar) | Orta | Kapandı (5 Aralık) |
| #59 | `ai_usage_report.py --import-ccusage` 0 oturum buluyor (geliştirme aracı) | Düşük | Kapandı (14 Aralık) |

§4.4'te bildirilen elle koşularda kaydedilen hata #452'dir. Uçak modundaki takılma PR #456 birleşmeden önce düzeltildiği için ayrı issue açılmadı. Kampüs saha testinin bulgusu yukarıdaki SAHA-1'dir (#489). #490, 24 Aralık'taki yerel 360 px betik kontrolünde bulundu (§4.4). #491 ve #492 aynı gün iPhone simülatöründe, #493 Android telefonda yapılan yerel denemelerde bulundu. Kullanılabilirlik testinin (#49) bulguları §6.2'dedir; check-in lokasyonunu (#501) ve Dilekçeler sayfasını (#502) bulma zorluğu sürüm sonrasına bırakıldı. Maestro (#37) için 24 Aralık itibarıyla sonuç bildirilmedi.

## 8. İzlenebilirlik: FR → Kullanıcı Hikâyesi → Test

Kaynaklar: FR ve öncelik `docs/RequirementsSpec.md` §2.1; US → FR §3.2; senaryolar `manual-test-cases.md` §4'ün FR
sütunu; otomatik testler `main` `a8ea008`. Yollar: öneksiz olanlar `services/api/tests/modules/` (`integration/`
`services/api/tests/` altında), `web:` `apps/web/src/features/` (`embed/` ve `app/` `apps/web/src/` altında), `mobil:`
`apps/mobile/src/features/`, `e2e:` `apps/web/e2e/`. `mobil:` yollarında `__tests__/` klasörü yazılmamıştır:
`mobil:auth/validation.test.ts` = `apps/mobile/src/features/auth/__tests__/validation.test.ts`. Senaryo sütununda `US01 -01` = MT-US01-01.

Tablo bir dosyanın o gereksinimle ilgili en az bir testi içerdiğini gösterir; kabul koşulunun tamamının sınandığını
ya da senaryonun koşulduğunu göstermez (koşu sonuçları §4). 48 FR'nin hepsinde en az bir otomatik test bulundu.
Bilinen boşluklar: FR-12'de web yoklama aralığı testlidir, "10 saniye içinde" süresi uçtan uca ölçülmez; FR-15'te taslağın üretilmesi ve forma aktarılması testlidir, düzenlenen metnin
yayımlandığını uçtan uca sınayan bir test bulunmadı.

| FR | Öncelik | US | Manuel senaryolar (MT-) | Otomatik test dosyaları |
|---|---|---|---|---|
| FR-01 | Must | US-01 | US01 -01, -02, -03 | `auth/test_auth_register.py`, `web:auth/validation.test.ts`, `mobil:auth/validation.test.ts`, `e2e:register.spec.ts` |
| FR-02 | Must | US-01 | US01 -01, -03, -04 | `auth/test_auth_register.py`, `web:auth/pages/LoginPage.test.tsx` |
| FR-03 | Must | US-01 | US01 -01, -05 | `auth/test_auth_login.py`, `web:app/AppShell.test.tsx`, `mobil:auth/authFlow.test.tsx`, `e2e:login.spec.ts` |
| FR-04 | Must | US-02 | US02 -01, -02; US04 -07; US16 -05, -08 | `auth/test_auth_roles.py`, `integration/test_access_contract.py`, `admin/test_admin_access.py` |
| FR-05 | Must | US-01 | US01 -06 | `mobil:auth/sessionPersistence.test.tsx`, `auth/test_auth_login.py` |
| FR-06 | Must | US-03 | US03 -01, -04 | `courses/test_courses_catalog.py`, `web:catalog/pages/CatalogPage.test.tsx`, `e2e:catalog.spec.ts` |
| FR-07 | Must | US-03 | US03 -02, -03, -05, -06, -07, -08 | `courses/test_courses_demand.py`, `web:catalog/pages/CourseDetailPage.test.tsx`, `e2e:catalog.spec.ts` |
| FR-08 | Must | US-03 | US03 -02, -03, -05, -07, -08 | `courses/test_courses_demand.py`, `web:catalog/pages/CourseDetailPage.test.tsx` |
| FR-09 | Must | US-04 | US04 -01, -05, -08 | `communities/test_communities.py`, `communities/test_communities_threads.py`, `web:communities/pages/CommunityPage.test.tsx` |
| FR-10 | Must | US-04 | US02 -02; US04 -06, -07 | `communities/test_communities_announcements.py`, `web:communities/pages/CommunityPage.test.tsx` |
| FR-11 | Must | US-04 | US04 -02, -04 | `communities/test_communities_threads.py`, `web:communities/components/ThreadComments.test.tsx` |
| FR-12 | Must | US-04 | US04 -03 | `communities/test_communities_threads.py`, `web:communities/components/ThreadComments.test.tsx` |
| FR-13 | Must | US-05 | US05 -01, -04 | `petitions/test_petitions.py`, `web:petitions/form.test.ts` |
| FR-14 | Must | US-05 | US05 -03, -04, -05 | `petitions/test_petitions_signatures.py`, `web:petitions/components/PetitionCard.test.tsx`, `e2e:petition-sign.spec.ts` |
| FR-15 | Must | US-05 | US05 -02 | `petitions/test_petitions_draft.py`, `web:petitions/form.test.ts` |
| FR-16 | Should | US-06 | US06 -01 | `petitions/test_petitions_pdf.py`, `web:petitions/pages/PetitionDetailPage.test.tsx`, `web:petitions/pages/PetitionPdfPage.test.tsx`, `mobil:courses-webview/petitionPdf.test.ts` |
| FR-17 | Must | US-05 | US05 -04, -05 | `petitions/test_petitions_threshold.py` |
| FR-18 | Must | US-07 | US07 -01 | `study_groups/test_study_groups.py`, `web:study-groups/pages/StudyGroupsPage.test.tsx` |
| FR-19 | Must | US-07 | US07 -02, -03 | `study_groups/test_study_groups_membership.py`, `web:study-groups/pages/StudyGroupsPage.test.tsx` |
| FR-20 | Must | US-07 | US07 -01, -04, -05, -06 | `study_groups/test_study_groups_membership.py`, `web:study-groups/components/InviteMemberForm.test.tsx` |
| FR-21 | Must | US-07 | US07 -01, -04, -05 | `study_groups/test_study_groups_messages.py`, `web:study-groups/pages/StudyGroupDetailPage.test.tsx` |
| FR-22 | Must | US-08 | US08 -01, -02, -04 | `slides/test_router_documents.py`, `web:slides/pages/DocumentManagement.test.tsx` |
| FR-23 | Must | US-09 | US09 -01, -02 | `slides/test_router_questions.py`, `web:slides/pages/AskPage.test.tsx`, `e2e:slide-question.spec.ts` |
| FR-24 | Must | US-09 | US09 -02, -03; US10 -02 | `slides/test_question_cache.py`, `slides/test_question_cache_similar.py` |
| FR-25 | Must | US-10 | US10 -01 | `slides/test_shared_questions.py`, `web:slides/components/SharedQuestionsSection.test.tsx` |
| FR-26 | Must | US-08 | US08 -03 | `slides/test_router_documents.py`, `slides/test_shared_questions.py`, `web:slides/components/SharedQuestionsSection.test.tsx` |
| FR-27 | Must | US-09 | US09 -04 | `slides/test_router_questions.py`, `slides/test_router_documents.py`, `web:slides/pages/DocumentsPage.test.tsx` |
| FR-28 | Should | US-11 | US11 -02, -03, -04 | `listings/test_listings.py`, `web:listings/pages/ListingFormPages.test.tsx`, `mobil:listings/NewListingScreen.test.tsx`, `e2e:listings.spec.ts` |
| FR-29 | Should | US-11 | US11 -01 | `listings/test_listings_participation.py`, `web:listings/pages/ListingsPage.test.tsx`, `mobil:listings/ListingDetailScreen.test.tsx` |
| FR-30 | Should | US-12 | US12 -01, -02, -03 | `events/test_events.py`, `web:events/pages/EventFormPages.test.tsx` |
| FR-31 | Should | US-12 | US12 -04, -06 | `events/test_events.py`, `web:events/pages/EventsPage.test.tsx`, `mobil:events/ExploreScreen.test.tsx` |
| FR-32 | Should | US-12 | US12 -05 | `events/test_events.py`, `web:events/pages/EventsPage.test.tsx` |
| FR-33 | Should | US-13 | US13 -01, -02, -03 | `badges/test_checkins.py`, `mobil:badges/CheckInButton.test.tsx` |
| FR-34 | Should | US-13 | US13 -04, -06 | `badges/test_checkins.py`, `web:badges/pages/BadgesPage.test.tsx`, `mobil:badges/BadgesScreen.test.tsx`, `e2e:badges.spec.ts` |
| FR-35 | Should | US-13 | US13 -05 | `badges/test_demo_mode.py`, `mobil:badges/CheckInButton.test.tsx` |
| FR-36 | Should | US-14 | US16 -11; US13 -06; US14 -01, -02 | `notifications/test_notify.py`, `communities/test_communities_reply_notifications.py`, `study_groups/test_study_groups_notifications.py`, `petitions/test_petitions_threshold.py`, `moderation/test_moderation_decisions.py`, `listings/test_listings_notifications.py`, `badges/test_checkins.py` |
| FR-37 | Should | US-14 | US14 -06, -01, -05 | `notifications/test_notifications_api.py`, `web:notifications/pages/NotificationsPage.test.tsx`, `mobil:notifications/NotificationsScreen.test.tsx` |
| FR-38 | Should | US-14 | US14 -03 | `profile/test_profile.py`, `web:profile/pages/ProfilePage.test.tsx`, `mobil:profile/ProfileScreen.test.tsx` |
| FR-39 | Must | US-04, US-15 | US15 -01, -02 | `auth/test_auth_handoff.py`, `web:embed/HandoffPage.test.tsx`, `mobil:courses-webview/CoursesScreen.test.tsx` |
| FR-40 | Must | US-10, US-16 | US10 -02; US16 -01, -02, -06, -07, -09, -10 | `moderation/test_moderation_reports.py`, `web:listings/pages/ListingDetailPage.test.tsx`, `web:communities/pages/ThreadPage.test.tsx` |
| FR-41 | Must | US-16 | US16 -04 | `moderation/test_moderation_checks.py`, `moderation/test_moderation_listings.py` |
| FR-42 | Must | US-16 | US10 -02; US16 -01, -02, -03, -05, -07, -08, -09, -10, -11 | `moderation/test_moderation_decisions.py`, `web:admin/moderation/pages/BulkDecision.test.tsx` |
| FR-43 | Must | US-02, US-17 | US02 -03, -04; US04 -07 | `admin/test_admin_users.py`, `web:admin/users/pages/UsersPage.test.tsx` |
| FR-44 | Must | US-17 | US17 -01, -02 | `admin/test_admin_courses.py`, `courses/test_courses_csv_import.py`, `web:admin/catalog/pages/CatalogPage.test.tsx` |
| FR-45 | Should | US-12, US-17 | US12 -08 | `admin/test_admin_locations.py`, `web:admin/locations/pages/LocationsPage.test.tsx` |
| FR-46 | Must | US-05, US-17 | US05 -04 | `admin/test_admin_petition_threshold.py`, `web:admin/catalog/pages/CatalogPage.test.tsx` |
| FR-47 | Should | US-12, US-17 | US12 -01, -07 | `admin/test_admin_clubs.py`, `web:admin/clubs/pages/ClubsPage.test.tsx` |
| FR-48 | Should | US-14 | US14 -04 | `profile/test_profile.py`, `web:profile/pages/ProfilePage.test.tsx`, `mobil:profile/ProfileScreen.test.tsx` |

> **Eşleme yöntemi:** Must FR'lerde eşlenen testlerin içi okundu (her dosyada gereksinimle ilgili en az bir test). Should FR'lerde (FR-16, 28–38, 45, 47, 48) eşleme test adına göre yapıldı; testlerin içi okunmadı.

> **FR-16, teslim edilen belgeden farklıdır:** Teslim edilen Requirements Specification v1.1 (tag `requirements-spec-v1.1`)
> PDF'i **yalnızca dilekçeyi açan kişinin** aldığını ve PDF'te dilekçe metni ile imza sayısının bulunduğunu söyler. v1.0.0'da
> PDF'i **dilekçeyi imzalayan herkes** alır; PDF, dilekçe metni yerine resmî dilekçe formunu içerir (§4.4). Değişiklik
> PR #500 ile yapıldı; repodaki `docs/RequirementsSpec.md`'de FR-16, US-06 ve UC-05 A3 güncellendi, belgenin sürüm numarası
> değişmedi.

## 9. Riskler ve Sınırlamalar

Durum `main` `c4c143e` (2026-12-16) ve GitHub'daki issue/PR durumuna göredir. Test stratejisi §14'teki riskler
bu tabloda güncel hâliyle yer alır. R1, R2, R4 ve R5, 24 Aralık'ta bildirilen elle koşulara göre güncellendi.

| # | Risk / sınırlama | Etki | Önlem / durum | Kaynak |
|---|---|---|---|---|
| R1 | Web ve mobil özellik ekranlarının bir kısmı `main`'e geç geldi; 14 Aralık'taki regresyon provası ve 17 Aralık'taki Railway koşusu API düzeyinde yapıldı. Mobil iskelet (#6, PR #199), web auth ekranları (#8, PR #233), soru listesi (#42, PR #323), mobil rozet ve check-in (#30, PR #345) ve ders WebView'u (#12, PR #325) artık `main`'de | Ekran adımları regresyon koşularında yapılmadı; ekrana ait beklenen sonuçlar "ekran yok" notuyla kaydedildi (yerel provada 7 senaryo "geçti (kısmi)", §4.2). Web ve mobil coverage'ı ölçülmedi | Elle koşulan P1: web 14/58 (7'si canlı, 7'si yalnızca yerel), Android 7/48 (yerel), iOS 2/48 (ikisi de kısmi) (§4.4). Embed'de senaryo koşusu yok; canlıda masaüstü genişliğinde görünüm kontrolü ve yerelde 360 px betik kontrolü yapıldı (§4.4). API karşılıkları `manual-test-cases.md` §1 ve §8'de | `main`; PR #199, #229, #233, #260, #323, #325, #345 |
| R2 | #42, #23, #30, #12, #218 ve #31 kapandı (#42, #23, #30, #12: PR #323, #269/#272/#273, #345, #325); §5'teki ⏳ işaretleri bu işlerin merge edilmesinden önceki (2026-12-14) durumu gösterir | ⏳ işaretli 10 senaryo (ayrıca 4 senaryoda adım düzeyinde; §5) artık `main`'deki kodla çalıştırılabilir; ancak 17 Aralık Railway koşusundan sonra merge edilen işler (#42, #30, #12) için senaryoların, MT-US10-01 dışında (§4.4), yeniden koşu kaydı yok | 23 Aralık web turunda MT-US10-01, MT-US11-01 ve MT-US16-02 koşuldu ve başlık işaretleri kaldırıldı (§4.4). MT-US11-02, 03, 04 de 23 Aralık'ta yerel ortamda elle koşuldu ve başlık işaretleri kaldırıldı; kalan işaretler `manual-test-cases.md`'de duruyor. MT-US13-03, 15-01 ve 15-02'nin koşu kaydı yok | §5; test stratejisi §12 |
| R3 | 8 senaryodaki ve bir adımdaki ⏳ işaretleri eskidi (bağlı işler merge edildi) | Testçiler çalıştırılabilir senaryoları atlayabilir | Giderildi: #240 (PR #245, 2026-12-15'te merge edildi) işaretleri kaldırdı ve §8'e API adımlarını ekledi | §5; PR #245 |
| R4 | iOS WebView (WKWebView) çerez kısıtları auth handoff akışını bozabilir | Mobilde ders özelliklerine erişilemez | Handoff akışı iOS'ta P1 test edilir; #12 (PR #325) `main`'de; handoff senaryosu (MT-US15-01) iOS'ta koşulmadı | Test stratejisi §14; #12 |
| R5 | Ekipte iki Mac ve iki iPhone var: M-01'de (Yusuf) ve M-05'te (Cenk) | iOS simülatörü, masaüstü Safari ve iPhone testleri yalnızca bu iki kişiyle yapılabilir; M-05'in iPhone'unda yalnızca demo modunda check-in denendi | 18, 23 ve 24 Aralık'ta M-01'in iPhone'unda kısmi denemeler yapıldı (§4.4); iOS P1'in 46'sının koşu kaydı yok; saha testi yalnızca Android'de yapıldı (§6.2). 24 Aralık'ta M-05'in iPhone'unda demo modunda bir check-in geçti (§4.4); iOS'ta gerçek konumla check-in denenmedi. Gerçek konum yerine demo modu (FR-35, #196) ve simülatör konumu kullanılabilir | Test stratejisi §10.2, §14; #28 |
| R6 | Railway'de ayrı test ortamı yok; regresyon verisi canlı veritabanına yazılır | Test verisi demo ve saha testini etkileyebilir | Test hesapları ayrı (`docs/qa/test-accounts.md`); her kayda test edilen commit SHA'sı yazılır | Test stratejisi §7 |
| R7 | AI yanıt kalitesi (doküman asistanı, dilekçe taslağı, moderasyon) çoğunlukla manuel değerlendirilir ve CI'da koşmaz | AI davranışındaki gerilemeler otomatik yakalanmaz | Değerlendirme seti ve rubrik (#36). İlk ölçüm 15–16 Aralık'ta Claude Haiku 5.5 ile yapıldı (§6.1); set küçük ve NFR-13 için yetersiz (16 Aralık'ta n=2; 21 Aralık ön denemesiyle 11) | Test stratejisi §3; #36; PR #302, #303 |
| R8 | Requirements Specification v1.1 ve Project Plan v1.2 sürümlü raporlardır; repodaki dosya sonradan değişirse tablo eskir | İzlenebilirlik tablosu (§8) FR metnini `docs/RequirementsSpec.md`'den alır; dosya v1.1 tag'inden ayrışırsa tablo teslim edilen belgeyle uyuşmaz. 24 Aralık'ta FR-16, US-06 ve UC-05 A3 metni değişti (PR #500); numaralar aynı kaldı | Tag'ler `requirements-spec-v1.1` ve `project-plan-v1.2` referans alınır; bölüm numaraları (§2.1, §3.2, §3.4) belirtilir; FR-16 farkı §8'de yazılıdır | PR #500 |
| R9 | API regresyonunun yerel provası `fake` AI ile yapıldı | AI'ya bağlı adımlar (ör. MT-US16-04 otomatik moderasyon) yerelde çalıştırılamadı; log kontrolleri yerelde B1 yüzünden kaldı | Resmî koşu 2026-12-17'de Railway'de gerçek sağlayıcıyla yapıldı (§4.3); MT-US16-04 geçti. B1 #252 ile düzeltildi; log kontrolleri Railway loglarında elle yapılır (`regression.md` §3). MT-US17-01 yerelde geçti, prod'da koşulmadı | §4.2, §4.3; PR #251 |
| R10 | Web E2E mock API ile ve yalnızca Chromium'da koşar | Web ile gerçek backend arasındaki uyumsuzluk, Firefox/Safari farkları (NFR-11) ve embed modu E2E'de yakalanmaz; 7 akış testi yalnızca 360 px yatay taşmayı ek olarak kontrol eder | Gerçek backend davranışı backend testleri ve API regresyonuyla (§4) sınanır | §2.2, §3; `apps/web/e2e/` |
| R11 | Kampüste konum gecikmesi ya da sapması (olası neden, doğrulanmadı) | Yarıçap içinde check-in reddedilebilir (SAHA-1) | Saha testinde sonraki deneme kabul edildi; testçinin önerisi 5 lokasyonun yarıçapını değiştirmemek. Diğer 18 lokasyon sahada denenmedi | §6.2, §7; PR #486 |

- **Bilinen kalıntı veri:** test turlarından kalan bazı dilekçe, çalışma grubu, duyuru, topluluk, kulüp, check-in ve rozet
  kayıtları uygulamadan silinemediği için v1.0.0'da canlıda kalıyor.
- **Bağımlılık uyarıları (24 Aralık):** GitHub Dependabot'ta 5 açık uyarı var, hepsi `pnpm-lock.yaml`'dan (1 yüksek: `parse5`; 4 orta: `minimatch` ×2, `glob` ×2). Aşağıdaki inceleme 23 Aralık'ta `8f02fd0` üzerinde, o gün açık olan 6 uyarı (`plist` dahil) için yapıldı.
  - `parse5` 7.3.0 (etkilenen aralık `>= 7.0.0, < 8.1.1`) yalnızca mobilin geliştirme bağımlılığı `jest-expo` (`jsdom`) üzerinden geliyor; web ve `packages/*` 8.1.1 kullanıyor.
  - `pnpm why --prod` `plist`, `minimatch` ve `glob`'u yalnızca `apps/mobile` bağımlılık ağacında gösteriyor.
  - Android ve iOS `expo export` çıktısının ve web `vite build` çıktısının kaynak haritalarında bu dört paketin hiçbiri yok. API Python'dur; bu uyarılar API bağımlılıklarından gelmiyor.
  - Sınır: APK/IPA paketleri ve derleme zamanı araçları incelenmedi; Python bağımlılıkları için ayrı bir denetim yapılmadı.
  - 24 Aralık'taki code freeze öncesi regresyon riski nedeniyle paketler yükseltilmedi; yükseltme sürüm sonrasına bırakıldı.

## 10. AI Kullanımı

**23 Aralık 2026 itibarıyla** proje toplamı (`python scripts/ai_usage_report.py --summary`: merge edilmiş PR'ların
"AI Kullanım Raporu" tabloları ve `docs/ai-sessions.json`):

| Kayıt | Sayı | Token | İnsan inceleme (dk) |
|---|---|---|---|
| Merge edilmiş PR | 239 | 2.566.539.064 | 5015 |
| PR'sız kullanım (`ai-sessions.json`, `AI_USAGE_REPORT.md`) | 21 | 120.478.071 | 219 |
| **Toplam** | — | **2.687.017.135** | **5234** |

239 PR'ın 15'inde token alanı 0 ya da okunamıyor; toplam bu yüzden eksik olabilir. Açık PR'lar (bu güncellemenin
PR'ı dahil) toplamda yoktur. `AI_USAGE_REPORT.md` yalnızca PR'sız kayıtları tutar ve son olarak 18 Aralık'ta
güncellendi.

Başlıca test PR'ları (PR tablolarından):

| PR | İş | Token | İnceleme (dk) |
|---|---|---|---|
| #58 | Test stratejisi | 41.099.475 | 115 |
| #60, #197 | Manuel senaryolar | 57.020.734 | 86 |
| #245, #253 | ⏳ işaretleri | 7.401.443 | 25 |
| #99 | Tur 1 | 12.790.419 | 15 |
| #251 | API regresyon betiği | 15.625.211 | 20 |
| #395 | Yük ve güvenlik testi | 5.450.221 | 20 |
| #408, #411, #447 | Web E2E | 24.784.578 | 35 |
| #302, #402 | AI kalite değerlendirmesi | 27.714.794 | 255 |
| #239, #394 | Bu rapor | 13.420.076 | 40 |

## 11. Sonuç ve Çıkış Kriterleri

Çıkış kriterleri test stratejisi §12'dedir (18 Aralık). Aşağıdaki durum 24 Aralık itibarıyla bu raporun
kayıtlarına göredir.

| Kriter | Durum | Kanıt |
|---|---|---|
| Tüm P1 ve P2 senaryoları geçmiştir | kısmen | §4.3: 17 Aralık Railway API koşusunda 74 senaryonun 67'si geçti (7'si kısmi), 1'i kaldı (MT-US09-03; 21 Aralık'ta geçti), 5'i çalıştırılamadı, MT-US17-01 prod'da koşulmadı. §4.4: elle koşulan P1 web'de 14/58 (13 geçti, 1 kısmi), Android'de 7/48 (hepsi geçti), iOS'ta 2/48 (ikisi de kısmi); bu sayılar yerel koşuları da içerir (web'de 7'si ve Android'in tamamı yerel). Embed'de senaryo koşusu yok; görünüm kontrolü ve yerel 360 px betik kontrolü var (§4.4). Kampüs saha testi, kullanılabilirlik testi (§6.2) ve iPhone'daki demo modu denemesi (§4.4) senaryo sayılarına dahil değil. MT-US13-03, MT-US15-01, MT-US15-02 ve 4 P2 senaryosunun (MT-US12-07, 08, MT-US14-03, 04) koşu kaydı yok (§5). MT-US06-01 yeni PDF'le 24 Aralık'ta canlı web'de ve Android'de geçti, iPhone'da kısmi (§4.4) |
| Açık Kritik veya Yüksek hata yoktur | kısmen | §7: açık kayıtlar #261 (Orta), #489 (SAHA-1, Orta), #490 (Düşük), #445 (Düşük) ve issue'su olmayan AI-10s (Orta); Kritik ya da Yüksek olarak önerilen açık hata yok. Dereceler öneridir, #50 triyajında kesinleşmedi; koşulmayan senaryolardaki hatalar bilinmiyor |
| Backend coverage ≥ %70 | karşılandı | §3: %99,33 (CI #927, `a8ea008`) |
| Orta ve Düşük hatalar issue olarak açılmış ve triyajda kabul edilmiştir | kısmen | §7: açık hatalardan dördü issue olarak kayıtlı (#261, #445, #489, #490); AI-10s bilinen sınırlamadır, issue'su yok; bu raporda triyaj kabul kaydı yok (#50 açık) |
| 18 Aralık'a kadar bitmemiş ve regresyondan geçmemiş Should hikâyeleri v1.0.0'a girmez | ekip cevabı bekliyor | §5: 7 P2 senaryosu regresyon betiğinde yoktu; MT-US11-02…04 sonradan yerel ortamda elle geçti (§4.4), MT-US12-07, 08 ve MT-US14-03, 04'ün koşu kaydı yok. İlgili Should hikâyelerinin v1.0.0'daki durumu için kayıtlı bir karar yok |

### Genel değerlendirme

**İyi doğrulananlar**

- Backend: 3247 otomatik test ve %99,33 coverage (§3).
- API düzeyinde P1 ve P2 akışlarının çoğu, Railway'de gerçek AI sağlayıcısıyla (§4.3).
- Yetki ve güvenlik kontrolleri: yerel koşuda 200/200 (§6.2).
- AI kalite ölçümleri NFR-04, NFR-05 ve NFR-06 hedeflerini karşıladı; ölçümler yerel ve sınırlı setlerledir (§6.1).

**Doğrulanmayanlar**

- Elle koşu kaydı olmayan P1: web'de 58'in 44'ü, Android'de 48'in 41'i, iOS'ta 48'in 46'sı (§4.4). iOS'taki 2
  P1 de kısmi. Android'de elle koşulan P1'ler yalnızca yerel ortamdadır.
- Embed modu: senaryo koşusu yok. Canlıda masaüstü görünüm kontrolü, yerelde Claude Code betiğiyle 360 px ve akış
  kontrolü yapıldı; gerçek telefonda uygulama içinde yalnızca dilekçe PDF'i denemeleri kayıtlı (yeni PDF Android'de geçti, iPhone'da kısmi); PDF sayfası dışında Safari'de, Firefox'ta ise hiç denenmedi. Web E2E embed modunu kapsamıyor
  (§4.4, §9 R10).
- Dilekçe PDF'inin yeni hâli (FR-16, PR #500 ve #505): canlı web'de ve Android'de geçti, iPhone'da kısmi
  (MT-US06-01, §4.4). Teslim edilen Requirements Specification v1.1'den farkı §8'dedir.
- NFR-08: `/notifications` ve `/profile` boşluksuz çok uzun kelimede 360 px'te yana taşıyor (#490).
- Maestro (#37): akışlar `main`'de, henüz koşulmadı; 24 Aralık itibarıyla sonuç bildirilmedi.
- NFR-07: kullanılabilirlik testinde (#49, 3 öğrenci) ilan ve dilekçe 3/3, check-in 2/3; bir katılımcı check-in'de 9 adım
  attı (hedef en fazla 3). Bulgu #501'de, sürüm sonrası (§6.2).
- Kampüste check-in: FR-33'ün tam karşılandığı söylenemez (SAHA-1, #489); iOS'ta gerçek konumla ve 18 lokasyonda
  saha denemesi yok (§6.2). iPhone'daki demo modu denemesi konum okumaz (§4.4).
- NFR-03 canlıda doğrulanmadı; iki yerel ölçüm eşiğin farklı taraflarında (§6.2). NFR-13 için veri yetersiz (§6.1).

**Kalan riskler:** ekran düzeyinde görülmemiş hatalar (§9 R1, R2), iOS'ta auth handoff senaryosunun koşulmamış olması (R4),
NFR-03'ün bilinmemesi (§6.2), nedeni bilinmeyen #261 ve `[ai]` isteklerinin 10 sn'yi aşabilmesi (§6.1).

**Sürüm önerisi (Yusuf onaylayacak):** Kayıtlı açık Kritik ya da Yüksek hata olmadığı için v1.0.0'ın, yukarıdaki
doğrulanmayanlar bilinen sınırlama olarak yazılarak yayımlanması önerilir. Çıkış kriterlerinin tamamı karşılanmış
değildir.
