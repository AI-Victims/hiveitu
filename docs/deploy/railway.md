# Railway Deploy Rehberi (API ve web)

> WBS-13.3 · #43 · ADR-0012 (#80; WBS-17.4 tasarım incelemesinde kabul edildi, 2026-12-18). ADR'deki bir karar değişirse bu rehber de güncellenir.

## 1. Genel bakış

```
GitHub main ──merge──▶ CI (ci.yml) ──yeşil──▶ deploy.yml ──railway up──▶ Railway (production)
                                                                          ├─ api    (services/api/Dockerfile, EXTRAS=[ai])
                                                                          │    └─ volume: /data/chroma (Chroma)
                                                                          ├─ MySQL  (Railway MySQL)
                                                                          └─ web    (apps/web/Dockerfile: Vite + Caddy; deploy.yml, §3.4)
```

- Tek Railway projesi, tek `production` ortamı. Staging yok (ADR-0012 §1).
- Deploy'u GitHub Actions yapar (`.github/workflows/deploy.yml`). Yalnızca CI'ın `main`'de yeşil bulduğu commit deploy edilir.
- Migration'lar Railway'in pre-deploy komutuyla, yeni sürüm başlamadan önce çalışır (`alembic upgrade head`; ayar panelde, §3.6).
- Secret'lar yalnızca Railway servis değişkenlerinde ve GitHub secret'larında durur, **asla repoda değil** (AGENTS.md altın kural 6).

## 2. Kim ne yapar

| Adım | Kim | Durum |
|---|---|---|
| Railway hesabı, **Hobby** planı, ödeme | Yusuf | |
| Railway usage limit ve uyarısı | Yusuf | |
| Üye davetleri (Cenk, Hamza) | Yusuf | |
| GitHub secret `RAILWAY_TOKEN` (proje token'ı) | Yusuf | |
| `WEB_BASE_URL` (§4): `deploy.yml`'dan önce | Yusuf | 2026-12-07 geçici API adresi; 2026-12-15 web adresi (#243) |
| MySQL, API servisi, volume, değişkenler (§3–§5) | Cenk (davetten sonra) | |
| GitHub variable'ları (§6) | Yusuf (repo yönetici yetkisi gerekir) | |
| Deploy ayarları: pre-deploy, health check, restart (§3.6) | Yusuf | 2026-12-07 girildi |
| AI sağlayıcı limitleri ve `AI_MONTHLY_TOKEN_BUDGET` (§4, §9) | Cenk (Anthropic; toplantı 2026-12-14). Prod'da Gemini anahtarı yok (ADR-0012 §5.2, tasarım incelemesi 2026-12-18) | 2026-12-15: `anthropic`, bütçe `4000000` |
| Web servisi (§3.4) ve API'de `CORS_ORIGINS` / `WEB_BASE_URL` (§4) | Yusuf (#243) | 2026-12-15 kuruldu; CORS doğrulandı |
| Brevo hesabı, gönderici, `BREVO_API_KEY` ve `EMAIL_FROM` (§3.7, §4) | Yusuf (#249) | 2026-12-16 kuruldu |
| Kırmızı deploy kontrolünü takip ve geri alma (§10) | Yusuf, yedeği Cenk (ADR-0012 §3.5, tasarım incelemesi 2026-12-18) | |

## 3. Railway servisleri

### 3.1 MySQL
1. Projede **New → Database → MySQL**.
2. Sürüm: CI ve yerel ortam MySQL **8.4** kullanıyor; 8.x olmalı (ADR-0001). Railway'in `mysql:8` imajı 2026-12-06'da **8.4.13** çıktı ✅.
3. Karakter seti `utf8mb4`, collation `utf8mb4_0900_ai_ci` olmalı (yereldeki `docker-compose.yml` ile aynı). MySQL 8'in varsayılanı bu; ilk bağlantıda kontrol et:
   `SELECT @@character_set_server, @@collation_server;`
   2026-12-06: sunucu ve `railway` veritabanı `utf8mb4` / `utf8mb4_0900_ai_ci` ✅.

### 3.2 API servisi
1. **New → Empty Service**, adı **`api`**. GitHub repo'ya **bağlanmaz**: kod her zaman CLI ile `services/api` klasöründen yüklenir (`railway up`; ilk deploy elle, sonrakiler `deploy.yml` ile). Bu yüzden Railway'de Root Directory ve auto-deploy ayarı yoktur; her merge'de çift deploy riski de yoktur. Pre-deploy migration, health check ve restart ayarları panelde girilir (§3.6). Railway bu serviste `railway.json`'ı uygulamadığı için dosya kaldırıldı (#103).
2. **Region:** **EU West** (`europe-west4`, Hollanda). İstanbul'a en yakın seçenek (NFR-03 gecikmesi).
3. **Replicas: 1.** Volume tek servise bağlanır; API tek instance çalışır (ADR-0012 §2.4).
4. **Networking → Generate Domain**, **hedef port `8080`**. Railway servise `PORT=8080` verir ve imaj bu portu dinler (`${PORT:-8000}`). Hedef port başka olursa deploy `Active` görünür ama domain `502 Application failed to respond` döner. `PORT` değişkenini elle ayarlama.
5. Adres: `https://api-production-fbd71ded.up.railway.app`. Bu adres GitHub variable'ı `RAILWAY_API_URL` olur (§6).
6. Panel değişiklikleri hemen uygulanmaz: proje sayfasındaki **"Apply changes"** ile onayla. Uygulanmamış bir servis CLI'da görünmez (`railway link` → "Service not found").

### 3.3 Chroma volume
1. API servisine **volume** ekle. **Mount path: `/data/chroma`** (imajdaki `CHROMA_PATH` varsayılanı).
2. Boyut: **500 MB** (Hobby varsayılanı). Yetmezse büyütülür (ADR-0012 açık soru 6).
3. **Yazma izni kontrolü (ilk deploy'dan sonra mutlaka):** İmaj root olmayan `app` kullanıcısıyla (uid 10001) çalışır. Railway volume'u root olarak mount ediyorsa `app` yazamaz. **Dikkat:** `railway ssh` oturumu **root** olarak açılır; orada `touch` çalışması `app`'in yazabildiğini göstermez. Testi uid 10001 ile yap:
   ```bash
   railway ssh --service api   # ya da panelden servis shell'i
   grep Uid /proc/1/status && ls -ld /data/chroma
   python -c "import os;os.setgid(10001);os.setuid(10001);p='/data/chroma/.yazma-testi';open(p,'w').close();os.remove(p);print('OK')"
   ```
   **2026-12-06 sonucu:** Railway volume'u `root:root 755` olarak mount ediyor; ilk deploy'da `app` yazamadı (`Permission denied`). Düzeltme (`eb68f63`): imajın entrypoint'i (`/usr/local/bin/hiveitu-entrypoint`) root olarak başlar, `/data/chroma`'da `app`'e ait olmayanları `app`'e verir ve komutu `setpriv` ile `app` kullanıcısına geçerek çalıştırır. `alembic` gibi komutlar da bu yoldan `app` olarak çalışır (yerelde doğrulandı; Railway'in pre-deploy komutunun entrypoint'ten geçtiği doğrulanmadı). Yeniden deploy sonrası: süreç uid 10001, `/data/chroma` `app:app`, uid 10001 ile yazma ✅.
   Yine `Permission denied` alınırsa entrypoint atlanmış olabilir (ör. Railway'de özel bir start komutu ya da `RAILWAY_RUN_UID`): Dockerfile'daki `ENTRYPOINT`'e ve servis ayarlarına bak. Volume'u root ile çalıştırarak (`RAILWAY_RUN_UID=0`) geçiştirme.

### 3.4 Web servisi (#243)
Web uygulaması aynı projede ve aynı `production` ortamında **ayrı bir servis** (ADR-0012 §2.5). İmaj `apps/web/Dockerfile`: Vite build'i ve onu sunan Caddy (`apps/web/Caddyfile`). Railway'in statik site desteği kullanılmaz: web, workspace paketlerine (`@hiveitu/shared`, `@hiveitu/tokens`) bağlı ve build bağlamı repo kökü; Railpack kökü kendi başına doğru build edemiyor (§7, 2026-12-07). Dockerfile ile yerelde ve Railway'de aynı imaj çalışır (R-03).

1. **New → Empty Service**, adı **`web`**. API gibi GitHub repo'ya **bağlanmaz**: kod CLI ile **repo kökünden** yüklenir (adım 5).
2. **Region:** EU West (`europe-west4`), API ile aynı. **Replicas: 1.**
3. **Variables** (web servisi):

   | Değişken | Değer | Not |
   |---|---|---|
   | `RAILWAY_DOCKERFILE_PATH` | `apps/web/Dockerfile` | Kök yüklendiği için Dockerfile'ın yeri Railway'e söylenir. |
   | `VITE_API_URL` | `https://api-production-fbd71ded.up.railway.app` | **Build argümanı:** build sırasında koda gömülür; değişince yeniden build (redeploy) gerekir. Boşsa build durur. Sonda `/` yok. |
   | `GIT_SHA` | `deploy.yml` yazar; elle deploy'da `git rev-parse HEAD` | Build argümanı; `/version.json`'da `commit` olarak döner. Boşsa `null`. |

   `PORT`'u Railway verir; ayarlama. Bu servisin sırrı yok: buradaki her şey tarayıcıya giden koda gömülür.
4. **Settings → Deploy → Healthcheck Path:** `/healthz` (Caddy cevaplar; API'ye bağlı değil). **Her web deploy'unda otomatik kontrol** (#312): `deploy.yml`'deki "Web deploy ayarlarını kontrol et" adımı son web deploy'unun kaydında (`meta.serviceManifest.deploy.healthcheckPath`) bu yolu arar; yoksa ya da farklıysa kırmızı olur. Beklenen değer o adımın `env`'inde; burada değişirse orası da değişir.
5. **İlk deploy ya da yedek yol (CLI), repo kökünde, güncel `main`'den:** branch'ten deploy, prod'a merge edilmemiş kod koyar.
   ```bash
   git switch main && git pull
   railway link              # proje hiveitu, ortam production, servis web
   railway variable set "GIT_SHA=$(git rev-parse HEAD)" --service web --skip-deploys
   railway up . --path-as-root --service web --ci
   ```
   `railway up` `.gitignore`'daki dosyaları (`node_modules`, `.env`) yüklemez. Sonraki deploy'lar otomatik: `deploy.yml` web'in yolları değişince aynı iki komutu çalıştırır (§7). Elle deploy yalnızca Actions çalışmıyorsa gerekir; tercihen **Run workflow** → `web`.
6. **Networking → Generate Domain**, hedef port **`8080`** (Railway'in verdiği `PORT`; imaj da varsayılan olarak 8080'i dinler). Adres: `https://web-production-3dcf5077.up.railway.app` (2026-12-15).
7. **API'yi web'e bağla** (§4): `CORS_ORIGINS=["https://web-production-3dcf5077.up.railway.app"]` ve `WEB_BASE_URL=https://web-production-3dcf5077.up.railway.app`, ardından API'yi redeploy et (değişken değişikliği yeni deploy başlatır).
8. **Otomatik deploy için GitHub değişkeni:** GitHub → Settings → Secrets and variables → Actions → Variables: `RAILWAY_WEB_URL` = web adresi (sonda `/` yok). `deploy.yml` prod'daki web commit'ini ve deploy sonrası kontrolü bu adresten okur; yoksa web her çalışmada deploy edilir ve kontrol kırmızı olur. Servisin adı `web` değilse `RAILWAY_WEB_SERVICE` de ayarlanır.
9. **Kontrol:**
   - `https://web-production-3dcf5077.up.railway.app/healthz` → `ok`; `/version.json` → deploy edilen commit.
   - Başlıklar: `curl -I https://web-production-3dcf5077.up.railway.app/embed/courses` yanıtında `Content-Security-Policy: frame-ancestors 'self'` ve `X-Frame-Options: SAMEORIGIN` var (#311; Caddy her yola gönderir, dış site sayfayı iframe'e gömemez; mobil WebView üst düzey açtığı için etkilenmez).
   - `https://web-production-3dcf5077.up.railway.app/auth/login` doğrudan açılıyor (SPA fallback; 404 değil).
   - Giriş yayındaki API ile çalışıyor; tarayıcı konsolunda CORS hatası yok.
   - Doğrulama e-postasındaki link (`WEB_BASE_URL/verify-email?token=…`) web'in doğrulama sayfasını açıyor.
10. **Mobil:** `EXPO_PUBLIC_API_URL` = API adresi, `EXPO_PUBLIC_WEB_URL` = web adresi (ADR-0003).

Yerelde aynı imaj:
```bash
docker build -f apps/web/Dockerfile --build-arg VITE_API_URL=http://localhost:8000 -t hiveitu-web .
docker run --rm -p 8080:8080 hiveitu-web   # http://localhost:8080
```

### 3.5 `railway ssh` kurulumu
- Railway hesabına bir SSH açık anahtarı kayıtlı olmalı: `railway ssh keys github` (GitHub'da anahtar varsa) ya da `railway ssh keys add --key ~/.ssh/id_ed25519.pub`. Bilgisayarda anahtar yoksa önce `ssh-keygen -t ed25519`.
- İlk bağlantıda `Host key verification failed` alınırsa `ssh.railway.com`'un host anahtarı henüz `known_hosts`'ta yoktur. Bir kez etkileşimli `railway ssh --service api` ile bağlanıp anahtarı onayla.
- Oturum container'da **root** olarak açılır (uygulama süreci ise `app`).
- Oturumda imajın `PATH`'i yok: düz `python` sistem Python'unu açar ve `ModuleNotFoundError: No module named 'sqlalchemy'` verir. Uygulama paketleri için **`/opt/venv/bin/python`** kullan (ör. `/opt/venv/bin/python - <<'EOF' … EOF`). Ortam değişkenleri (`DATABASE_URL` vb.) oturumda tanımlı.

### 3.6 Deploy ayarları: panel tek kaynak (#103)
API servisinin deploy ayarları **yalnızca Railway panelinde** durur; repoda bunlara karşılık gelen bir dosya yok. Railway → api → **Settings**:

| Ayar | Değer | Neden |
|---|---|---|
| Deploy → **Pre-deploy Command** | `alembic upgrade head` | Migration yeni sürüm başlamadan önce, ayrı bir container'da çalışır (§5). |
| Deploy → **Healthcheck Path** | `/api/v1/health` | Railway, yeni sürüm bu adreste 2xx dönene kadar trafiği eski sürümde tutar (varsayılan zaman aşımı 300 sn). |
| Deploy → **Restart Policy** | `On Failure`, en çok 10 deneme | Çöken süreç yeniden başlatılır. |

Builder ayrıca girilmez: Railway `services/api/Dockerfile`'ı kendisi algılar ("Automatically Detected"). Değişiklikten sonra proje sayfasında **Apply changes** (§3.2).

**Neden dosya değil:** Railway'in Config as Code'u (`railway.json` / `railway.toml`) kullanımdan kalkıyor: *"Config as Code is deprecated"*, onu zaten kullanan servislerde 2027-01-01'e kadar çalışıyor ve *"New services cannot opt into Config as Code"* ([Railway: Config as Code](https://docs.railway.com/guides/config-as-code)). `api` servisi 2026-12-06'da kuruldu; Railway `services/api/railway.json`'ı okudu ama uygulamadı (deployment `1f88f4b4`: `preDeployCommand` ve `healthcheckPath` `null`). Bu yüzden ilk deploy'larda migration hiç çalışmadı (§5). Dosya #103'te kaldırıldı. Panel ayarı unutulursa diye migration container açılırken de çalışıyor (#114).

**Karar: panel kalır, CI kontrol eder (#115, seçenek A; M-05 ve M-01, 2026-12-11).** Railway'in Config as Code'un yerine önerdiği Infrastructure as Code (`.railway/railway.ts`, `railway config pull|plan|apply`) şimdilik kullanılmıyor:
- Yeni bir npm paketi (`railway`) ve Action (`railwayapp/config`) gerektiriyor (AGENTS.md §1.9).
- Dosya bütün projeyi tanımlıyor: MySQL ve Chroma volume'u da. Dosyadan çıkarılan kaynak `apply`'da siliniyor; yanlış bir düzenleme prod verisini silebilir.
- Restart policy IaC belgelerinde geçmiyor.
- Tek servis ve beş kişilik ekip için kazanç küçük. 2027-01-01 tarihi bizi bağlamıyor: `api` Config as Code'u hiç kullanmadı.

Bunun yerine `deploy.yml` her deploy'dan sonra aşağıdaki 1. kontrolü otomatik yapıyor. **B denemesi** 25 Aralık sürümünden sonra yapılacak: biri yerelde `railway config pull` ve `railway config plan` çalıştırır, dosyayı **repoya yazmadan** panelle farkı, restart policy'nin ve MySQL ile volume'un dosyada nasıl göründüğünü inceler. IaC'ye geçip geçmemeye o çıktıya bakarak karar verilir (#115).

**Kontrol** (bir ayar değiştiğinde ya da servis yeniden kurulduğunda):
1. `railway deployment list --service api --json` → ilk kaydın `meta.serviceManifest.deploy` alanında `preDeployCommand` = `["alembic upgrade head"]` ve `healthcheckPath` = `/api/v1/health` olmalı (`null` değil). **Her deploy'da otomatik** (#115): `deploy.yml`'deki "Deploy ayarlarını kontrol et" adımı biri eksikse ya da farklıysa kırmızı olur. Beklenen değerler o adımın `env`'inde; yukarıdaki tabloda bir değer değişirse orası da değişir.
2. Son deploy'un logunda pre-deploy adımı görünmeli (alembic başlıyor). Adım hiç yoksa ayar uygulanmamıştır.
3. Migration içeren bir deploy'dan sonra: `railway ssh --service api -- alembic current` repodaki head'i göstermeli (`alembic heads`). Health kontrolü DB'ye dokunmadığı için bunu yakalamaz (§7).

### 3.7 E-posta: Brevo (#249)
Doğrulama e-postaları Brevo'nun HTTP API'siyle gider (`services/api/app/modules/auth/email.py`). `BREVO_API_KEY` boşsa prod'da e-posta gönderilmez. Kayıt yine olur (201, `verification_email_sent: false`); doğrulama e-postasını yeniden göndermek 503 `EMAIL_SERVICE_UNAVAILABLE` döner.

- **Hesap:** Yusuf'ta, ücretsiz plan. Ücretsiz plan **günde 300 e-posta** gönderir ([Brevo: plan karşılaştırması](https://www.brevo.com/pricing/see-all-features/)); kota Brevo ana sayfasındaki "Your plan usage" kutusunda görünür. Regresyon, saha testi ve demo için yeter. Kayıt ve "yeniden gönder" için istek sınırı #86'da.
- **Gönderici:** `HiveITU <hiveitu.noreply@gmail.com>`. Proje için açılmış bir Gmail adresi; Brevo'da tek adres olarak, adrese gelen 6 haneli kodla doğrulandı ([Brevo: Create a new sender](https://help.brevo.com/hc/en-us/articles/208836149-Create-a-new-sender-From-name-and-From-email)). Gmail hesabının kurtarma bilgileri de Yusuf'ta.
  - **Neden alan adı değil:** Bizde alan adı yok (koddaki varsayılan `no-reply@hiveitu.app` bize ait değil). `itu.edu.tr` adına gönderim olmaz: DNS'i bizde değil, İTÜ'nün kendi SPF/DKIM/DMARC kontrolünden geçmez.
  - **Bilinen risk:** Brevo ücretsiz adresleri önermiyor ([kaynak](https://help.brevo.com/hc/en-us/articles/4410613910418)); panelde gönderici satırında DKIM "Default" ve DMARC "Freemail domain is not recommended" uyarıları var. İTÜ kutusundaki sonuç (2026-12-16, Furkan'ın yeni kaydı): e-posta teslim edildi ama **Gereksiz (spam) klasörüne düştü**. Brevo logunda 3 gönderim de "Delivered". Token'la `POST /api/v1/auth/verify-email` 200 döndü. Logda linke tıklamalar 1 saniye arayla çift görünüyor; büyük ihtimalle Outlook'un link tarayıcısı. Doğrulama şifre de istediği için linkin önceden açılması hesabı doğrulamaz. Test dönemi için kabul edildi; kullanıcılara "spam klasörüne de bakın" denir.
  - **Alan adı (ADR-0012 açık soru 9):** **alınmıyor** (tasarım incelemesi, 2026-12-18); doğrulanmış Gmail göndericisi kalır ve spam riski yukarıdaki gibi kabul edilir. İleride alınırsa alan adı Brevo'da doğrulanır (Settings → Senders, Domains, IPs → Domains: Brevo kodu, DKIM, DMARC kayıtları) ve yalnızca `EMAIL_FROM` değişir.
- **Anahtar:** `hiveitu-prod-api`, **Restricted**: yalnızca *Transactional email: All*, diğer her şey *None*. Süresi 2027-12-15'te ya da **90 gün hiç kullanılmazsa** dolar; dolarsa yeni anahtar oluşturulup Railway'e girilir. Anahtar yalnızca Railway panelinde (api → Variables) durur; komut satırına, repoya ya da gruba yazılmaz.
- **Yeniden kurulum sırası:** Brevo'da telefon doğrulaması (yoksa gönderim açılmaz) → gönderici doğrulama → anahtar (yukarıdaki izinlerle) → Railway'de `EMAIL_FROM` (`railway variable set EMAIL_FROM=… --service api --skip-deploys`) → panelde `BREVO_API_KEY` ve deploy.

**Kontrol:** Doğrulanmamış bir İTÜ hesabıyla kayıt ya da `POST /api/v1/auth/resend-verification` → e-posta İTÜ kutusuna ya da Gereksiz (spam) klasörüne gelmeli. Önce iki beklenen durumu ele:
- **Hesap zaten doğrulanmışsa** ya da son 60 saniyede e-posta gönderildiyse `resend-verification` yine 202 döner ama e-posta göndermez. Bilinçli: yanıt hesabın durumunu belli etmez.
- **429 `TOO_MANY_REQUESTS`:** aynı adrese saatte en fazla 3 kayıt ve 3 yeniden gönderme isteği (#86). Yanıttaki `Retry-After` kadar beklenir; arıza değildir.

Bunlar değilse ve e-posta hiçbir klasörde yoksa:
1. API logunda `E-posta servisi <kod> döndü` ya da `E-posta servisine ulaşılamadı` var mı? `401` anahtarı, `400` genelde göndericiyi gösterir.
2. Brevo → **Transactional → Logs**: e-posta Brevo'ya ulaştı mı, "Delivered", "Soft/Hard bounce" ya da "Blocked" mı?
3. Brevo → Settings → **Security → Authorized IPs** açıksa Railway'in değişken IP'leri reddedilir; kapalı kalmalı.
4. Günlük 300 dolduysa ertesi güne kadar gönderim durur.

## 4. API servisinin değişkenleri

Railway → api → **Variables**. Gerçek değerler yalnızca burada durur.

| Değişken | Değer | Not |
|---|---|---|
| `ENV` | `prod` | |
| `EXTRAS` | `[ai]` | **Build argümanı.** Dockerfile'daki `ARG EXTRAS`'a Railway tarafından verilir (2026-12-06'da doğrulandı: build logunda `pip install ".[ai]"` ve torch `+cpu`, `nvidia-` paketi yok). Boş kalırsa AI özellikleri olmayan hafif imaj çıkar. |
| `JWT_SECRET` | En az 32 bayt rastgele | `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Daha kısaysa API açılmaz (#67). Değiştirmek herkesin oturumunu düşürür (§10). |
| `DATABASE_URL` | `mysql+pymysql://${{MySQL.MYSQLUSER}}:${{MySQL.MYSQLPASSWORD}}@${{MySQL.MYSQLHOST}}:${{MySQL.MYSQLPORT}}/${{MySQL.MYSQLDATABASE}}` | Railway referans değişkenleri; servis adı `MySQL` değilse değiştir. Şema `mysql+pymysql://` olmalı (Railway'in hazır `MYSQL_URL`'i `mysql://` ile başlar, doğrudan kullanılamaz). Özel ağ (`*.railway.internal`) kullanılır. |
| `CORS_ORIGINS` | `["https://web-production-3dcf5077.up.railway.app"]` | Web servisinin adresi (§3.4, #243). JSON liste. Eksikse tarayıcı API isteklerini CORS hatasıyla keser. |
| `WEB_BASE_URL` | `https://web-production-3dcf5077.up.railway.app` (§3.4, #243). Web servisi kurulana kadar API'nin kendi adresiydi (`https://api-production-fbd71ded.up.railway.app`). | **Zorunlu (#65 `main`'de):** prod'da https ve yerel olmayan bir adres değilse API **ve pre-deploy migration** açılmaz. Eksikse Railway eski sürümü çalıştırmaya devam eder ve health kontrolü yine `ok` döner; hata sessiz kalır (§7). Doğrulama e-postasındaki link (`WEB_BASE_URL/verify-email?token=…`) bu adresi açar. `BREVO_API_KEY` boşken e-posta gönderilmez. |
| `BREVO_API_KEY` | Brevo anahtarı (§3.7); yalnızca panelden girilir | Boşsa e-posta gönderilmez. 90 gün kullanılmazsa Brevo anahtarı kapatır. |
| `EMAIL_FROM` | `hiveitu.noreply@gmail.com` (§3.7) | Brevo'da doğrulanmış gönderici olmalı. Gönderen adı kodda sabit: "HiveITU". |
| `LLM_PRIMARY_PROVIDER` | `anthropic` (2026-12-15'ten beri) | **Zorunlu (#246):** prod'da `fake` ya da boşsa (varsayılan `fake`) API **ve pre-deploy migration** açılmaz; deploy "Pre-deploy command failed" ile düşer (§7.1). Böylece prod kullanıcıya sahte AI metni dönmez (#84). |
| `AI_MONTHLY_TOKEN_BUDGET` | `4000000` (2026-12-15; test ve regresyon dönemi) | **Zorunlu (#246):** prod'da boşsa API ve pre-deploy migration açılmaz (§7.1). Bu UTC ayında bütün modüllerin girdi + çıktı token toplamıyla karşılaştırılır; `fake` kayıtları sayılmaz. Dolunca ücretli AI çağrılarının hepsi durur (#244, ADR-0013 §3.4): dilekçe taslağı ve yeni slayt soruları `503 LLM_UNAVAILABLE` döner, moderasyon kontrolleri `unchecked` kalır; saklı cevaplar ve "slaytlarda yok" cevabı dönmeye devam eder. Bugünkü değer, toplantıdaki varsayımla (bütün token'lar ortalama 0,50 USD/MTok) yaklaşık 2 USD, yani konsoldaki 20 USD sınırının yaklaşık %10'u; gerçek harcama Anthropic konsolundan izlenir. Demodan önce 30–40M'ye çıkarılır. Değeri Cenk ayarlar (toplantı 2026-12-14; §9). |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Claude Haiku 5.5 | ADR-0004. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | **Prod'da tanımlı değil** (ADR-0012 §5.2, tasarım incelemesi 2026-12-18) | ADR-0004'teki yedek sağlayıcı. Anahtar boşken yedek ağa çıkmadan hata verir; Claude hata verirse istek `503 LLM_UNAVAILABLE` ile biter, moderasyon kontrolü `unchecked` kalır. Anahtar eklenirse kod değişikliği gerekmez. |
| `EMBEDDING_MODEL` | Ayarlama (imajdaki varsayılan) | Değiştirmek **yeniden build** gerektirir (§8). |
| `OMP_NUM_THREADS` | `2` (2026-12-20'den beri) | Embedding'in (torch) iş parçacığı sayısı. Torch konteynerin CPU sınırını değil sunucunun çekirdek sayısını görür: değişken yokken 3 vCPU'da 48 iş parçacığı açılıyor ve tek bir embedding yaklaşık 18 sn sürüyordu; `2` ile yaklaşık 20 ms (#376, NFR-04). Değişken silinirse kod, sayıyı konteynerin CPU sınırından (`/sys/fs/cgroup/cpu.max`) kendisi ayarlar; tanımlıysa bu değer geçerlidir. CPU sınırından büyük bir değer verme. |
| `CHROMA_PATH` | Ayarlama (`/data/chroma`) | Volume'un mount path'iyle aynı olmalı. |
| `MIGRATE_ON_START` | Boş (kapalı); pre-deploy ayarı kaybolursa `true` | `true` iken container açılırken, uygulamadan önce `alembic upgrade head` çalışır (#114). Pre-deploy ayarına yedektir (§5). Pre-deploy ayarı çalıştığı sürece kapalı kalır (M-01 ile karar, 2026-12-10). Yalnızca tam olarak `true` açar. |
| `GIT_SHA` | **Elle girme** | `deploy.yml` her deploy'dan önce deploy edilen commit'i yazar (`--skip-deploys`); build argümanı olarak imaja **`BUILD_GIT_SHA`** adıyla gömülür, health `commit` alanında döner (#88, §7). `BUILD_GIT_SHA` adında servis değişkeni **açma**: çalışma anında imajdakini ezer. |

`PORT`'u Railway kendisi verir; ayarlama.

## 5. Migration

- Her deploy'da yeni sürüm başlamadan önce `alembic upgrade head` çalışır (paneldeki **Pre-deploy Command**, §3.6).
- **Düzeltme (#103):** 2026-12-06 ve 2026-12-07'deki ilk deploy'larda pre-deploy adımı **hiç çalışmadı**; Railway `railway.json`'ı uygulamadı (§3.6). Daha önce burada yazan "pre-deploy adımı hatasız geçti" notu yanlıştı. Prod veritabanı boş kaldı ve 2026-12-07'de `alembic upgrade head` elle çalıştırıldı (#43). Ayar panele girildikten sonraki ilk deploy'da (`e5ab2828`) pre-deploy ayrı bir container'da çalıştı; veritabanı zaten head'de olduğu için migration uygulanmadı.
- **Migration başarısız olursa** yeni sürüm başlamaz, eski sürüm çalışmaya devam eder (Railway davranışı; prod'da bilinçli olarak denenmedi). `deploy.yml`'ın health kontrolü bunu **yakalamaz** (§7). Railway → api → Deployments'ta son deploy'un durumuna bak.
- Eski sürüm migration sırasında hâlâ çalışır. Eski kodun kullandığı bir kolonu silen ya da yeniden adlandıran migration iki sürüme bölünür (ADR-0012 Consequences).
- **Açılışta migration (yedek, #114; prod'da şimdilik kapalı, §4):** `MIGRATE_ON_START=true` iken imajın entrypoint'i, uygulamadan önce `alembic upgrade head` çalıştırır (`app` kullanıcısıyla, uid 10001). Pre-deploy ayarı panelden silinse ya da servis yeniden kurulurken unutulsa da migration atlanmaz.
  - Pre-deploy zaten çalıştırdıysa ikinci çalıştırma bir şey yapmaz (DB head'de).
  - Migration her container açılışında çalışır (restart ve taşıma dahil), yani açılış veritabanına bağlı olur. Veritabanı henüz hazır değilse 5 sn arayla en çok 5 kez denenir.
  - Beşi de başarısız olursa container açılmaz. **Deploy sırasında** healthcheck ayarı panelde olduğu için Railway eski sürümle devam eder. Deploy logunda alembic hatasına bak.
  - **Deploy dışı bir restart'ta** (çökme, Railway'in container'ı taşıması) dönülecek eski sürüm yoktur. Restart Policy (`On Failure`, 10 deneme) da tükenirse API, veritabanı geri gelse bile elle yeniden başlatılana kadar kapalı kalır: Railway → api → Deployments → **Restart**.
  - Tek API instance'ı olduğu için iki container aynı anda migrate etmez (ADR-0012 §2.4). Replica sayısı artarsa bu yol yeniden değerlendirilir.
  - Yerelde (`docker compose`) ve CI'da kapalıdır; açmak için `.env`'de `MIGRATE_ON_START=true`.

## 6. GitHub ayarları

Repo → Settings → Secrets and variables → Actions.

| Tür | Ad | Değer |
|---|---|---|
| Secret | `RAILWAY_TOKEN` | Railway proje token'ı (`production` ortamı). Yusuf. |
| Variable | `RAILWAY_API_SERVICE` | Railway'deki API servisinin adı (varsayılan `api`). |
| Variable | `RAILWAY_API_URL` | API'nin public adresi, sonda `/` yok (ör. `https://api-xxx.up.railway.app`). |
| Variable | `RAILWAY_WEB_SERVICE` | Railway'deki web servisinin adı (varsayılan `web`). |
| Variable | `RAILWAY_WEB_URL` | Web'in public adresi, sonda `/` yok (§3.4). `verify-web` `/version.json`'ı buradan okur. |
| Variable | `ENABLE_RAILWAY_DEPLOY` | `true`. **En son** girilir: Railway ve diğer değişkenler hazır olunca. |

## 7. İlk deploy ve her deploy sonrası kontrol

1. §3–§6 tamamlandı mı kontrol et: özellikle `WEB_BASE_URL` (§4; yoksa `main`'in deploy'u sessizce başarısız olur) ve en son `ENABLE_RAILWAY_DEPLOY=true`.
2. **İlk deploy (CLI):** `railway login` → `cd services/api && railway link` (proje `hiveitu`, ortam `production`, servis `api`) → `railway up . --path-as-root --service api --ci`. `railway link`'i `services/api` içinde yap: repo kökünde bağlanırsa kök yüklenir ve Railpack onu Node projesi sanıp build'i düşürür (2026-12-07). 2026-12-06'daki ilk deploy, `deploy.yml` henüz `main`'de olmadığı için böyle yapıldı (#87).
   Sonraki elle deploy'lar: GitHub → Actions → **Deploy to Railway → Run workflow** (`main`); servis seçilir: `all`, `api` ya da `web`. `workflow_dispatch` yalnızca `main`'deki workflow ile çalışır.
3. Workflow'un API job'ları: **API ya da web değişti mi?** (her servis için ayrı karar; API'de prod'daki commit health'ten okunur, `<prod>..<hedef>` aralığına bakılır; aşağıya bak) → **Railway Deploy** (önce `GIT_SHA` servis değişkenine deploy edilen commit yazılır, sonra `railway up . --path-as-root --ci`, build logları) → paralel iki kontrol: **Deploy ayarları kontrolü** (yeni deploy'un pre-deploy komutu ve healthcheck yolu §3.6'daki değerler mi; #115) ve **Deploy sonrası kontrol** (`/api/v1/health` 10 dk boyunca yoklanır; `"env":"prod"` ve `commit` = deploy edilen SHA beklenir, #88).
   Web job'ları (#243): **Railway Deploy: web** (`GIT_SHA` web servisine yazılır, sonra repo kökünden `railway up`) → paralel iki kontrol: **Web deploy ayarları kontrolü** (yeni web deploy'unun healthcheck yolu §3.4'teki `/healthz` mi; #312) ve **Deploy sonrası kontrol (web /version.json)** (10 dk; `commit` = deploy edilen SHA). API de değiştiyse web, API'nin deploy sonrası kontrolü geçtikten sonra deploy edilir: yeni ekran, kullandığı uçtan önce yayına girmesin. API'nin deploy'u ya da kontrolü düşerse web de çıkmaz; sonraki çalışma yakalar. Yalnızca web değiştiyse API job'ları "skipped" görünür; web'in deploy'u ve iki kontrolü yine çalışır.
4. Railway → api → **Deployments:** son deploy `Active` mi, pre-deploy (migration) logu temiz mi? Logda pre-deploy adımı hiç yoksa panel ayarı eksiktir (§3.6).
5. Volume yazma izni (§3.3), yalnızca ilk deploy'da.
6. `curl -s -D - -o /dev/null https://api-production-fbd71ded.up.railway.app/api/v1/health`: yanıt 200; `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options` başlıkları var mı? `server: uvicorn` görünmemeli (Railway kendi `server: railway-hikari` başlığını ekler; o beklenen durumdur). `https://<api>/docs`, `/redoc` ve `/openapi.json` **404** dönmeli (#399).
   Prod'da (`ENV=prod`) arayüz ve şema URL'leri kapalıdır; güvenlik başlıklarını `app/core/security_headers.py` ekler. Dockerfile `CMD`'si uvicorn'u `--no-server-header` ile başlatır. Şemayı görmek için `contracts/openapi.json` dosyasına ya da yerel (`ENV=dev`) `/docs` adresine bak.

**Yeni sürüm kontrolü (#88):** `/api/v1/health` çalışan imajın commit SHA'sını `commit` alanında döndürür (`GIT_SHA` build argümanı imaja `BUILD_GIT_SHA` olarak gömülür; verilmezse `null`). Ayrı ad kullanılır çünkü Railway servis değişkenlerini çalışma anında da verir: `GIT_SHA` adıyla gömülseydi servisteki değer imajdakini ezerdi. Böylece Rollback ve Redeploy sonrasında da health, o an çalışan imajın SHA'sını gösterir ([Railway: rollback](https://docs.railway.com/guides/roll-back-bad-deploy)). Pre-deploy migration'ı düşerse ya da uygulama açılmazsa (ör. `WEB_BASE_URL` eksik) Railway eski sürümle devam eder; health yine `ok` döner ama `commit` eski SHA olduğu için kontrol **kırmızı** olur ve gördüğü SHA'yı yazar. O zaman 4. adıma bak. `GIT_SHA` değişkenini elle değiştirme; `deploy.yml` her deploy'da yazar. CLI ile elle yapılan bir deploy'da (`railway up`) değişken güncellenmezse health eski SHA'yı gösterir: önce `railway variable set GIT_SHA=$(git rev-parse HEAD) --service api --skip-deploys`.

Sonraki merge'lerde deploy otomatik: CI yeşilse ve prod'da çalışan commit'ten bu yana servisin yolları değiştiyse (`scripts/deploy_changes.py`, #88). API: `services/api/**`. Web (#243): `apps/web/**`, `packages/shared/**`, `packages/tokens/**`, kökteki `package.json`, `pnpm-lock.yaml`, `pnpm-workspace.yaml` (web imajının kopyaladıkları). İkisinde de `deploy.yml`. Yalnızca son merge'e bakılmaz: art arda merge'lerde bekleyen bir deploy iptal edilse bile aradaki değişiklik bir sonraki çalışmada deploy edilir.
- Prod'daki commit okunamazsa (`RAILWAY_API_URL` ya da `RAILWAY_WEB_URL` yok, health'e ya da `/version.json`'a ulaşılamıyor, `commit` null ya da repoda yok) **deploy edilir** (güvenli varsayılan).
- Prod zaten hedefteyse ya da hedeften **daha yeniyse atlanır** (geri dönüş olmasın).
- Elle tetikleme (**Run workflow**) seçilen servisi (`all`, `api`, `web`) her zaman deploy eder.
- Kararın gerekçesi job'un Step Summary'sinde yazar.

### 7.1 "Pre-deploy command failed"

Prod'da API açılırken ayarları kontrol eder: `JWT_SECRET` (#67), `WEB_BASE_URL` (#65), `LLM_PRIMARY_PROVIDER` ve `AI_MONTHLY_TOKEN_BUDGET` (#246). Pre-deploy'daki `alembic upgrade head` da aynı ayarları yüklediği için biri eksik ya da hatalıysa **migration da çalışmaz**. Railway eski sürümle devam eder; health `ok` ama `commit` eski SHA olur ve `deploy.yml`'ın Railway Deploy adımı "Deploy failed: Pre-deploy command failed" ile kırmızıya döner.

1. Railway → api → **Deployments** → düşen deploy → pre-deploy logundaki `ValidationError` mesajı (`Value error, Prod ortamında … ayarlanmalı`) hangi değişkeni söylüyor?
2. Değişkeni düzelt, yeni bir deploy başlatmadan: `railway variable set <AD>=<değer> --service api --skip-deploys`. Gizli değerleri komut satırına değil panele gir.
3. Düşen `deploy.yml` çalışmasını yeniden çalıştır (GitHub → Actions → çalışma → **Re-run all jobs**) ya da **Run workflow** (`main`). Health'te `commit` yeni SHA olmalı.

**Anahtarlar kontrol edilmez:** Açılış kontrolü `ANTHROPIC_API_KEY`'e (ve `GEMINI_API_KEY`'e) bakmaz. Anahtar boş ya da hatalıysa deploy yeşil biter; sorun ilk AI isteğinde çıkar: logda sağlayıcı hatası ERROR olarak görünür (anahtar yok ya da 401). Prod'da yedek sağlayıcı olmadığı için (§4) kullanıcı `503 LLM_UNAVAILABLE` alır. Anahtarı değiştirdikten sonra bir dilekçe taslağıyla dene.

**2026-12-15:** `ce8daef`'in iki deploy'u bu yüzden düştü: #246 merge edildiğinde Railway'de `LLM_PRIMARY_PROVIDER` hâlâ `fake`'ti. Değişken `anthropic` yapılıp çalışma yeniden çalıştırılınca deploy geçti; prod o arada `6709526`'da çalışmaya devam etti.

## 8. Embedding modelini değiştirmek

İmaj modeli build sırasında indirir (`HF_HOME=/opt/hf`) ve çalışırken internetten model indirmez (`HF_HUB_OFFLINE=1`). Bu yüzden:
- Yalnızca Railway'de `EMBEDDING_MODEL`'i değiştirmek **yetmez**: yeni model imajda olmadığı için yüklenemez.
- Modeli değiştirmek için `services/api/Dockerfile`'daki `ARG EMBEDDING_MODEL` ve `app/core/config.py`'deki varsayılan birlikte değiştirilir (PR ile), imaj yeniden build edilir.
- Var olan Chroma verisi eski modelin vektörleriyle oluşturulmuştur; model değişince indeksin yeniden oluşturulması gerekir (ADR-0005).

## 9. Maliyet limitleri

- **Railway:** Hobby planı (yaklaşık 5 USD/ay, Project Plan v1.2 §1.1). Usage limit ve uyarı Yusuf'ta.
- **AI (NFR-12):** İki ayrı sınır var:
  - **Sağlayıcı konsolu:** toplam **20 USD/ay**, **%80'de uyarı**, tamamı **Anthropic** konsolunda: prod'da Gemini anahtarı olmadığı için Google hesabı kullanılmıyor (ADR-0012 §5.2, tasarım incelemesi 2026-12-18). Anthropic hesabı Cenk'te (toplantı 2026-12-14). Ayarlandıktan sonra ekran görüntüleri #43'ün PR'ına eklenir. Uyarı yalnızca buradadır; uygulama %80'de uyarmaz.
  - **Uygulama:** `AI_MONTHLY_TOKEN_BUDGET` (§4), token cinsinden. Konsoldaki sınırın altında tutulur: harcamayı uygulama durdurur, konsol sınırı yedek olarak kalır. 40M toplantıdaki varsayımla 20 USD'ye denk geldiği için demodan önce bu değer seçilirse yedek pay kalmaz (karar Cenk'te).
- **E-posta:** Brevo ücretsiz planı, günde 300 e-posta (§3.7). Ücret yok.
- Uygulamanın bütçesi dolunca (R-17'nin uygulaması, #244): dilekçe taslağı ve yeni slayt soruları `503 LLM_UNAVAILABLE` döner, moderasyon kontrolleri `unchecked` kalır ve ay başında yeniden denenir; doküman asistanı saklı yanıtları vermeye devam eder (NFR-09).

## 10. Geri alma ve secret değişikliği

- **Geri alma:** Railway → api → Deployments → önceki deploy → **Redeploy**. Şema değiştiyse önce eski sürümün beklediği şemaya dön: `railway ssh --service api` → `alembic downgrade -1` (migration'lar geri alınabilir, ADR-0001). Sonra redeploy. Kim yapar: **Yusuf, yedeği Cenk** (ADR-0012 §3.5, tasarım incelemesi 2026-12-18).
  - **Geri almadan sonra hatalı değişiklik `main`'de revert PR'ıyla geri alınır.** Yoksa bir sonraki merge onu yeniden deploy eder (`deploy.yml` `main`'i deploy eder) ve pre-deploy'daki `alembic upgrade head` geri alınan migration'ı tekrar uygular (ADR-0012 §3.5).
  - `MIGRATE_ON_START=true` iken downgrade'den hemen sonra redeploy et: arada container yeniden başlarsa migration'ı yeniden uygular. Eski sürüm açılmazsa deploy logunda alembic hatasına bak.
- **`JWT_SECRET` değiştirmek** tüm access token'ları geçersiz kılar: kullanıcılar yeniden giriş yapar ya da refresh eder. Oturum süreleri (web 1 gün, mobil 30 gün) sunucudaki oturumlarla sağlanır (ADR-0007), secret'la değil.

## 11. Railway yetmezse

R-03 yedeği: [Render + Aiven MySQL](fallback-render-aiven.md). Demo için son çare yerel Docker (`docker compose up`).
