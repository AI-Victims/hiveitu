# HiveITU Sistem Mimarisi

HiveITU; İTÜ öğrencilerinin (`@itu.edu.tr`) ders talebi/kontenjan takibini, toplu dilekçeleri, ders topluluklarını, çalışma gruplarını, AI slayt asistanını, sosyal ilanları, kampüs etkinlik haritasını ve rozet oyununu tek bir platformda birleştirir.

Bu doküman mimarinin özetidir; kararların gerekçeleri ve değerlendirilen seçenekler `docs/decisions/` altındaki ADR'lerdedir (bkz. §9). Diyagram etiketleri, Software Design raporunda (WBS-15.4) doğrudan kullanılabilmeleri için İngilizcedir.

## 0. Bileşen Diyagramı

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Web app (planned)<br/>React + Vite + MUI<br/>all features + admin (web only)"]
        Mobile["Mobile app (Expo, planned)<br/>native: auth, map & events, badges,<br/>listings, notifications, profile"]
        WebView["Embedded web view (planned)<br/>/embed/* course features"]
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
        Campus["events & locations ·<br/>badges & check-in (ADR-0010) ·<br/>listings (planned)"]
        Notif["notifications · profiles<br/>(ADR-0009; profiles planned)"]
        Mod["moderation: reports & queue (ADR-0013) ·<br/>admin: users, roles, CSV import,<br/>petition threshold · AI check (planned)"]
        LLM["app.core.llm<br/>Claude Haiku 5.5 → Gemini fallback<br/>(ADR-0004)"]
    end

    MySQL[("MySQL 8.4<br/>reversible Alembic migrations")]
    Chroma[("Chroma<br/>per-course chunk and<br/>question-cache collections")]
    Brevo["Brevo<br/>verification email"]
    Claude["Claude API"]
    Gemini["Gemini API"]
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

**Durum (2026-12-13).** "planned" yazan kutuların kodu henüz yok.
- **Yazılmış backend modülleri:**
  - `auth` (handoff kodları dahil, #149), `users`, `courses`, `communities`, `study_groups`, `notifications`, `petitions` (#157), `health`.
  - `slides`: doküman yükleme, indeksleme, slayttan yanıt ve soru önbelleği (#147, #148).
  - `locations` ve `events`: 23 Ayazağa noktası, kulüpler, etkinlik takvimi ve "şu an" filtresi (#182).
  - `badges`: check-in ve rozetler (#191).
  - `moderation`: içerik bildirme ve moderasyon kuyruğu (#186). AI kontrolü #34'te.
  - `admin`: kullanıcı ve rol yönetimi, ders CSV yükleme, güncel dönem ve dilekçe eşiği (#177).
- **Ortak paketler:** `@hiveitu/tokens` (#139) ve OpenAPI'den üretilen `@hiveitu/shared` tipleri (#160) var. CI, üretilen tiplerin sözleşmeyle aynı olduğunu kontrol ediyor.
- **İstemciler:** `apps/web` ve `apps/mobile` henüz yalnızca kurallar dosyasından (`AGENTS.md`) ibaret (web iskeleti #5, mobil iskelet #6).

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

API 2026-12-06'dan beri Railway'de çalışıyor (#43, PR #87). Kurulum ve işletme adımları `docs/deploy/railway.md`'de.

```mermaid
flowchart LR
    Dev["Developer PR"] --> CI["GitHub Actions CI<br/>backend: ruff, pytest ≥70%, OpenAPI drift,<br/>Alembic up/down/up on MySQL 8.4<br/>frontend: lint, typecheck, test"]
    CI -->|"merge to main,<br/>CI green on main"| Changes["deploy.yml: changes<br/>services/api changed since<br/>the commit running in prod?"]
    Changes -->|"yes (or manual run)"| Deploy["deploy.yml: deploy<br/>railway up (services/api)"]
    subgraph Railway["Railway (production)"]
        APIC["API container (Dockerfile)<br/>pre-deploy: alembic upgrade head<br/>health: /api/v1/health"]
        DBR[("MySQL")]
        Vol[("Volume: Chroma data")]
        WebS["Web service<br/>static build (planned)"]
    end
    Deploy --> APIC
    Deploy --> Verify["deploy.yml: verify<br/>polls /api/v1/health until<br/>the new commit answers"]
    Deploy --> Settings["deploy.yml: settings<br/>pre-deploy and healthcheck<br/>set as documented"]
    Verify -.-> APIC
    Settings -.->|"railway deployment list"| APIC
    APIC --> DBR
    APIC --> Vol
    APIC --> Ext["Brevo · Claude · Gemini<br/>(secrets in Railway)"]
```

- **Deploy CI'ı bekler:** `deploy.yml`, `main`'deki CI yeşil olunca çalışır (`workflow_run`) ve o commit'i deploy eder.
  - Yalnızca prod'da çalışan commit'ten bu yana `services/api` değiştiyse deploy eder (`changes` job'u, #88). Prod'daki commit health'ten okunur; böylece art arda merge'lerde aradaki değişiklik kaybolmaz. Elle tetikleme (`workflow_dispatch`) her zaman deploy eder.
- **Migration yeni sürümden önce çalışır:** Railway'in pre-deploy komutu `alembic upgrade head`'dir. Başarısız olursa yeni sürüm açılmaz, eski sürüm çalışmaya devam eder.
  - Yedek olarak, `MIGRATE_ON_START=true` iken container açılırken de migration çalışır (#114). Prod'da şimdilik kapalıdır.
- **Her deploy'dan sonra iki kontrol yapılır.** İkisi paralel çalışır:
  - `verify`: `/api/v1/health` yeni commit'i döndürene kadar bekler (#88, PR #100).
  - `settings`: Railway'in pre-deploy ve healthcheck ayarlarının `railway.md` §3.6'daki değerlerde olduğunu kontrol eder (#115, PR #158).
- **API tek instance çalışır:** Chroma verisi tek bir servise bağlanabilen bir volume'da (ADR-0012 §2.4).
- **Web servisi:** Web uygulaması aynı Railway projesinde ayrı bir statik servis olacak (PR #80). Uygulama henüz yazılmadı.
- **Geri alma ve secret değişikliği:** `docs/deploy/railway.md` §10.
- **Yerel geliştirme:** `docker compose up -d` MySQL'i ve API'yi başlatır.

## 9. Mimari Karar Kayıtları (ADR) Dizini

| ADR | Konu | Durum | İnceleme |
|---|---|---|---|
| [0001](decisions/0001-modular-monolith-and-db.md) | Otomatik keşifli modüler monolit, geri alınabilir MySQL migration'ları | Kabul edildi | — |
| [0002](decisions/0002-openapi-first-shared-client.md) | OpenAPI'den üretilen paylaşılan TypeScript istemcisi | Kabul edildi | — |
| [0003](decisions/0003-hybrid-mobile-webview-auth-handoff.md) | Hibrit mobil, gömülü WebView ve tek kullanımlık auth handoff | Kabul edildi; handoff uçları yazıldı (#149) | — |
| [0004](decisions/0004-llm-abstraction-claude-gemini-fallback.md) | LLM katmanı: Claude Haiku 5.5 birincil, Gemini yedek, fake sağlayıcı | Kabul edildi | — |
| [0005](decisions/0005-slide-rag-chroma-isolation.md) | Slayt asistanı: ders bazlı Chroma koleksiyonu, yalnızca slayttan yanıt | Kabul edildi | — |
| [0006](decisions/0006-question-cache.md) | Doküman sohbeti kaynağı ve soru önbelleği | Önerildi; kodu yazıldı (ayarlar #145, önbellek #147 ve #148); değerlendirme sonucu #36 | WBS-17.4 (yazılı inceleme, 17 Aralık 2026'dan itibaren) |
| [0007](decisions/0007-authentication-and-sessions.md) | Kimlik doğrulama ve oturumlar | Önerildi; kodu yazıldı (PR #65, #79) | 1 |
| [0008](decisions/0008-api-conventions.md) | API kuralları: `/api/v1`, hata zarfı, cursor sayfalama | Önerildi; kodu yazıldı (PR #55, #82) | 1 |
| [0009](decisions/0009-polling-and-in-app-notifications.md) | Polling ile canlı güncellemeler, yalnızca uygulama içi bildirimler | Önerildi; bildirimler ile topluluk yorumlarının ve çalışma grubu mesajlarının `since` polling'i yazıldı | 2 |
| [0010](decisions/0010-location-privacy-and-check-in.md) | Konum gizliliği ve check-in | Önerildi; kodu yazıldı (#191); demo modu #190'da | 2 |
| [0011](decisions/0011-course-data-csv-import.md) | Ders verisinin yönetici CSV'siyle yüklenmesi | Önerildi; kodu yazıldı (CSV işleme `courses`'ta, yönetici ucu #177) | 2 |
| [0012](decisions/0012-deployment-and-environments.md) | Dağıtım ve ortamlar | Önerildi; API Railway'de çalışıyor (PR #87, #100, #158) | WBS-17.4 (yazılı inceleme, 17 Aralık 2026'dan itibaren) |
| [0013](decisions/0013-ai-moderation-and-reporting.md) | AI moderasyon ve içerik bildirme | Önerildi; bildirme ve kuyruk (#186) ile ayarlar (#189) yazıldı; AI kontrolü #34'te | 2 |
| [0014](decisions/0014-concurrency-control-and-race-tests.md) | MySQL'de eşzamanlılık kontrolü ve yarış testleri | Önerildi (PR #168); yazılmış koddan çıkarıldı | WBS-17.4 (yazılı inceleme, 17 Aralık 2026'dan itibaren) |

Önerilen ADR'ler tasarım incelemesinde (WBS-17.4) karara bağlanır; "İnceleme" sütunundaki "1" ve "2" 14 Aralık öncesi planlanan inceleme oturumlarını, "WBS-17.4 (yazılı inceleme, 17 Aralık 2026'dan itibaren)" ise 14 Aralık toplantısında 17 Aralık'ta başlatılması kararlaştırılan yazılı incelemeyi gösterir. Oturumların tarihini asistan belirler. Kabul edilen ADR'lerin durumu hem dosyasında hem bu tabloda güncellenir.
