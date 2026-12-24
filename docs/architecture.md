# HiveITU Sistem Mimarisi

HiveITU; İTÜ öğrencilerinin (`@itu.edu.tr`) ders talebi/kontenjan takibini, toplu dilekçeleri, ders topluluklarını, çalışma gruplarını, AI slayt asistanını, sosyal ilanları, kampüs etkinlik haritasını ve rozet oyununu tek bir platformda birleştirir.

Bu doküman mimarinin özetidir; kararların gerekçeleri ve değerlendirilen seçenekler `docs/decisions/` altındaki ADR'lerdedir (bkz. §9). Diyagram etiketleri, Software Design raporunda (WBS-15.4) doğrudan kullanılabilmeleri için İngilizcedir.

## 0. Bileşen Diyagramı

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Web app<br/>React + Vite + MUI<br/>all features + admin (web only)"]
        Mobile["Mobile app (Expo, run with Expo Go)<br/>native: auth, map & events, badges,<br/>listings, notifications, profile"]
        WebView["Embedded web view<br/>/embed/* course features"]
    end

    subgraph Shared["Shared packages"]
        Tokens["@hiveitu/tokens<br/>design tokens"]
        SDK["@hiveitu/shared<br/>generated TS types + client<br/>(ADR-0002)"]
    end

    subgraph API["services/api — FastAPI modular monolith (ADR-0001)"]
        Core["app.core<br/>module discovery · error envelope ·<br/>cursor pagination (ADR-0008)"]
        Auth["auth + users<br/>JWT + server sessions, roles,<br/>handoff codes (ADR-0007, ADR-0003)"]
        Course["courses · communities · petitions ·<br/>study groups<br/>(CSV import ADR-0011, polling ADR-0009)"]
        Docs["documents / assistant<br/>RAG + question cache<br/>(ADR-0005, ADR-0006)"]
        Campus["events & locations ·<br/>badges & check-in (ADR-0010) ·<br/>listings"]
        Notif["notifications · profiles<br/>(ADR-0009)"]
        Mod["moderation: reports, queue,<br/>AI check (ADR-0013) ·<br/>admin: users, roles, CSV import,<br/>petition threshold"]
        LLM["app.core.llm<br/>Claude Haiku 5.5 → Gemini fallback<br/>monthly token budget (ai_usage)<br/>(ADR-0004)"]
    end

    MySQL[("MySQL 8.4<br/>reversible Alembic migrations")]
    Chroma[("Chroma<br/>per-course chunk and<br/>question-cache collections")]
    Brevo["Brevo<br/>verification email"]
    Claude["Claude API"]
    Gemini["Gemini API<br/>(no key in production,<br/>ADR-0012 §5.2)"]
    GPS["Device location<br/>(read once at check-in)"]

    Tokens --> Web
    Tokens --> Mobile
    Web --> SDK
    WebView --> SDK
    Mobile --> SDK
    Mobile -- "one-time handoff code<br/>(ADR-0003)" --> WebView
    GPS --> Mobile
    SDK -- "REST JSON /api/v1<br/>Bearer access token" --> Core
    Core --> Auth
    Core --> Course
    Core --> Docs
    Core --> Campus
    Core --> Notif
    Core --> Mod
    Auth --> Brevo
    Docs --> LLM
    Course --> LLM
    Mod --> LLM
    LLM --> Claude
    LLM -.fallback.-> Gemini
    Auth --> MySQL
    Course --> MySQL
    Docs --> MySQL
    Campus --> MySQL
    Notif --> MySQL
    Mod --> MySQL
    Docs --> Chroma
```

**Durum (2026-12-18).** Diyagram, tasarım incelemesinde (WBS-17.4) kabul edilen mimariyi gösterir. Kodu henüz bitmemiş parçalar aşağıda listelenmiştir.
- **Backend:** Tüm modüller yazıldı:
  - `auth` (handoff kodları dahil, #149), `users`, `courses`, `communities`, `study_groups`, `petitions` (#157), `notifications`, `profile`, `health`.
  - `slides`: doküman yükleme, indeksleme, slayttan yanıt ve soru önbelleği (#147, #148).
  - `locations` ve `events` (#182), `badges`: check-in ve rozetler (#191), `listings` (#23).
  - `moderation`: içerik bildirme, kuyruk ve AI kontrolü (#186, #202, #222).
  - `admin`: kullanıcı ve rol yönetimi, ders CSV yükleme, güncel dönem ve dilekçe eşiği (#177).
  - `ai_usage`: AI çağrılarının kaydı ve aylık token bütçesi (#124, #244).
- **Ortak paketler:** `@hiveitu/tokens` (#139) ve OpenAPI'den üretilen `@hiveitu/shared` tipleri (#160). CI, üretilen tiplerin sözleşmeyle aynı olduğunu kontrol eder.
- **Web:**
  - Yazılanlar: giriş, katalog, topluluklar, çalışma grupları, slayt asistanı, ilanlar, admin paneli ve `/embed` modu.
  - Devam edenler: dilekçeler (#18) ile etkinlik takvimi ve kampüs haritası (#27).
- **Mobil:**
  - Yazılanlar: giriş, Keşfet (kampüs haritası ve etkinlik takvimi, #28), Dersler (WebView), bildirimler ve profil.
  - Devam edenler: ilan ekranları (#25) ile rozet ve check-in (#30).
- **Prod:** API ve web aynı Railway projesinde çalışır (§8). Mobil uygulama Expo Go ile açılır (ADR-0012 §6).

Modüller birbirini yalnızca `app.modules.<modül>.public` üzerinden çağırır (ADR-0001). Örneğin bildirim üretmek için `notifications.public.notify()`, kimlik için `auth.public.get_current_user` kullanılır. Diyagramdaki modül kutuları bu kuralla gruplanmış iş alanlarıdır.

## 1. İstemci Mimarisi: Hibrit Native + Gömülü WebView (ADR-0003)

| Özellik Grubu | Modüller | Web (`apps/web`) | Mobil (`apps/mobile`) |
|---|---|---|---|
| Kimlik & Oturum | `T-01` | Native React | Native Expo (`expo-secure-store`) |
| Ders Odaklı Özellikler | `T-02` Katalog, `T-03` Topluluk, `T-04` Dilekçe, `T-05` Çalışma Grubu, `T-06` Slayt Asistanı | Native React (`/courses/*` ve `/embed/courses/*`) | **Gömülü WebView** (`courses-webview` → `/embed/*`, ikinci giriş gerektirmez) |
| Kampüs & Sosyal | `T-07` İlanlar, `T-08` Etkinlik & Harita, `T-09` Rozet Oyunu, `T-10` Bildirim & Profil | Native React (Rozet check-in hariç; webde görüntüleme) | **Native Expo Ekranları** |
| Moderasyon & Admin | `T-12` | **Yalnızca Web** (`/admin/*`) | Yok (Kapsam dışı) |

## 2. Modül İzolasyonu ve Otomatik Keşif (Zero-Conflict Design)

Beş kişinin aynı anda farklı modüllerde merge conflict yaşamadan çalışabilmesi için:
- **Backend (`services/api/app/modules/<modül>/`):** `app/core/discovery.py` çalışma anında tüm `<modül>/router.py` ve `<modül>/models.py` dosyalarını otomatik yükler. Yeni modül ekleyen kişi `main.py` veya `alembic/env.py` dosyasına dokunmaz.
- **Modüller arası iletişim:** Bir backend modülü başka bir modülün iç dosyalarını (`models.py`, `service.py`) doğrudan import edemez; yalnızca `app.modules.<hedef>.public` dosyasını import edebilir (`tests/test_architecture.py` her PR'da AST analiziyle bunu denetler).
- **Web (`apps/web/src/features/<feature>/`):** Her feature kendi `routes.tsx` dosyasını dışa aktarır; merkezi router `import.meta.glob` ile otomatik toplar.

## 3. Kullanıcı Rolleri (RBAC — `T-01`, ADR-0007)

1. `student`: `@itu.edu.tr` doğrulaması tamamlamış standart öğrenci.
2. `community_moderator`: Atandığı ders topluluğunda duyuru sabitleme ve içerik moderasyonu yetkisi.
3. `club_representative`: Önceden tanımlı kampüs lokasyonlarında kulüp etkinliği oluşturma/güncelleme yetkisi (`T-08`).
4. `admin`: Kullanıcı/rol yönetimi, dönemlik ders CSV yükleme, kampüs lokasyon yönetimi ve moderasyon kuyruğu (`T-12`).

Bir kullanıcının birden fazla rolü olabilir. Roller her istekte veritabanından okunur, bu yüzden rol değişikliği bir sonraki istekte geçerli olur. Endpoint'ler `require_roles(...)` ile korunur ve listedeki rollerden biri yeterlidir.

## 4. Bir İsteğin Yolu (ADR-0007, ADR-0008)

```mermaid
sequenceDiagram
    participant C as Client (web / mobile / web view)
    participant A as FastAPI /api/v1
    participant S as auth.get_current_user
    participant DB as MySQL
    participant M as Feature module

    C->>A: request with Bearer access JWT (30 min)
    A->>S: dependency
    S->>S: verify HS256 signature and expiry
    S->>DB: load session (sid) and user with roles
    S-->>A: 401 if session revoked/expired, 403 if suspended
    A->>M: CurrentUser (id, roles, session_id)
    M->>DB: read / write
    M-->>C: 200 JSON, or error envelope (code, message, details)
    Note over C,A: Access token expired → POST /auth/refresh with the rotating refresh token.<br/>Session ends 1 day (web) / 30 days (mobile) after login, refresh does not extend it.
```

## 5. Canlı Güncellemeler ve Bildirimler (ADR-0009)

- Açık bir tartışmadaki yeni yorumlar, sayfa görünür olduğu sürece 5 sn'de bir `?since=` ile çekilir. `since` değerini sunucu verir. WebSocket, SSE veya push yoktur.
- Bildirimler yalnızca uygulama içidir. Modüller `notify()`'ı kendi işlemleri commit edildikten sonra çağırır; bildirim hatası asıl işlemi bozmaz. Okunmamış sayısı 30 sn'de bir çekilir. Mobilde bunu native kabuk yapar.

## 6. Konum ve Check-in (ADR-0010)

- Konum yalnızca öğrenci "Check in"e bastığında bir kez okunur ve API'ye gönderilir.
- Sunucu, önceden tanımlı lokasyonun noktasına olan mesafeyi Haversine ile hesaplar ve yarıçapla karşılaştırır. Konum **veritabanına ve loglara yazılmaz**. Check-in kaydında yalnızca kullanıcı, lokasyon, zaman ve `is_demo` bulunur.

## 7. Ders Verisi (ADR-0011)

- Dönemin ders listesi, yöneticinin web panelinden yüklediği bir CSV dosyasıdır; öğrenci bilgi sistemi bağlantısı yoktur.
- Sütunlar yanlışsa dosyanın tamamı reddedilir. Hatalı satırlar ise gerekçesiyle raporlanır, geçerli satırlar yüklenir.
- Yeni yüklemede bulunmayan dersler silinmez, pasifleştirilir; talepler ve topluluklar korunur.

## 8. Dağıtım (ADR-0012)

API 2026-12-06'dan (#43, PR #87), web 2026-12-15'ten (#243) beri Railway'de çalışıyor. Kurulum ve işletme adımları `docs/deploy/railway.md`'de.

```mermaid
flowchart LR
    Dev["Developer PR"] --> CI["GitHub Actions CI<br/>backend: ruff, pytest ≥70%, OpenAPI drift,<br/>Alembic up/down/up on MySQL 8.4<br/>frontend: lint, typecheck, test"]
    CI -->|"merge to main,<br/>CI green on main"| Changes["deploy.yml: changes<br/>API or web files changed since<br/>the commit running in prod?"]
    Changes -->|"API changed (or manual run)"| Deploy["deploy.yml: deploy<br/>railway up (services/api)"]
    Changes -->|"web changed"| DeployWeb["deploy.yml: deploy-web<br/>railway up (apps/web/Dockerfile)<br/>after the API checks"]
    subgraph Railway["Railway (production)"]
        APIC["API container (Dockerfile)<br/>pre-deploy: alembic upgrade head<br/>health: /api/v1/health"]
        DBR[("MySQL")]
        Vol[("Volume: Chroma data")]
        WebS["Web service (#243)<br/>Vite build served by Caddy<br/>health: /healthz"]
    end
    Deploy --> APIC
    DeployWeb --> WebS
    DeployWeb --> VerifyWeb["deploy.yml: verify-web, settings-web<br/>/version.json shows the new commit;<br/>healthcheck set as documented"]
    VerifyWeb -.-> WebS
    Deploy --> Verify["deploy.yml: verify<br/>polls /api/v1/health until<br/>the new commit answers"]
    Deploy --> Settings["deploy.yml: settings<br/>pre-deploy and healthcheck<br/>set as documented"]
    Verify -.-> APIC
    Settings -.->|"railway deployment list"| APIC
    APIC --> DBR
    APIC --> Vol
    APIC --> Ext["Brevo · Claude<br/>(secrets in Railway;<br/>no Gemini key)"]
```

- **Deploy CI'ı bekler:** `deploy.yml`, `main`'deki CI yeşil olunca çalışır (`workflow_run`) ve o commit'i deploy eder.
  - Yalnızca prod'da çalışan commit'ten bu yana `services/api` değiştiyse deploy eder (`changes` job'u, #88). Prod'daki commit health'ten okunur; böylece art arda merge'lerde aradaki değişiklik kaybolmaz. Elle tetikleme (`workflow_dispatch`) her zaman deploy eder.
- **Migration yeni sürümden önce çalışır:** Railway'in pre-deploy komutu `alembic upgrade head`'dir. Başarısız olursa yeni sürüm açılmaz, eski sürüm çalışmaya devam eder.
  - Yedek olarak, `MIGRATE_ON_START=true` iken container açılırken de migration çalışır (#114). Prod'da şimdilik kapalıdır.
- **Her deploy'dan sonra iki kontrol yapılır.** İkisi paralel çalışır:
  - `verify`: `/api/v1/health` yeni commit'i döndürene kadar bekler (#88, PR #100).
  - `settings`: Railway'in pre-deploy ve healthcheck ayarlarının `railway.md` §3.6'daki değerlerde olduğunu kontrol eder (#115, PR #158).
- **API tek instance çalışır:** Chroma verisi tek bir servise bağlanabilen bir volume'da (ADR-0012 §2.4).
- **Web servisi (#243):** Aynı Railway projesinde ayrı bir servis. `apps/web/Dockerfile` Vite build'ini Caddy ile sunar.
  - Web dosyaları değiştiyse `deploy-web` job'u API kontrollerinden sonra çalışır.
  - Ardından `verify-web`, `/version.json`'ın yeni commit'i döndürdüğünü; `settings-web` ise healthcheck ayarını kontrol eder.
- **Geri alma:** M-01 yapar, yedeği M-05. Railway'de önceki deploy yeniden çalıştırılır (ADR-0012 §3.5). Adımlar ve secret değişikliği: `docs/deploy/railway.md` §10.
- **AI sağlayıcısı:** Prod'da yalnızca Claude var, Gemini anahtarı tanımlı değil. Claude çalışmazsa yedek sağlayıcı yoktur: dilekçe taslağı ve yeni slayt soruları `503` döner, moderasyon kontrolü `unchecked` kalır (ADR-0012 §5.2).
- **Yedekleme:** Veritabanı ve Chroma volume'ü yedeklenmez. Bu bilinen ve kabul edilmiş bir risktir. Veritabanı sürümden önce sıfırlanmaz; yalnızca test kalıntıları temizlenir ve temizlikten önce veritabanının bir kopyası alınır (ADR-0012 §1, #479). Bu kopya Chroma'yı ve sonradan yazılan veriyi kapsamaz.
- **Yerel geliştirme:** `docker compose up -d` MySQL'i ve API'yi başlatır.

## 9. Mimari Karar Kayıtları (ADR) Dizini

| ADR | Konu | Durum | İnceleme |
|---|---|---|---|
| [0001](decisions/0001-modular-monolith-and-db.md) | Otomatik keşifli modüler monolit, geri alınabilir MySQL migration'ları | Kabul edildi | — |
| [0002](decisions/0002-openapi-first-shared-client.md) | OpenAPI'den üretilen paylaşılan TypeScript istemcisi | Kabul edildi | — |
| [0003](decisions/0003-hybrid-mobile-webview-auth-handoff.md) | Hibrit mobil, gömülü WebView ve tek kullanımlık auth handoff | Kabul edildi; handoff uçları yazıldı (#149) | — |
| [0004](decisions/0004-llm-abstraction-claude-gemini-fallback.md) | LLM katmanı: Claude Haiku 5.5 birincil, Gemini yedek, fake sağlayıcı | Kabul edildi | — |
| [0005](decisions/0005-slide-rag-chroma-isolation.md) | Slayt asistanı: ders bazlı Chroma koleksiyonu, yalnızca slayttan yanıt | Kabul edildi | — |
| [0006](decisions/0006-question-cache.md) | Doküman sohbeti kaynağı ve soru önbelleği | Kabul edildi; kodu yazıldı (ayarlar #145, önbellek #147 ve #148); değerlendirme sonucu #36 | WBS-17.4 |
| [0007](decisions/0007-authentication-and-sessions.md) | Kimlik doğrulama ve oturumlar | Kabul edildi; kodu yazıldı (PR #65, #79; hız sınırı #262) | WBS-17.4 |
| [0008](decisions/0008-api-conventions.md) | API kuralları: `/api/v1`, hata zarfı, cursor sayfalama | Kabul edildi; kodu yazıldı (PR #55, #82) | WBS-17.4 |
| [0009](decisions/0009-polling-and-in-app-notifications.md) | Polling ile canlı güncellemeler, yalnızca uygulama içi bildirimler | Kabul edildi; bildirimler ile topluluk yorumlarının ve çalışma grubu mesajlarının `since` polling'i yazıldı | WBS-17.4 |
| [0010](decisions/0010-location-privacy-and-check-in.md) | Konum gizliliği ve check-in | Kabul edildi; kodu yazıldı (#191); demo modu #190'da, mobil ekran #30'da | WBS-17.4 |
| [0011](decisions/0011-course-data-csv-import.md) | Ders verisinin yönetici CSV'siyle yüklenmesi | Kabul edildi; kodu yazıldı (CSV işleme `courses`'ta, yönetici ucu #177) | WBS-17.4 |
| [0012](decisions/0012-deployment-and-environments.md) | Dağıtım ve ortamlar | Kabul edildi; API ve web Railway'de çalışıyor (PR #87, #100, #158; web #243); açık sorular incelemede cevaplandı | WBS-17.4 |
| [0013](decisions/0013-ai-moderation-and-reporting.md) | AI moderasyon ve içerik bildirme | Kabul edildi; bildirme, kuyruk ve AI kontrolü yazıldı (#186, #202, #222); eşik sonucu #36 | WBS-17.4 |
| [0014](decisions/0014-concurrency-control-and-race-tests.md) | MySQL'de eşzamanlılık kontrolü ve yarış testleri | Kabul edildi (PR #168); yazılmış koddan çıkarıldı | WBS-17.4 |

ADR-0006–0014 tasarım incelemesinde (WBS-17.4) kabul edildi; inceleme ekip içinde yapıldı. ADR-0012'nin açık soruları bu incelemede cevaplandı (2026-12-18). Kabul edilen bir ADR yalnızca yeni bir ADR ile değiştirilir (`AGENTS.md` §1.7).
