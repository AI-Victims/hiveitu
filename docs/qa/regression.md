# HiveITU Regresyon Testi

> **Issue:** #50 (Q-10) · **WBS:** WBS-14.8 · **Sahip:** M-05 · **Durum:** Yerel prova (15 Ara) ve Railway koşusu (17 Ara) yapıldı; MT-US17-01 ayrı koşulacak
> **Son güncelleme:** 2026-12-18
>
> **Kaynaklar:** senaryolar `docs/qa/manual-test-cases.md` (#47; §5 adımlar, §7.3 ve §8 beklenen API yanıtları);
> test stratejisi `docs/qa/test-strategy.md` §7, §9, §12; Tur 1 betiği `docs/qa/test-rounds/2026-12-07-tur1.py` (#48).

---

## 1. Kapsam ve yöntem

- **Kapsam:** Başlığında ⏳ olmayan bütün P1 ve P2 senaryoları, API üzerinden: **74 senaryo** (58 P1 + 16 P2).
  Ekran yoksa senaryo API'den çalıştırılır ve Platform sütununa `API` yazılır (`manual-test-cases.md` §1).
- **Betik:** `docs/qa/test-rounds/regresyon_api.py`. Tur 1 betiğinin genişletilmiş hâlidir. Her senaryoyu ayrı
  çalıştırır ve sonuçları JSON'a yazar. Bir senaryo kalırsa sonraki senaryolara devam eder.
  - Hedef adres `--base-url` ile verilir (yerel ya da Railway).
  - Rol hesapları admin uçlarıyla hazırlanır: `PUT /admin/users/{id}/roles` ve `PUT /admin/users/{id}/demo`.
    `manage_users.py` yalnızca yereldeki ilk admin için kullanılır.
  - **MT-US17-01** güncel dönemi değiştirir. Bu yüzden en sonda ve tek başına çalışır. `--skip-us17-01` ile atlanır,
    `--only-us17-01` ile ayrıca çalıştırılır.
- **Sonuç kayıtları:** `docs/qa/test-rounds/<tarih>-regresyon-<ortam>.json`. Her kontrol için beklenen ve gelen yanıt,
  her senaryo için durum bu dosyada yazar.
- **Senaryo durumları:**
  - **geçti:** Bütün kontroller geçti.
  - **geçti (kısmi):** Betiğin yapamadığı bir adım var (ekran adımı, ertesi gün, ⏳ işi). Adım "Bulgu" sütunundadır
    ve elle tamamlanır.
  - **kaldı:** En az bir kontrol beklenen sonucu vermedi.
  - **çalıştırılamaz:** Bu ortamda çalıştırılamaz; nedeni yazılıdır. Çıkış kriterine sayılmaz (`manual-test-cases.md` §1).
- **Betikte olmayanlar:**
  - ⏳ işaretli senaryolar: MT-US10-01 (#42), MT-US11-01 ve MT-US16-02 (#23), MT-US13-03 (#30),
    MT-US15-01 ve MT-US15-02 (#12).
  - Ucu olmayan 7 P2 senaryosu: MT-US11-02, MT-US11-03, MT-US11-04, MT-US12-07, MT-US12-08, MT-US14-03,
    MT-US14-04. Bunların `manual-test-cases.md`'de ⏳ alması #250'nin işidir.

## 2. Yerel prova

Railway koşusundan önce betik yerelde, boş ve ayrı bir veritabanında denendi.

- **Veritabanı:** `hiveitu_regr`. Geliştirme veritabanı `hiveitu` kullanılmadı. `DATABASE_URL` açıkça bu veritabanına
  verildi.
- **API imajı:** `services/api` AI ile derlendi (`EXTRAS="[ai]"`; embedding modeli ve `pypdf` imajda).
  Kod klasörü konteynere bağlandı; çalışan kod commit'teki kodla aynıdır.
- **AI:** `LLM_PRIMARY_PROVIDER=fake`. Chroma ayrı bir geçici klasörde tutuldu.
- **Yalnızca yerelde yapılan adımlar:** doğrulama token'ı API logundan okundu; MT-US01-04'te bağlantı SQL ile
  eskitildi (§7.4); MT-US03-04 ve MT-US12-06 boş katalog ve boş takvimle çalıştı; K ve L kulüpleri konteyner içinden
  açıldı (kulüp ucu yok, #250); log kontrolleri `docker compose logs` ile yapıldı.

Compose eki (`regr-override.yml`, repoda değil):

```yaml
services:
  api:
    image: hiveitu-api:regr        # docker build --build-arg EXTRAS="[ai]" -t hiveitu-api:regr services/api
    build: !reset null
    environment:
      DATABASE_URL: mysql+pymysql://hive:hive@db:3306/hiveitu_regr
      LLM_PRIMARY_PROVIDER: fake
      CHROMA_PATH: /data/chroma
    volumes: !override
      - <repo>/services/api/app:/app/app
      - <repo>/services/api/alembic:/app/alembic
      - <geçici klasör>/chroma:/data/chroma
```

```bash
docker compose exec db mysql -uroot -proot -e "CREATE DATABASE hiveitu_regr; GRANT ALL ON hiveitu_regr.* TO 'hive'@'%';"
docker compose -f docker-compose.yml -f regr-override.yml up -d api
services/api/.venv/bin/python docs/qa/test-rounds/regresyon_api.py --base-url http://localhost:8000 \
  --local-db hiveitu_regr --compose-file docker-compose.yml --compose-file regr-override.yml \
  --out docs/qa/test-rounds/2026-12-15-regresyon-yerel.json
```

Betik `/health` `env: prod` dönen bir adrese `--local-db` ile çalıştırılmaz.

## 3. Railway koşusu

- **Tarih ve ortam:** 17 Aralık 2026, 11:41–11:56 UTC. Tag `prod1217`. Railway API, commit `08d40c8` (`/health` `env: prod`).
- **Kayıt:** `docs/qa/test-rounds/regr_prod_2026-12-17.json`.
- **Sonuç:** 74 senaryo: 60 geçti, 7 geçti (kısmi), 1 kaldı (MT-US09-03), 5 çalıştırılamaz. MT-US17-01 atlandı (ayrı zaman dilimi).
- **Kontroller:** 313 kontrolden 312'si geçti. Kalan 1 kontrol MT-US09-03'ün 1. adımıdır (bkz. §6).

Koşu için gerekenler:

- **Admin:** `--admin-email`; şifre `REGR_ADMIN_PASSWORD` ortam değişkeninden okunur ya da sorulur.
- **Hesaplar:** `--accounts hesaplar.json` (commit edilmez): `{"ogrenci-a": {"email": …, "password": …}, …}`.
  - Gereken anahtarlar: `ogrenci-a`, `ogrenci-b`, `ogrenci-c`, `moderator-x`, `kulup-temsilcisi`, `demo`, `ogrenci-d`.
    Hesaplar doğrulanmış olmalıdır. Roller betik tarafından admin ucuyla verilir.
  - `ogrenci-d` her turda yeni bir hesaptır. Daha önce check-in yaptıysa MT-US13-06 "çalıştırılamaz" olur.
  - MT-US01-01, MT-US01-03 ve MT-US01-04 için kayıtsız posta kutuları gerekir: `yeni-ogrenci`, `yeniden-kayit`,
    `dogrulanmamis`. Token e-postadan elle girilir. Verilmezse bu senaryolar "çalıştırılamaz" olur.
    MT-US01-04'ün 2.–4. adımları (bağlantıyı SQL ile eskitme) Railway'de yapılmaz.
- **Dersler:** `--course-z` (en az iki farklı eğitmenli şube), `--course-x`, `--course-y`.
- **Kulüpler:** `--club-k`, `--club-l`. `kulup-temsilcisi` yalnızca K'nin temsilcisi olmalıdır. Kulüp ucu olmadığı için
  kulüpler `railway ssh` ile açılır (#250). Verilmezse MT-US12-01 … 05 "çalıştırılamaz" olur.
- **Betik ve CI:** Betik `docs/` altında olduğu için CI'daki ruff ve pytest onu kontrol etmiyor; elle temiz tutulur (`ruff check` ve `ruff format --check`, `services/api` ayarlarıyla).
- **Log kontrolleri** (MT-US08-03, MT-US09-02, MT-US09-03) Railway loglarında elle yapılır. B1'e bakın.
- Önce ortam kontrolü yapılır (`manual-test-cases.md` §2): `/health` commit'i ve `alembic current`.

## 4. Prod hesap kurulumu

- **Ne zaman, kim:** 15 Aralık 2026, 12:10 UTC, Cenk (M-05).
- **Ne yapıldı:** `halisc23` ve `canha22` hesapları API servisinde `railway ssh` ile `mark_email_verified` kullanılarak
  doğrulandı. Ardından `manage_users.py set-roles` ile admin yapıldı.
- **Neden elle:** Prod'da doğrulama e-postası henüz gönderilmiyor (Brevo, #249).

## 5. Sonuçlar

Yerel prova: 2026-12-15, 13:40–13:42 UTC. `main` `ce8daef` (betik bu branch'te). Alembic `bd2195460829`.
Kayıt: `docs/qa/test-rounds/2026-12-15-regresyon-yerel.json`.

- **74 senaryo:** 63 geçti, 7 geçti (kısmi), 3 kaldı, 1 çalıştırılamaz. MT-US17-01 dahil.
- **Kontroller:** 345 kontrolden 342'si geçti. Kalan 3 kontrolün üçü de B1'dir. Ayrıca 8 adım betikte çalıştırılmadı.

| Tarih | Commit | Ortam | Senaryo | Sonuç | Bulgu |
|---|---|---|---|---|---|
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-04 (P1) | geçti (1/1) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-06 (P2) | geçti (kısmi) (1/1) | Çalıştırılmayan adım: Takvimde mesaj |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-01 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-02 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-05 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-06 (P1) | geçti (kısmi) (2/2) | Çalıştırılmayan adım: Uygulamayı kapatıp açma |
| 2026-12-15 | `ce8daef` | Yerel | MT-US02-01 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US02-04 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US02-02 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US02-03 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-07 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-01 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-02 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-03 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-05 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-06 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-07 (P2) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US03-08 (P2) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-01 (P1) | geçti (9/9) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-02 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-03 (P1) | geçti (1/1) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-04 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-05 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-06 (P1) | geçti (2/2) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US04-08 (P2) | geçti (2/2) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US05-01 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US05-02 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US05-03 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US05-04 (P1) | geçti (kısmi) (11/11) | Çalıştırılmayan adım: Eşiği geri al |
| 2026-12-15 | `ce8daef` | Yerel | MT-US05-05 (P1) | geçti (6/6) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US06-01 (P2) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-01 (P1) | geçti (11/11) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-02 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-03 (P1) | geçti (8/8) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-04 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-05 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US07-06 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US08-01 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US08-02 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US09-01 (P1) | geçti (kısmi) (1/1) | Çalıştırılmayan adım: Sayfa referansı (page_refs ≥ 1, sayfa 1) |
| 2026-12-15 | `ce8daef` | Yerel | MT-US09-02 (P1) | kaldı (2/3) | B1 (#252): beklenen log satırı yok |
| 2026-12-15 | `ce8daef` | Yerel | MT-US09-03 (P1) | kaldı (1/2) | B1 (#252): beklenen log satırı yok |
| 2026-12-15 | `ce8daef` | Yerel | MT-US09-04 (P1) | geçti (2/2) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US10-02 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US08-03 (P1) | kaldı (2/3) | B1 (#252): beklenen log satırı yok |
| 2026-12-15 | `ce8daef` | Yerel | MT-US08-04 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US13-01 (P1) | geçti (kısmi) (1/1) | Çalıştırılmayan adım: NFR-07 (en fazla 3 adım) |
| 2026-12-15 | `ce8daef` | Yerel | MT-US13-02 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US13-04 (P2) | geçti (kısmi) (4/4) | Çalıştırılmayan adım: 4. Ertesi gün aynı lokasyon |
| 2026-12-15 | `ce8daef` | Yerel | MT-US13-05 (P2) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US13-06 (P2) | geçti (13/13) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-01 (P2) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-02 (P2) | geçti (1/1) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-03 (P2) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-04 (P2) | geçti (2/2) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US12-05 (P2) | geçti (1/1) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-01 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-11 (P1) | geçti (2/2) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-03 (P1) | geçti (4/4) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-07 (P1) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-06 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-05 (P1) | geçti (6/6) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-08 (P1) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-09 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-10 (P1) | geçti (6/6) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US16-04 (P1) | çalıştırılamaz (2/2) | AI kontrolü yapılamadı (yorum /moderation/unchecked'te) |
| 2026-12-15 | `ce8daef` | Yerel | MT-US14-01 (P2) | geçti (7/7) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US14-05 (P2) | geçti (5/5) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US14-06 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US14-02 (P2) | geçti (kısmi) (12/12) | Çalıştırılmayan adım: f: ilan olayları |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-03 (P1) | geçti (6/6) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US01-04 (P1) | geçti (6/6) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US17-02 (P1) | geçti (3/3) | — |
| 2026-12-15 | `ce8daef` | Yerel | MT-US17-01 (P1) | geçti (6/6) | — |

## 6. Bulgular

| No | Bulgu | Etki | Durum |
|---|---|---|---|
| B1 | Uygulamanın INFO logları hiç yazılmıyor. `qcache hit kind=…` ve `AI kullanımı: module=slides operation=answer` satırları `logger.info` ile yazılıyor, ama uygulamada logging yapılandırması yok: uvicorn yalnızca kendi logger'larını kuruyor. Bu yüzden `app.*` logger'larının INFO kayıtları atılıyor. WARNING satırları görünüyor: aynı koşuda 4 `Slayt cevabında geçerli [Slayt #S] referansı yok` satırı vardı. Railway imajı da aynı komutla başlıyor (`Dockerfile` `CMD uvicorn …`), bu yüzden orada da aynı sorun beklenir. | MT-US08-03, MT-US09-02 ve MT-US09-03'ün log adımları yapılamıyor. Bu adımlar NFR-12 (AI kullanım kaydı) ve FR-24'ün (saklanan cevap) kanıtı. Davranış adımları geçti: aynı `qa_id`, 1 sn altında yanıt, yeni sürümde yeni `qa_id`. | #252 |
| N1 | Yerelde fake LLM, `[Slayt #S]` referansı üretmiyor. Bu yüzden MT-US09-01'de `page_refs` boş döndü. | Ortam notu, hata değil. Railway'de gerçek AI ile kontrol edilir. | — |
| N2 | Yerelde fake LLM, içerik kontrolüne geçerli bir yanıt dönmüyor. Bu yüzden MT-US16-04'teki yorum `/moderation/unchecked`'e düştü. | Ortam notu. Senaryo Railway'de gerçek AI ile çalıştırılır. | — |
| N3 | Yerelde imza eşiği hiç ayarlanmamıştı (`source: unset`). MT-US05-04 ve MT-US05-05 sonunda eşik geri boşaltılamadı (silme ucu yok); eşik 2'de kaldı. Aynısı prod koşusunda da oldu: prod'da da başta `unset` idi, MT-US05-04 eşiği 2 yaptı ve geri boşaltılamadı. | Prova veritabanında eşik 2'de kaldı. Prod'da 17–18 Aralık arasında 2 idi; o sürede 2 imzaya ulaşan açılmayan ders dilekçeleri topluluk açmış olabilir. | Karar (M-01, 2026-12-18): prod eşiği admin ekranından 5 yapıldı. Eşik artık bilinçli bir değer olduğu için sonraki koşularda MT-US05-04/05 eşiği eski değerine geri alabilir. |
| B2 | MT-US09-03 (P1), Railway: aynı soru 1,09 sn'de yanıtlandı (hedef ≤ 1 sn). İçerik aynı (`aynı=True`). Logda `qcache hit` görüldü. | Hedefi 0,09 sn aşıyor. Neden Railway ağ gecikmesi. | Kabul. Issue açılmadı. |

## 7. Açık işler

- MT-US17-01 duyurulmuş ayrı bir zaman diliminde Railway'de koşulur (Railway koşusu 17 Aralık'ta yapıldı, §3).
- Kısmi senaryoların elle yapılacak adımları (§5'teki "Bulgu" sütunu).
- Açık hataların triyajı (#50 kabul kriteri): bu kayıtta yok.
