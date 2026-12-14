# HiveITU Yazılım Test Raporu

> **Issue:** #237 (Q-11) · **WBS:** WBS-15.5 (Project Plan v1.2) · **Sahip:** M-05 (Cenk) · **Yedek:** M-01 (Yusuf) · **Durum:** Taslak
> **Son güncelleme:** 2026-12-14 · **Teslim:** 24 Aralık
>
> **Kaynaklar:** Requirements Specification v1.1 (Gereksinim Spec v1.1; repoda yoktur, adıyla referans verilir:
> §2.1 FR'ler ve öncelikleri, §2.2 NFR'ler, §3.2 kullanıcı hikâyeleri, §3.4 use case'ler); Project Plan v1.2;
> test stratejisi `docs/qa/test-strategy.md` (#45, PR #58); manuel test senaryoları `docs/qa/manual-test-cases.md`
> (#47, PR #60, PR #197).
>
> Bu taslak `main` `c2262ba` (2026-12-14) hâline göre yazıldı. Raporun her sayısı kaynağını (commit, CI koşusu,
> dosya veya issue) yanında yazar. Henüz verisi olmayan bölümler "Veri kaynağı / bekleniyor" notu taşır; not,
> verinin kimden ve hangi tarihte beklendiğini söyler.

---

## 1. Amaç ve Kapsam

Bu rapor, HiveITU v1.0.0'ın code freeze (25 Aralık) öncesindeki test sonuçlarını özetler: hangi testlerin
yapıldığını, sonuçlarını, bulunan hataları, gereksinimlerin testlerle nasıl karşılandığını, kalan riskleri ve
test çalışmasında AI kullanımını.

- **Kapsam:** Requirements Specification v1.1'deki 17 kullanıcı hikâyesi (US-01 … US-17) ve bağlı fonksiyonel
  gereksinimler (FR-01 … FR-48); backend API, web uygulaması (embed modu dahil) ve mobil uygulama. Kapsam tanımı
  test stratejisinin §1 bölümüyle aynıdır.
- **Kapsam dışı:** Ürün kapsamında olmayan özellikler test edilmez (test stratejisi §1 tablosu): çalışma
  gruplarında gerçek zamanlı sohbet ve dosya paylaşımı (`docs/backlog.json` T-05.1), ilanlarda kitap PDF'i ve
  ödeme (T-07.1), eğitmen puanlama (T-02.1), moderasyon ve admin ekranlarının mobil sürümü
  (`docs/architecture.md` §1), ders özellikleri için native mobil ekranlar (`apps/mobile/AGENTS.md`).
- **Dönem:** Test çalışması Sprint 1'in başından (12 Ekim) code freeze'e (25 Aralık) kadar sürer. Manuel turlar:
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

## 3. Otomatik Testler ve Coverage

> **Veri kaynağı / bekleniyor:** Backend, web ve mobil test sayıları ile backend coverage, regresyon penceresinden
> sonra `main`'den alınacak (#237 kabul kriteri): `cd services/api && pytest --cov` ve ilgili CI koşusu (run
> numarası ve commit SHA'sı yazılır). Web/mobil coverage'ı WBS-14.4 coverage raporundan gelir.
> **Kimden:** M-05 (Cenk) ölçer; WBS-14.4 coverage raporu M-02 (Cemalcan). **Tarih:** 18 Aralık veya sonrası
> (coverage raporu en geç 19 Aralık).

## 4. Manuel Test Sonuçları (Tur 1 ve Regresyon)

> **Veri kaynağı / bekleniyor:** Tur 1 kaydı PR #99 ve #48 özetinde hazırdır; regresyon (14–18 Aralık) sonuçları
> #48 / #50 kayıt şablonundan (test stratejisi §9: testçi, platform, cihaz, commit, senaryo, sonuç, hata issue'su)
> alınacak. **Kimden:** Tüm ekip (#48); triyaj ve regresyon sahipleri M-01 (Yusuf), M-02 (Cemalcan), M-04 (Furkan)
> (#50). **Tarih:** 18 Aralık (regresyon çıkışı); 19 Aralık'taki yeniden testler dahil.

## 5. Manuel Senaryo Kapsamı ve Bekleyen (⏳) Senaryolar

**Kapsam:** `docs/qa/manual-test-cases.md` 87 senaryo içerir (§4 Senaryo Özeti'ndeki satır sayısı ve §5'teki
`#### MT-` başlık sayısı; `main` `c2262ba`). Hikâye → senaryo eşlemesi aynı dosyanın §3 bölümündedir.

**⏳ işareti** (`manual-test-cases.md` §1): Senaryo ya da senaryonun bir adımı, henüz `main`'de olmayan bir işe
(merge edilmemiş PR veya PR'ı olmayan issue) bağlıdır. Bağlı iş regresyondan önce merge edilmezse senaryo (ya da
o adım) kayıtta "çalıştırılamaz (merge edilmedi)" olarak işaretlenir ve çıkış kriterine sayılmaz.

Aşağıdaki tablo, `manual-test-cases.md` dosyasındaki (`main` `c2262ba`) tüm ⏳ işaretlerini senaryo bazında
listeler. "Bağlı işin durumu" sütunu 2026-12-14 tarihinde GitHub'dan okunmuştur. Eskimiş işaretler #240 (PR #245)
ile kaldırıldı; bu senaryoların API adımları ve beklenen yanıtları `manual-test-cases.md` §8'e `main`'deki uçlardan
yazıldı.

| Senaryo | Başlık | Öncelik | ⏳ kapsamı | Bağlı iş | Bağlı işin durumu (2026-12-14) |
|---|---|---|---|---|---|
| MT-US05-02 | AI taslağı düzenlenerek yayımlanır | P1 | Senaryonun tamamı | #154 | Kapandı: PR #209 merge edildi (2026-12-14). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `POST /petitions/draft` → 200 `{title, body}` |
| MT-US05-04 | Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır | P1 | Eşik ekranı / ucu (ön koşul) | #34 | Kapandı: eşik ucu PR #177 ile merge edildi (`f77922c`, 2026-12-12). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `GET`/`PUT /admin/petition-threshold` |
| MT-US05-05 | Eşiğe ulaşmayan dilekçe açık kalır; geri çekilen imza sayılmaz | P1 | Eşik ön koşulu | #34 | Kapandı (PR #177). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `PUT /admin/petition-threshold` |
| MT-US08-03 | Doküman değiştirilince eski cevaplar kullanılmaz ve işaretlenir | P1 | 2. adım (soru listesi); 3. adım (saklanan cevap) | #42; PR #147 | #42 açık, PR #230 incelemede (2. adım bekler). PR #147 merge edildi (`c283147`, 2026-12-12); 3. adımın işareti #240'ta kaldırıldı (PR #245): yeni sürümde yeni `qa_id`, `qcache hit` yok |
| MT-US09-01 | Dokümana sorulan soru sayfa referanslı cevap alır | P1 | Soru listesine ekleme | #42 | Açık; PR #230 incelemede |
| MT-US09-02 | Dokümanda olmayan soru "kapsanmıyor" cevabı alır | P1 | 2. adım (saklanan cevap) | PR #147 | Merge edildi (`c283147`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: aynı `qa_id`, logda `qcache hit kind=exact` |
| MT-US09-03 | Aynı soru tekrar sorulunca saklanan cevap anında döner | P1 | Senaryonun tamamı | PR #147 | Merge edildi (`c283147`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: aynı `qa_id`, yeni `AI kullanımı` satırı yok |
| MT-US10-01 | Başkasının sorusu listede görünür; tekrar sorulan soru yukarı çıkar | P1 | Senaryonun tamamı | #42 | Açık; PR #230 incelemede |
| MT-US10-02 | Bildirilen cevap moderatörce kaldırılınca aynı soru yeni cevap alır | P1 | "Kaldırıldı" görünümü (soru listesi) | #42 | Açık; PR #230 incelemede |
| MT-US11-01 | Kapasitesi dolan ilana katılım reddedilir; ayrılan kişinin yeri açılır | P1 | Senaryonun tamamı | #23 | Açık; PR yok |
| MT-US13-01 | Yarıçap içinde check-in yapılır | P1 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US13-02 | Yarıçap dışında check-in reddedilir ve mesafe gösterilir | P1 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US13-03 | Konum izni yokken izin istenir; konum yalnızca check-in anında okunur | P1 | Senaryonun tamamı (API karşılığı yok) | #30 | Açık; PR yok |
| MT-US13-05 | Demo modu yalnızca demo hesabında açılır ve seçilen lokasyonla check-in yapar | P2 | Mobil adımlar (API karşılığı çalıştırılır) | #30 | Açık; PR yok |
| MT-US14-02 | FR-36'daki her olay doğru kişiye tek bildirim oluşturur | P2 | f olayı (ilan) | #23 | Açık; PR yok |
| MT-US15-01 | Ders özellikleri uygulamada aynı hesap ve verilerle açılır | P1 | Senaryonun tamamı | #12 | Açık; PR yok (mobil iskelet #6, PR #199 incelemede) |
| MT-US15-02 | Bağlantı yokken ders özelliği yeniden denemeyi önerir | P1 | Senaryonun tamamı | #12 | Açık; PR yok (mobil iskelet #6, PR #199 incelemede) |
| MT-US16-02 | Bildirilen ilan yalnızca admin kuyruğuna düşer | P1 | Senaryonun tamamı | #23 | Açık; PR yok |
| MT-US16-04 | Otomatik kontrol uygunsuz yorumu işaretler; yorum görünür kalır | P1 | Senaryonun tamamı | #34 | Kapandı: PR #202 (`07d7534`) ve #222 (`128fe87`) merge edildi. İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: kuyrukta `report_count: 0`, `ai_score` ≥ eşik |
| MT-US17-01 | Ders listesi CSV'si yüklenir; hatalı satırlar nedenleriyle listelenir | P1 | Senaryonun tamamı | #34 | Kapandı: CSV ucu PR #177 ile merge edildi (`f77922c`). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: `POST /admin/courses/import` → 200, `skipped_rows` |
| MT-US17-02 | Sütunları yanlış CSV tamamen reddedilir | P1 | Senaryonun tamamı | #34 | Kapandı (PR #177). İşaret #240'ta kaldırıldı (PR #245); API adımı `manual-test-cases.md` §8'de: 422 `CSV_INVALID`, `details.expected_columns` |

**Özet (2026-12-14):** `c2262ba`'da 21 senaryoda ⏳ işareti vardı (19 P1, 2 P2). #240 (PR #245) sonrası 13 senaryoda
kalır (11 P1, 2 P2).

- **İşareti kaldırıldı, çalıştırılabilir:** 8 senaryo ve bir adım (MT-US05-02, MT-US05-04, MT-US05-05, MT-US09-02, MT-US09-03,
  MT-US16-04, MT-US17-01, MT-US17-02 ve MT-US08-03'ün 3. adımı). Bağlı işler (#154, #34, PR #147) `main`'de; işaretler
  #240 (PR #245) ile kaldırıldı ve §8'e API adımları eklendi. Ekran olmadığı için regresyonda API düzeyinde
  çalıştırılırlar (`manual-test-cases.md` §1).
- **Hâlâ bekleyen işler:** #42 (PR #230 incelemede: 4 senaryo), #23 (PR yok: 3 senaryo), #30 (PR yok: 4 senaryo),
  #12 (PR yok: 2 senaryo). Bu işler regresyondan önce merge edilmezse senaryolar "çalıştırılamaz (merge edilmedi)"
  olarak kaydedilir.

## 6. Diğer Testler (AI Kalitesi, Performans ve Güvenlik, Kullanılabilirlik, Saha)

> **Veri kaynağı / bekleniyor:** AI yanıt kalitesi `docs/evaluations/` ve #36 PR'ları (#228 merge edildi; #232,
> #234 incelemede); yük testi, OWASP kontrolleri (WBS-14.4, #37); kullanılabilirlik `docs/qa/usability-test.md`
> (#49); kampüs saha testi `docs/qa/campus-field-test.md` (#38). **Kimden:** AI kalitesi M-03 (Hamza), M-04
> (Furkan); performans/güvenlik M-02 (Cemalcan); kullanılabilirlik M-04 (Furkan), M-02 (Cemalcan); saha testi
> M-01 (Yusuf), M-04 (Furkan). **Tarih:** 19 Aralık (WBS-14.4 ve WBS-14.7 bitişi); saha testi 24 Aralık'a kadar
> gelen sonuçlarla.

## 7. Bulunan Hatalar

> **Veri kaynağı / bekleniyor:** Tur 1'de hata bulunmadı (65/65 kontrol geçti; PR #99, #48). Regresyonda açılan
> `[bug]` issue'ları, önem dereceleri ve triyaj kararları #50'den alınacak; her hata issue'suna bağlanır.
> **Kimden:** M-01 (Yusuf), M-02 (Cemalcan), M-04 (Furkan) (#50 triyajı). **Tarih:** 19 Aralık (son düzeltme ve
> yeniden test günü).

## 8. İzlenebilirlik: FR → Kullanıcı Hikâyesi → Test

> **Veri kaynağı / bekleniyor:** FR listesi ve öncelikleri Requirements Specification v1.1 §2.1 ve §3.2'den (repoda
> yok, adıyla referans); US → FR eşlemesi test stratejisi §11'den; US → manuel senaryo eşlemesi
> `manual-test-cases.md` §3–§4'ten; otomatik test eşlemesi regresyon sonrası `main`'deki test dosyalarından
> çıkarılacak. **Kimden:** M-05 (Cenk). **Tarih:** 19 Aralık (test adları regresyondan sonra kesinleşince).

## 9. Riskler ve Sınırlamalar

Durum `main` `c2262ba` (2026-12-14) ve GitHub'daki issue/PR durumuna göredir. Test stratejisi §14'teki riskler
bu tabloda güncel hâliyle yer alır.

| # | Risk / sınırlama | Etki | Önlem / durum | Kaynak |
|---|---|---|---|---|
| R1 | Web ve mobil uygulama kodu `main`'de yok; `apps/web/` ve `apps/mobile/` yalnızca `AGENTS.md` içeriyor. Web iskeleti (#5, PR #229), web auth (#8, PR #233) ve mobil iskelet (#6, PR #199) incelemede | Regresyonun büyük bölümü ekran yerine API düzeyinde yapılır; ekrana ait beklenen sonuçlar "ekran yok" notuyla kaydedilir. Web ve mobil coverage'ı düşük ya da ölçülemez çıkabilir | `manual-test-cases.md` §1 ve §8'deki API karşılıkları kullanılır; P1 API yanıtları orada tanımlı | `main` `c2262ba`; PR #199, #229, #233 |
| R2 | 13 senaryo ya da adım henüz `main`'de olmayan işlere bağlı (#42, #23, #30, #12; §5) | Bu senaryolar regresyonda "çalıştırılamaz (merge edilmedi)" kalabilir ve çıkış kriterine sayılmaz; P1 akışlarından ilan kapasitesi (MT-US11-01), mobil check-in ve konum izni (MT-US13-01 … 03) ve WebView (MT-US15-01, 02) etkilenir | Bağlı işler merge edilince senaryolar 19 Aralık'taki yeniden test gününde çalıştırılır. Should işleri (#23, #30) 18 Aralık'a kadar bitmezse v1.0.0'a girmez (Project Plan v1.2 §5.2) | §5; test stratejisi §12 |
| R3 | 8 senaryodaki ve bir adımdaki ⏳ işaretleri eskidi (bağlı işler merge edildi) | Testçiler çalıştırılabilir senaryoları atlayabilir | `manual-test-cases.md` güncellemesi için ayrı issue (dosya #47 kapsamında; bu raporun kapsamı dışında) | §5 |
| R4 | iOS WebView (WKWebView) çerez kısıtları auth handoff akışını bozabilir | Mobilde ders özelliklerine erişilemez | Handoff akışı iOS'ta P1 test edilir; #12 henüz başlamadığı için test edilmedi | Test stratejisi §14; #12 |
| R5 | Tek Mac M-01'de; ekipte gerçek iPhone sahibi henüz belli değil | iOS simülatörü, Safari ve iOS'ta gerçek konumla check-in testleri tek kişiye bağlı ya da yapılamıyor | iOS senaryoları M-01'in planına önceden konur; gerçek konum yerine demo modu (FR-35, #196) ve simülatör konumu | Test stratejisi §10.2, §14 |
| R6 | Railway'de ayrı test ortamı yok; regresyon verisi canlı veritabanına yazılır | Test verisi demo ve saha testini etkileyebilir | Test hesapları ayrı (`docs/qa/test-accounts.md`); her kayda test edilen commit SHA'sı yazılır | Test stratejisi §7 |
| R7 | AI yanıt kalitesi (doküman asistanı, dilekçe taslağı, moderasyon) çoğunlukla manuel değerlendirilir ve CI'da koşmaz | AI davranışındaki gerilemeler otomatik yakalanmaz | Değerlendirme seti ve rubrik (#36; PR #228 merge edildi, #232 ve #234 incelemede) | Test stratejisi §3; #36 |
| R8 | Requirements Specification v1.1 repoda yok | İzlenebilirlik tablosu (§8) dış bir belgeye dayanır; okuyucu FR metnini repodan doğrulayamaz | Belge adıyla ve bölüm numarasıyla (§2.1, §3.2, §3.4) referans verilir | — |

## 10. AI Kullanımı

> **Veri kaynağı / bekleniyor:** `docs/AI_USAGE_REPORT.md` ve `docs/ai-sessions.json` (son PR'lar merge
> edildikten sonraki hâli) ile test işlerine ait PR'ların "AI Kullanım Raporu" tabloları (token, inceleme süresi,
> AI/İnsan oranı); bu raporun kendi kaydı dahil. **Kimden:** M-01 (Yusuf, AI kullanım raporu aracı) ve her PR
> sahibi. **Tarih:** 23 Aralık.

## 11. Sonuç ve Çıkış Kriterleri

> **Veri kaynağı / bekleniyor:** §3, §4 ve §7'deki sonuçlar; test stratejisi §12'deki çıkış kriterlerinin
> (P1/P2 geçti, açık Kritik/Yüksek hata yok, backend coverage ≥ %70) tek tek değerlendirmesi ve v1.0.0 için
> öneri. **Kimden:** M-05 (Cenk), inceleme M-01 (Yusuf). **Tarih:** 24 Aralık.
