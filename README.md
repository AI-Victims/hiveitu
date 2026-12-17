# 🐝 HiveITU — İTÜ Kampüs, Ders Talebi ve Topluluk Platformu

> ### 📌 [👉 5 Kişilik Ekip Kurulum, Görev Alma ve Çalışma Rehberi (`EKIP_REHBERI.md`)](EKIP_REHBERI.md)
> **Ekip üyeleri (`M-01..M-05`) projeyi kendi bilgisayarlarına kurarken ve task alırken önce yukarıdaki rehberi okumalıdır.**

Yalnızca `@itu.edu.tr` e-posta adresleriyle kayıt olunabilen; ders talebi ve kontenjan takibini, toplu dilekçeleri (Claude Haiku 5.5 + PDF), ders topluluklarını, çalışma gruplarını, AI ders slayt asistanını (`pypdf` + `sentence-transformers` + `Chroma`), sosyal ilanları, kampüs etkinlik haritasını ve rozet oyununu birleştiren hibrit web ve mobil uygulama.

## 📄 Raporlar

Ders raporları [`docs/reports/`](docs/reports/) altındadır (önceki resmi repodan geçmişleriyle taşındı, #57):

| Rapor | Dosya |
|---|---|
| Project Charter | [`docs/reports/Charter.md`](docs/reports/Charter.md) |
| Project Plan | [`docs/reports/ProjectPlan.md`](docs/reports/ProjectPlan.md) |
| Requirements Specification | [`docs/reports/RequirementsSpec.md`](docs/reports/RequirementsSpec.md) |
| Requirements Analysis | [`docs/reports/RequirementsAnalysis.md`](docs/reports/RequirementsAnalysis.md) |

---

## 🚀 Hızlı Başlangıç (5 Kişilik Ekip İçin)

### 1. Ortamı Çalıştır
```bash
cp .env.example .env              # Windows: copy .env.example .env
docker compose up -d              # MySQL 8.4 + FastAPI (http://localhost:8000/docs)
```
Ayrıntılar ve sorun giderme: [Geliştirme Ortamı (Docker)](#-geliştirme-ortamı-docker).

Backend'i yerelde sanal ortamla çalıştırmak için:
```bash
cd services/api
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

### 2. Sıradaki Başlanabilir Görevleri Gör ve Sahiplen
```bash
python scripts/task.py next                 # Bağımlılıkları tamamlanmış hazır görevler
python scripts/task.py start <issue-no>     # Issue'yu kendine ata + branch aç
python scripts/task.py start <no> --worktree # Paralel ikinci agent için izole worktree aç
```

### 3. PR Öncesi Tek Komutla Doğrula
```bash
python scripts/verify.py
```

---

## 🐳 Geliştirme Ortamı (Docker)

Backend ve MySQL tek komutla açılır (WBS-13.1). Gereken: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows'ta WSL 2 altyapısıyla) ve Git.

### Çalıştır ve doğrula
```bash
docker compose up -d --build      # ilk seferde imaj build edilir (birkaç dakika sürebilir)
docker compose ps                 # db: "Up (healthy)", api: "Up" olmalı
curl http://localhost:8000/api/v1/health
# {"status":"ok","version":"0.1.0","env":"dev"}
```
Tarayıcıda http://localhost:8000/docs açılmalı (Swagger).

### Ne çalışıyor?
| Servis | Ne yapar |
|---|---|
| `db` | MySQL 8.4, veritabanı `hiveitu` (kullanıcı `hive` / şifre `hive`), `utf8mb4`. Port `3306`. Veri `db_data` volume'unda kalır. |
| `api` | `services/api/Dockerfile` ile build edilir. `db` sağlıklı olunca önce `alembic upgrade head`, sonra `uvicorn --reload` çalışır. `services/api/app` ve `services/api/alembic` container'a bağlıdır: kod değişince API kendini yeniden yükler. |

- `.env` isteğe bağlıdır. `DATABASE_URL` ve `CHROMA_PATH`'i compose kendisi verir; diğer ayarlar (`JWT_SECRET`, `BREVO_API_KEY` …) `.env`'den okunur.
- `BREVO_API_KEY` boşsa doğrulama e-postaları gönderilmez, API loguna yazılır: `docker compose logs -f api`.
- `pyproject.toml`'daki bağımlılıklar değişince imajı yeniden build et: `docker compose up -d --build`.
- AI özellikleri (`sentence-transformers`, Chroma) varsayılan imajda yoktur. Gerekirse: `docker compose build --build-arg EXTRAS="[ai]" api && docker compose up -d`.

### Durdur
```bash
docker compose stop               # container'ları durdurur, veri kalır
docker compose down               # container'ları siler, veri (db_data) kalır
docker compose down -v            # DİKKAT: veritabanını da siler
```

### `verify.py --db` için test veritabanı
DB testleri adı `_test` ile biten ayrı bir veritabanı ister (CI ile aynı). Bir kez oluştur:
```bash
docker compose up -d db
docker compose exec db mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS hiveitu_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci; GRANT ALL ON hiveitu_test.* TO 'hive'@'%';"
```
Sonra `DATABASE_URL=mysql+pymysql://hive:hive@127.0.0.1:3306/hiveitu_test` ile çalıştır:
```bash
# macOS/Linux
DATABASE_URL=mysql+pymysql://hive:hive@127.0.0.1:3306/hiveitu_test python scripts/verify.py --db
# Windows (PowerShell)
$env:DATABASE_URL="mysql+pymysql://hive:hive@127.0.0.1:3306/hiveitu_test"; python scripts/verify.py --db
```

### Sorun giderme
| Belirti | Neden / çözüm |
|---|---|
| `Bind for 0.0.0.0:3306 failed: port is already allocated` | Bilgisayarda başka bir MySQL çalışıyor. Onu durdur (Windows: `net stop MySQL80` ya da Hizmetler'den; macOS: `brew services stop mysql`) ve tekrar `docker compose up -d`. |
| Windows'ta Alembic komutlarında `UnicodeDecodeError` | `services/api/alembic.ini` ASCII dışı karakter içeriyordu (#56). `main`'i güncelle; dosyaya Türkçe karakter ekleme. |
| Windows'ta kod değişince API yeniden yüklenmiyor | Compose `WATCHFILES_FORCE_POLLING=true` ile polling açar. Yine olmuyorsa `docker compose restart api`. |
| `api` sürekli yeniden başlıyor | `docker compose logs api`: genelde migration hatası ya da `.env`'deki hatalı bir değer. |
| `Cannot connect to the Docker daemon` | Docker Desktop açık değil; aç ve bekle. |

### Doğrulama durumu (#62)
| Platform | Durum |
|---|---|
| macOS (Apple Silicon, Docker Desktop 28) | ✅ 2026-12-06: `up -d`, `/docs` 200, health, `--reload`, `verify.py --db` |
| Windows 10 Pro (Docker Desktop) | ✅ 2026-12-06 (Hamza): `up -d --build`, db `healthy`, `/docs` 200, container içinde `alembic upgrade head`, polling ile `--reload` |

---

## 🧭 Önemli Bağlantılar

- **Agent Anayasası (Claude Code & Gemini/Antigravity ortak):** [`AGENTS.md`](AGENTS.md)
  - Alan kuralları: [`services/api/AGENTS.md`](services/api/AGENTS.md) · [`apps/web/AGENTS.md`](apps/web/AGENTS.md) · [`apps/mobile/AGENTS.md`](apps/mobile/AGENTS.md) · [`packages/shared/AGENTS.md`](packages/shared/AGENTS.md)
- **Agent Skill'leri:** [`.agents/skills/`](.agents/skills/) (`start-task`, `finish-task`, `api-contract-change`, `db-migration`, `review-pr`)
- **Mimari ve 5 Kişilik İş Akışı:** [`docs/architecture.md`](docs/architecture.md) · [`docs/workflow.md`](docs/workflow.md) · [`docs/ai-policy.md`](docs/ai-policy.md)
- **Mimari Karar Kayıtları (ADR):** [`docs/decisions/`](docs/decisions/)
- **39 Görevlik Tam Backlog ve Kapsam Haritası:** [`docs/backlog.md`](docs/backlog.md) (`docs/backlog.json`)
