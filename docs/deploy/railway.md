# Railway Deploy Rehberi (API)

> WBS-13.3 · #43 · ADR-0012 (#80, **henüz Proposed**). ADR kabul edilirken değişen bir karar olursa bu rehber de güncellenir.
> `TBD`: ekip kararı bekliyor. "Doğrulanacak": Railway'de ilk kurulumda kontrol edilecek.

## 1. Genel bakış

```
GitHub main ──merge──▶ CI (ci.yml) ──yeşil──▶ deploy.yml ──railway up──▶ Railway (production)
                                                                          ├─ api    (services/api/Dockerfile, EXTRAS=[ai])
                                                                          │    └─ volume: /data/chroma (Chroma)
                                                                          ├─ MySQL  (Railway MySQL)
                                                                          └─ web    (ayrı servis, TBD)
```

- Tek Railway projesi, tek `production` ortamı. Staging yok (ADR-0012 §1).
- Deploy'u GitHub Actions yapar (`.github/workflows/deploy.yml`). Yalnızca CI'ın `main`'de yeşil bulduğu commit deploy edilir.
- Migration'lar Railway'in pre-deploy komutuyla, yeni sürüm başlamadan önce çalışır (`services/api/railway.json`: `alembic upgrade head`).
- Secret'lar yalnızca Railway servis değişkenlerinde ve GitHub secret'larında durur, **asla repoda değil** (AGENTS.md altın kural 6).

## 2. Kim ne yapar

| Adım | Kim | Durum |
|---|---|---|
| Railway hesabı, **Hobby** planı, ödeme | Yusuf | |
| Railway usage limit ve uyarısı | Yusuf | |
| Üye davetleri (Cenk, Hamza) | Yusuf | |
| GitHub secret `RAILWAY_TOKEN` (proje token'ı) | Yusuf | |
| MySQL, API servisi, volume, değişkenler (§3–§5) | Cenk (davetten sonra) | |
| GitHub variable'ları (§6) | `TBD` (repo yönetici yetkisi gerekir) | |
| AI sağlayıcı limitleri (§9) | `TBD` (Claude/Gemini bölüşümü açık) | |
| Web servisi (§3.4) | Ayrı iş, `TBD` | |

## 3. Railway servisleri

### 3.1 MySQL
1. Projede **New → Database → MySQL**.
2. Sürüm: CI ve yerel ortam MySQL **8.4** kullanıyor. Railway'in sunduğu sürümü kontrol et; 8.x olmalı (ADR-0001). Doğrulanacak.
3. Karakter seti `utf8mb4`, collation `utf8mb4_0900_ai_ci` olmalı (yereldeki `docker-compose.yml` ile aynı). MySQL 8'in varsayılanı bu; ilk bağlantıda kontrol et:
   `SELECT @@character_set_server, @@collation_server;`

### 3.2 API servisi
1. **New → GitHub Repo →** `AI-Victims/hiveitu`.
2. **Settings → Source → Root Directory:** `services/api` (Railway `railway.json`'u burada bulur: Dockerfile ile build, pre-deploy migration, health check `/api/v1/health`).
3. **Settings → Source → auto-deploy: KAPALI.** Deploy'u `deploy.yml` yapar; ikisi açık olursa her merge'de iki deploy olur ve CI beklenmez.
4. **Region:** İstanbul'a en yakın bölge (NFR-03 gecikmesi). Seçilen bölgeyi buraya yaz: `TBD`.
5. **Replicas: 1.** Volume tek servise bağlanır; API tek instance çalışır (ADR-0012 §2.4).
6. **Networking → Generate Domain:** API'nin public adresi. Bu adres GitHub variable'ı `RAILWAY_API_URL` olur (§6).

### 3.3 Chroma volume
1. API servisine **volume** ekle. **Mount path: `/data/chroma`** (imajdaki `CHROMA_PATH` varsayılanı).
2. Boyut: `TBD` (ADR-0012 açık soru 6).
3. **Yazma izni kontrolü (ilk deploy'dan sonra mutlaka):** İmaj root olmayan `app` kullanıcısıyla (uid 10001) çalışır. Railway volume'u root olarak mount ediyorsa `app` yazamaz. Kontrol:
   ```bash
   railway ssh --service api   # ya da panelden servis shell'i
   id && ls -ld /data/chroma && touch /data/chroma/.yazma-testi && rm /data/chroma/.yazma-testi
   ```
   `Permission denied` alınırsa: #43'e not düş. Çözüm Dockerfile'da yapılır (süreç root olarak başlar, `/data/chroma`'yı `app`'e verir, sonra `app` kullanıcısına geçer). Volume'u root ile çalıştırarak geçiştirme.

### 3.4 Web servisi (`TBD`)
Ekip kararı: web uygulaması da Railway'de **ayrı bir servis** olacak. Bu, #43'ün kapsamında değil. Web servisi kurulunca:
- API'de `CORS_ORIGINS` ve `WEB_BASE_URL` web servisinin adresine ayarlanır (§4).
- Web build'inde `VITE_API_URL` = API'nin public adresi.
- Mobil: `EXPO_PUBLIC_API_URL` = API adresi, `EXPO_PUBLIC_WEB_URL` = web adresi (ADR-0003).

## 4. API servisinin değişkenleri

Railway → api → **Variables**. Gerçek değerler yalnızca burada durur.

| Değişken | Değer | Not |
|---|---|---|
| `ENV` | `prod` | |
| `EXTRAS` | `[ai]` | **Build argümanı.** Dockerfile'daki `ARG EXTRAS`'a Railway tarafından verilir (doğrulanacak: ilk build loglarında `pip install ".[ai]"` görünmeli). Boş kalırsa AI özellikleri olmayan hafif imaj çıkar. |
| `JWT_SECRET` | En az 32 bayt rastgele | `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Daha kısaysa API açılmaz (#67). Değiştirmek herkesin oturumunu düşürür (§10). |
| `DATABASE_URL` | `mysql+pymysql://${{MySQL.MYSQLUSER}}:${{MySQL.MYSQLPASSWORD}}@${{MySQL.MYSQLHOST}}:${{MySQL.MYSQLPORT}}/${{MySQL.MYSQLDATABASE}}` | Railway referans değişkenleri; servis adı `MySQL` değilse değiştir. Şema `mysql+pymysql://` olmalı (Railway'in hazır `MYSQL_URL`'i `mysql://` ile başlar, doğrudan kullanılamaz). Özel ağ (`*.railway.internal`) kullanılır. |
| `CORS_ORIGINS` | `["https://<web-adresi>"]` | **`TBD`** (web servisi, §3.4). JSON liste. |
| `WEB_BASE_URL` | `https://<web-adresi>` | **`TBD`.** #65 merge edilince zorunlu: prod'da https ve yerel olmayan bir adres değilse API açılmaz. Doğrulama e-postasındaki link bu adresi açar. |
| `BREVO_API_KEY` | Brevo anahtarı | Boşsa e-posta gönderilmez. |
| `EMAIL_FROM` | Doğrulanmış gönderici adresi | `TBD`: Brevo'da gönderici alan adı (ADR-0012 açık soru 8). |
| `LLM_PRIMARY_PROVIDER` | `anthropic` | **Elle kontrol et:** `fake` kalırsa prod sahte yanıt verir. #84 gelene kadar uygulama bunu engellemiyor. |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Claude Haiku 5.5 | ADR-0004. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Yedek sağlayıcı | ADR-0004. |
| `EMBEDDING_MODEL` | Ayarlama (imajdaki varsayılan) | Değiştirmek **yeniden build** gerektirir (§8). |
| `CHROMA_PATH` | Ayarlama (`/data/chroma`) | Volume'un mount path'iyle aynı olmalı. |

`PORT`'u Railway kendisi verir; ayarlama.

## 5. Migration

- Her deploy'da yeni sürüm başlamadan önce `alembic upgrade head` çalışır (`railway.json` → `preDeployCommand`).
- **Migration başarısız olursa** yeni sürüm başlamaz, eski sürüm çalışmaya devam eder (Railway davranışı, doğrulanacak). `deploy.yml`'ın health kontrolü bunu **yakalamaz** (§7). Railway → api → Deployments'ta son deploy'un durumuna bak.
- Eski sürüm migration sırasında hâlâ çalışır. Eski kodun kullandığı bir kolonu silen ya da yeniden adlandıran migration iki sürüme bölünür (ADR-0012 Consequences).

## 6. GitHub ayarları

Repo → Settings → Secrets and variables → Actions.

| Tür | Ad | Değer |
|---|---|---|
| Secret | `RAILWAY_TOKEN` | Railway proje token'ı (`production` ortamı). Yusuf. |
| Variable | `RAILWAY_API_SERVICE` | Railway'deki API servisinin adı (varsayılan `api`). |
| Variable | `RAILWAY_API_URL` | API'nin public adresi, sonda `/` yok (ör. `https://api-xxx.up.railway.app`). |
| Variable | `ENABLE_RAILWAY_DEPLOY` | `true`. **En son** girilir: Railway ve diğer değişkenler hazır olunca. |

## 7. İlk deploy ve her deploy sonrası kontrol

1. §3–§6 tamamlandı mı kontrol et (`ENABLE_RAILWAY_DEPLOY=true` en son).
2. GitHub → Actions → **Deploy API to Railway → Run workflow** (`main`). İlk deploy elle tetiklenir; `workflow_dispatch` yalnızca `main`'deki workflow ile çalışır.
3. Workflow'un üç job'u: **API değişti mi?** → **Railway Deploy** (`railway up --ci`, build logları) → **Deploy sonrası kontrol** (`/api/v1/health` 5 dk boyunca yoklanır, `"env":"prod"` beklenir).
4. Railway → api → **Deployments:** son deploy `Active` mi, pre-deploy (migration) logu temiz mi?
5. Volume yazma izni (§3.3), yalnızca ilk deploy'da.
6. `https://<api>/docs` açılıyor mu?

**Health kontrolünün sınırı:** `/api/v1/health`'teki `version` sabit (`0.1.0`). Kontrol, servisin ayakta ve `prod` olduğunu doğrular, yeni sürümün yayına girdiğini doğrulamaz. Düzeltmesi #88 (health'e commit SHA'sı).

Sonraki merge'lerde deploy otomatik: CI yeşilse ve `services/api/**` ya da `deploy.yml` değiştiyse.

## 8. Embedding modelini değiştirmek

İmaj modeli build sırasında indirir (`HF_HOME=/opt/hf`) ve çalışırken internetten model indirmez (`HF_HUB_OFFLINE=1`). Bu yüzden:
- Yalnızca Railway'de `EMBEDDING_MODEL`'i değiştirmek **yetmez**: yeni model imajda olmadığı için yüklenemez.
- Modeli değiştirmek için `services/api/Dockerfile`'daki `ARG EMBEDDING_MODEL` ve `app/core/config.py`'deki varsayılan birlikte değiştirilir (PR ile), imaj yeniden build edilir.
- Var olan Chroma verisi eski modelin vektörleriyle oluşturulmuştur; model değişince indeksin yeniden oluşturulması gerekir (ADR-0005).

## 9. Maliyet limitleri

- **Railway:** Hobby planı (yaklaşık 5 USD/ay, Project Plan v1.2 §1.1). Usage limit ve uyarı Yusuf'ta.
- **AI (NFR-12):** Toplam **20 USD/ay**, **%80'de uyarı**, sağlayıcı konsollarında (Anthropic, Google). Claude ve Gemini arasında bölüşüm `TBD`. Ayarlandıktan sonra ekran görüntüleri #43'ün PR'ına eklenir.
- Limit dolarsa R-17: AI dilekçe taslağı ve moderasyon çağrıları durur, doküman asistanı kayıtlı yanıtları vermeye devam eder (NFR-09).

## 10. Geri alma ve secret değişikliği

- **Geri alma:** Railway → api → Deployments → önceki deploy → **Redeploy**. Şema değiştiyse önce eski sürümün beklediği şemaya dön: `railway ssh --service api` → `alembic downgrade -1` (migration'lar geri alınabilir, ADR-0001). Sonra redeploy. Kim yapar: `TBD` (ADR-0012 açık soru 2).
- **`JWT_SECRET` değiştirmek** tüm access token'ları geçersiz kılar: kullanıcılar yeniden giriş yapar ya da refresh eder. Oturum süreleri (web 1 gün, mobil 30 gün) sunucudaki oturumlarla sağlanır (ADR-0007), secret'la değil.

## 11. Railway yetmezse

R-03 yedeği: [Render + Aiven MySQL](fallback-render-aiven.md). Demo için son çare yerel Docker (`docker compose up`).
