# HiveITU Sistem Mimarisi

HiveITU; İTÜ öğrencilerinin (`@itu.edu.tr`) ders talebi/kontenjan takibini, toplu dilekçeleri, ders topluluklarını, çalışma gruplarını, AI slayt asistanını, sosyal ilanları, kampüs etkinlik haritasını ve rozet oyununu tek bir platformda birleştirir.

```mermaid
flowchart LR
    subgraph Clients["İstemciler"]
        Mobile["📱 Expo Mobil\n(Native: Auth, Harita/Etkinlik,\nRozet, İlan, Bildirim, Profil)"]
        WebView["🌐 Gömülü WebView\n(/embed/* Ders Özellikleri)"]
        Web["💻 React + Vite + MUI Web\n(12 Modülün Tamamı + Admin)"]
    end

    subgraph Shared["Paylaşılan Katman"]
        Tokens["@hiveitu/tokens"]
        SDK["@hiveitu/shared\n(OpenAPI TS Tipleri + İstemci)"]
    end

    subgraph Backend["services/api (FastAPI Modüler Monolit)"]
        Router["Otomatik Keşfedilen Modüller\n/api/v1/*"]
        LLM["app.core.llm\n(Claude Haiku 5.5 → Gemini Fallback)"]
        RAG["slides RAG\n(pypdf + sentence-transformers)"]
    end

    DB[("MySQL 8\n(Alembic Reversible)")]
    Chroma[("Chroma\n(Ders Bazlı Vektör DB)")]
    Brevo["Brevo\n(@itu.edu.tr E-posta)"]

    Mobile -->|Auth Handoff Code| WebView
    Mobile --> SDK
    WebView --> SDK
    Web --> SDK
    Tokens --> Mobile
    Tokens --> Web
    SDK -->|REST JSON| Router
    Router --> DB
    Router --> LLM
    Router --> RAG
    Router --> Brevo
    RAG --> Chroma
```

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

## 3. Kullanıcı Rolleri (RBAC — `T-01`)

1. `student`: `@itu.edu.tr` doğrulaması tamamlamış standart öğrenci.
2. `community_moderator`: Atandığı ders topluluğunda duyuru sabitleme ve içerik moderasyonu yetkisi.
3. `club_representative`: Önceden tanımlı kampüs lokasyonlarında kulüp etkinliği oluşturma/güncelleme yetkisi (`T-08`).
4. `admin`: Kullanıcı/rol yönetimi, dönemlik ders CSV yükleme, kampüs lokasyon yönetimi ve moderasyon kuyruğu (`T-12`).
