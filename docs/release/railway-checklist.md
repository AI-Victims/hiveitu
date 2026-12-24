# v1.0.0 Railway Kontrol Listesi

> **Issue:** #39 (Q-04) · **WBS:** WBS-13.4 · **Tarih:** 2026-12-24 · **Kontrol eden:** Yusuf Ensar Baştuğ (M-01)
>
> Ayarların anlamı ve beklenen değerleri [`docs/deploy/railway.md`](../deploy/railway.md)'dedir; burada yalnızca sürüm öncesi kontrolün sonucu yazılır.
> Gizli değerler (anahtar, parola) buraya yazılmaz, yalnızca "tanımlı" denir.
>
> **Durum:** ✅ kontrol edildi · ⏳ bekliyor · ❌ sorun var

## 1. Sürüm ve yayın

| No | Kontrol | Beklenen | Durum | Sonuç |
|---|---|---|---|---|
| 1.1 | API `/api/v1/health` | `status: ok`, `env: prod`, `version: 1.0.0` | ✅ | 2026-12-24 22:01: üçü de beklendiği gibi |
| 1.2 | API'nin `commit`'i | Sürüme giren son API değişikliğini içeriyor | ✅ | 2026-12-24 22:01: `a8ea008` (#505); sonrasında `main`'de API değişikliği yok |
| 1.3 | Web `/version.json` | Sürüme giren son web değişikliğini içeriyor | ✅ | 2026-12-24 22:01: `a8ea008` (#505); sonrasında `main`'de web değişikliği yok |
| 1.4 | `main`'in son CI ve "Deploy to Railway" çalışması | Yeşil | ✅ | 2026-12-24 22:03: `a8ea008`'de ikisi de yeşil |
| 1.5 | Railway → api ve web → Deployments | Son deploy `Active` | ✅ | 2026-12-24 22:25: `a8ea008` yayınından sonra ikisi de `Active` (M-01, panel) |

## 2. Migration

| No | Kontrol | Beklenen | Durum | Sonuç |
|---|---|---|---|---|
| 2.1 | Pre-deploy komutu ve healthcheck yolu | `alembic upgrade head`, `/api/v1/health` (`deploy.yml` her API deploy'unda denetler) | ✅ | 2026-12-24: `1.0.0` deploy'unda "Deploy ayarları kontrolü" yeşil |
| 2.2 | Son API deploy'unun pre-deploy logu | Alembic hatasız bitti | ✅ | 2026-12-24: hata yok (M-01, panel) |
| 2.3 | Canlı veritabanının migration'ı | Repodaki head: `31b3423e8918` | ✅ | 2026-12-24 17:03: canlıdan alınan kopyada `31b3423e8918`; sonrasında yeni migration yok |

## 3. Değişkenler ve gizli bilgiler

Railway → api → Variables. Değer yazılmaz, yalnızca tanımlı olduğu kontrol edilir.

| No | Değişken | Beklenen | Durum | Sonuç |
|---|---|---|---|---|
| 3.1 | `ENV` | `prod` | ✅ | 2026-12-24: canlı health yanıtında `env: prod` |
| 3.2 | `JWT_SECRET`, `DATABASE_URL`, `ANTHROPIC_API_KEY`, `BREVO_API_KEY` | Tanımlı | ✅ | 2026-12-24: dördü de tanımlı (M-01, panel) |
| 3.3 | `WEB_BASE_URL`, `CORS_ORIGINS` | Canlı web adresi | ✅ | 2026-12-24: ikisi de canlı web adresi (M-01, panel) |
| 3.4 | `LLM_PRIMARY_PROVIDER` | `anthropic` | ✅ | 2026-12-24: `anthropic` (M-01, panel) |
| 3.5 | `AI_MONTHLY_TOKEN_BUDGET` | Demo için yeterli (değeri Cenk belirler) | ✅ | 2026-12-24: 30.000.000 |
| 3.6 | `GEMINI_API_KEY` | Tanımlı değil (ADR-0012 §5.2) | ✅ | 2026-12-24: tanımlı değil (M-01, panel) |
| 3.7 | Repoda gizli bilgi | `.env` dosyası ve anahtar commit'lenmemiş | ✅ | 2026-12-24: yalnızca `.env.example` dosyaları var; bilinen anahtar biçimleri arandı, bulunmadı |

## 4. Güvenlik

| No | Kontrol | Beklenen | Durum | Sonuç |
|---|---|---|---|---|
| 4.1 | API `/docs`, `/redoc`, `/openapi.json` | 404 | ✅ | 2026-12-24: üçü de 404 |
| 4.2 | API güvenlik başlıkları | HSTS, `nosniff`, `X-Frame-Options`; `server: uvicorn` yok | ✅ | 2026-12-24: üç başlık da var; `server: railway-hikari` |
| 4.3 | Giriş yapmadan korunan bir uç | 401 | ✅ | 2026-12-24: `/api/v1/users/me` 401 |
| 4.4 | Girişsiz açılan dilekçe PDF'i bağlantısı (#500) | Bozuk bağlantı 404; bağlantı almak giriş ister (401) | ✅ | 2026-12-24 22:02: 404 ve 401 |

## 5. Veri

| No | Kontrol | Beklenen | Durum | Sonuç |
|---|---|---|---|---|
| 5.1 | Veritabanının kopyası (ADR-0012 §1) | Temizlikten önce alındı ve yerelde geri yüklendi | ✅ | 2026-12-24 17:03: 44 tablo, geçici bir MySQL 8.4'e yüklendi; kopya M-01'de |
| 5.2 | Test kalıntılarının temizliği | Bitti; kalanlar yazıldı | ✅ | 2026-12-24 18:09: M-05 yaptı, canlı web'de ve temizlikten önceki kopyayla karşılaştırılarak doğrulandı. 5 etkinlik iptal, 10 başlık ve 1 ilan kaldırıldı, 4 test hesabı daha askıda. Kalanlar: test dilekçeleri, MAT 103'teki 4 test duyurusu, BLG 411E'deki başlık 8, TMSG 428 ve PYZO 253 toplulukları, Regresyon Kulüpleri |
| 5.3 | Temizlikten sonra canlı kontrol | Demo hesabı, dersler, slaytlar ve asistan çalışıyor | ✅ | 2026-12-24 18:09: topluluk, etkinlik, ilan ve dilekçe sayfaları ile 3 slayt web'de açılıyor. 18:16: M-03 dersleri ve saha testi check-in'lerini yerinde gördü, asistana birkaç soru sordu; asistan her zamanki gibi cevap verdi (kendi hesabıyla). 18:58: M-05 demo hesabıyla girdi (iPhone, Expo Go), demo modunda Kimya-Metalurji Fakültesi'nde check-in yaptı; yeni rozet ekranı çıktı ve rozet Rozetlerim'de göründü |
| 5.4 | MySQL ve Chroma volume'larında yer | Yeterli boş yer var | ✅ | 2026-12-24: MySQL yaklaşık 450 MB / 5 GB, Chroma (api) yaklaşık 46 MB / 503 MB |
| 5.5 | Dilekçe PDF'inin yeni hâli (#500, #505) telefonda | Uygulamadan açılıyor, bilgiler doğru | ✅ | 2026-12-24 22:19: M-01'in iPhone'unda, Expo Go ve canlı API ile açıldı; ders, tarih, ad, e-posta ve imza sayısı dolu geldi. Safari "İndir"e basınca dosyayı doğrudan kaydetmiyor, PDF'i kendi görüntüleyicisinde açıyor |

Kopya kişisel veri içerir; repoya konmaz. Chroma'yı (slayt aramasını) kapsamaz.

## 6. Demo öncesi bilinenler

- Yedek AI sağlayıcısı yok: Claude'a ulaşılamazsa yeni soru ve dilekçe taslağı `503` döner, saklı cevaplar çalışmaya devam eder.
- Demo hesabında MED A (17 Aralık) ve Kimya-Metalurji Fakültesi (24 Aralık) rozetleri alınmış; bu iki yerde yeni rozet çıkmaz. MED C ve BBF boş, demodan önce oralarda check-in yapılmamalı (M-05, 2026-12-24).
- `[ai]` komutlu yeni cevap 10 sn'yi aşabilir: 24 Aralık'ta canlıda 5 istekten biri 11,45 sn sürdü. Düzeltmesi (#488) canlıda ölçülmediği için v1.0.0'a alınmadı (karar: M-01, 2026-12-24).
- Doğrulama e-postası İTÜ kutusunda Gereksiz klasörüne düşebilir (`docs/deploy/railway.md` §3.7).
- **Sorun çıkarsa geri alma:** Railway → servis → Deployments → önceki deploy → Redeploy (Yusuf; yedeği Cenk).
