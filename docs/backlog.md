# HiveITU Görev Listesi ve Bağımlılık Haritası (`docs/backlog.md`)

> **Önemli Kural:** Geliştiriciler veya AI agent'lar durum güncellemek için **bu dosyayı elle düzenlemez** (merge conflict önlemi).
> Canlı durum takibi GitHub Issues üzerinde yapılır; bu dosya ve `docs/backlog.json` başlangıç görev tanımlarını ve kapsam sınırlarını (`scope`) içerir.
> Tüm görevleri tek komutla GitHub Issues'a aktarmak için: `python scripts/github_bootstrap.py`

## Faz 0 — Temel İskelet (`F-01` .. `F-06`)

| Kod | Alan | Önerilen | AI/İnsan | Bağımlılık | Başlık ve Kapsam (`scope`) |
|---|---|---|---|---|---|
| `F-01` | `shared` | Dev-3 | `80/20` | Yok | **Design Tokens (`@hiveitu/tokens`)** (`packages/tokens/**`) |
| `F-02` | `backend` | Dev-1 | `80/20` | Yok | **Hata Zarfı, Sayfalama ve Test DB Fixture** (`services/api/app/core/{errors,pagination}.py`) |
| `F-03` | `backend` | Dev-2 | `80/20` | `F-02` | **Birleşik LLM Katmanı (Claude Haiku 5.5 + Gemini Yedek + Fake)** (`services/api/app/core/llm.py`) |
| `F-04` | `shared` | Dev-3 | `80/20` | `F-01` | **OpenAPI Paylaşılan TS İstemcisi (`@hiveitu/shared`)** (`packages/shared/**`) |
| `F-05` | `web` | Dev-3 | `80/20` | `F-01, F-04` | **Web Uygulama İskeleti (Vite + MUI + Otomatik Route + `/embed/*`)** (`apps/web/**`) |
| `F-06` | `mobile` | Dev-5 | `80/20` | `F-01, F-04` | **Expo Mobil İskeleti (Expo Router + SecureStore + Sekmeler)** (`apps/mobile/**`) |

## Faz 1 — 12 Ana Modül (`T-01` .. `T-12`)

| Kod | Modül | Alan | Önerilen | AI/İnsan | Bağımlılık | Başlık |
|---|---|---|---|---|---|---|
| `T-01.1` | `T-01` | `backend` | Dev-1 | `80/20` | `F-02` | `@itu.edu.tr` + Brevo + JWT + 4 Rol RBAC API (`app/modules/{auth,users}/**`) |
| `T-01.2` | `T-01` | `web` | Dev-4 | `80/20` | `F-05, T-01.1` | Web Giriş / Kayıt / Doğrulama (`apps/web/src/features/auth/**`) |
| `T-01.3` | `T-01` | `mobile` | Dev-5 | `80/20` | `F-06, T-01.1` | Mobil Native Giriş / Kayıt (`apps/mobile/src/features/auth/**`) |
| `T-11.1` | `T-11` | `backend` | Dev-1 | `80/20` | `T-01.1` | Tek Kullanımlık Mobil-Web Auth Handoff API (`app/modules/auth/**`) |
| `T-11.2` | `T-11` | `web` | Dev-3 | `80/20` | `F-05, T-11.1` | Web Embed Mode (`/embed/*`) ve Handoff Karşılama (`apps/web/src/embed/**`) |
| `T-11.3` | `T-11` | `mobile` | Dev-5 | `80/20` | `T-01.3, T-11.2` | Mobil Gömülü Dersler WebView Kabuğu (`apps/mobile/src/features/courses-webview/**`) |
| `T-02.1` | `T-02` | `backend` | Dev-1 | `80/20` | `T-01.1` | Ders Kataloğu, Canlı Talep Sayacı ve Eğitmen Tercihi API (`app/modules/courses/**`) |
| `T-02.2` | `T-02` | `web` | Dev-3 | `80/20` | `F-05, T-02.1` | Ders Kataloğu Web + Embed UI (`apps/web/src/features/catalog/**`) |
| `T-03.1` | `T-03` | `backend` | Dev-1 | `80/20` | `T-02.1` | Ders Toplulukları ve Tartışmalar (`?since=` Polling) API (`app/modules/communities/**`) |
| `T-03.2` | `T-03` | `web` | Dev-3 | `80/20` | `F-05, T-03.1` | Ders Toplulukları ve 5-10 sn Polling Tartışma UI (`apps/web/src/features/communities/**`) |
| `T-04.1` | `T-04` | `backend` | Dev-2 | `80/20` | `F-03, T-03.1` | Toplu Dilekçeler, AI Taslak, PDF ve Otomatik Topluluk Eşiği API (`app/modules/petitions/**`) |
| `T-04.2` | `T-04` | `web` | Dev-3 | `80/20` | `F-05, T-04.1` | Toplu Dilekçeler, AI Taslak ve PDF UI (`apps/web/src/features/petitions/**`) |
| `T-05.1` | `T-05` | `backend` | Dev-1 | `80/20` | `T-03.1` | Ders Çalışma Grupları (Public/Private, İstek, Davet) API (`app/modules/study_groups/**`) |
| `T-05.2` | `T-05` | `web` | Dev-3 | `80/20` | `F-05, T-05.1` | Ders Çalışma Grupları Web + Embed UI (`apps/web/src/features/study-groups/**`) |
| `T-06.1` | `T-06` | `backend` | Dev-2 | `80/20` | `F-03, T-03.1` | AI Ders Slayt Asistanı (pypdf + sentence-transformers + Chroma) API (`app/modules/slides/**`) |
| `T-06.2` | `T-06` | `web` | Dev-3 | `80/20` | `F-05, T-06.1` | AI Ders Slayt Asistanı Soru-Cevap ve Referans UI (`apps/web/src/features/slides/**`) |
| `T-07.1` | `T-07` | `backend` | Dev-2 | `80/20` | `T-01.1` | Sosyal İlanlar (Kapasite Sınırı, Join/Leave) API (`app/modules/listings/**`) |
| `T-07.2` | `T-07` | `web` | Dev-4 | `80/20` | `F-05, T-07.1` | Sosyal İlanlar Web UI (`apps/web/src/features/listings/**`) |
| `T-07.3` | `T-07` | `mobile` | Dev-5 | `80/20` | `F-06, T-07.1` | Sosyal İlanlar Native Expo Ekranları (`apps/mobile/src/features/listings/**`) |
| `T-08.1` | `T-08` | `backend` | Dev-1 | `80/20` | `T-01.1` | Kampüs Lokasyonları (15-25 Seed) ve Etkinlik Takvimi API (`app/modules/{locations,events}/**`) |
| `T-08.2` | `T-08` | `web` | Dev-4 | `80/20` | `F-05, T-08.1` | Web Etkinlik Takvimi ve Leaflet Haritası (`apps/web/src/features/events/**`) |
| `T-08.3` | `T-08` | `mobile` | Dev-5 | `80/20` | `F-06, T-08.1` | Mobil Native Kampüs Haritası ve Etkinlik Ekranları (`apps/mobile/src/features/events/**`) |
| `T-09.1` | `T-09` | `backend` | Dev-2 | `80/20` | `T-08.1` | Kampüs Rozet Oyunu (Geofence Yarıçap Doğrulaması) API (`app/modules/badges/**`) |
| `T-09.2` | `T-09` | `mobile` | Dev-5 | `80/20` | `T-08.3, T-09.1` | Mobil Native Rozet Oyunu ve Konum Simülasyon (Demo) Modu (`apps/mobile/src/features/badges/**`) |
| `T-10.1` | `T-10` | `backend` | Dev-1 | `80/20` | `T-01.1` | Uygulama İçi Bildirimler ve Kullanıcı Profili API (`app/modules/{notifications,profile}/**`) |
| `T-10.2` | `T-10` | `web` | Dev-4 | `80/20` | `F-05, T-10.1` | Web Bildirim Merkezi ve Profil Sayfası (`apps/web/src/features/{notifications,profile}/**`) |
| `T-10.3` | `T-10` | `mobile` | Dev-5 | `80/20` | `F-06, T-10.1` | Mobil Native Bildirimler ve Profil Sekmeleri (`apps/mobile/src/features/{notifications,profile}/**`) |
| `T-12.1` | `T-12` | `backend` | Dev-2 | `80/20` | `F-03, T-02.1, T-08.1` | İçerik Bildirme, AI Moderasyon ve Admin (CSV Ders + Rol) API (`app/modules/{moderation,admin}/**`) |
| `T-12.2` | `T-12` | `web` | Dev-4 | `80/20` | `F-05, T-12.1` | Web Moderasyon ve Admin Paneli (`apps/web/src/features/admin/**`) |

## Faz 2 — Kalite, Değerlendirme, Kampüs Saha Testi ve Sürüm (`Q-01` .. `Q-04`)

| Kod | Alan | Önerilen | AI/İnsan | Bağımlılık | Başlık |
|---|---|---|---|---|---|
| `Q-01` | `qa` | Dev-2 | **`50/50`** | `T-04.1, T-06.1, T-12.1` | AI Yanıt Kalitesi Değerlendirme Seti ve Rubrik Raporu |
| `Q-02` | `qa` | Dev-4 | **`80/20`** | `T-11.3, T-12.2` | Playwright Web E2E, Mobil UI Testleri, Yük Testi ve OWASP Kontrolleri |
| `Q-03` | `qa` | Dev-5 | **`0/100`** | `T-09.2, T-11.3` | `WBS-9.4` Ayazağa Kampüs Saha Testi (%0 AI / %100 İnsan) |
| `Q-04` | `infra` | Dev-1 | **`25/75`** | `Q-01, Q-02, Q-03` | `WBS-13.4` Sürüm (Release) Hazırlığı ve Dönem Sonu AI Efor Raporu (%25 AI / %75 İnsan) |
