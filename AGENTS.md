# AGENTS.md — HiveITU

> Bu dosya bu repoda çalışan **tüm AI agent'lar** (Claude Code, Antigravity/Gemini, diğerleri) ve insanlar için bağlayıcıdır.
> Alan bazlı ek kurallar: [`services/api/AGENTS.md`](services/api/AGENTS.md) · [`apps/web/AGENTS.md`](apps/web/AGENTS.md) · [`apps/mobile/AGENTS.md`](apps/mobile/AGENTS.md) · [`packages/shared/AGENTS.md`](packages/shared/AGENTS.md)

**HiveITU**: Yalnızca `@itu.edu.tr` adresleriyle kayıt olunan; ders talebi, dilekçe, topluluk, etkinlik, ilan ve kampüs rozet oyununu birleştiren web + mobil uygulama.
Mimari: [`docs/architecture.md`](docs/architecture.md) · Çalışma akışı: [`docs/workflow.md`](docs/workflow.md) · AI politikası: [`docs/ai-policy.md`](docs/ai-policy.md) · Kararlar: [`docs/decisions/`](docs/decisions/)

---

## 1. Altın Kurallar (ihlal = PR reddi)

1. **Issue yoksa kod da yok.** Her değişiklik bir GitHub issue'suna bağlıdır. Yalnızca issue'nun **Kapsam** bölümündeki yollara dokun. Kapsam dışı bir ihtiyaç doğarsa kodlama; issue'ya not düş ve kullanıcıya yeni issue öner.
2. **`main`'e asla doğrudan commit/push yapma.** Force push yalnızca kendi branch'ine ve yalnızca `--force-with-lease` ile.
3. **Testleri silme, `skip`'leme, zayıflatma; coverage'ı düşürme.** Kırılan bir test başkasının çalışan kodunu koruyor olabilir. Önce nedenini anla.
4. **Modül sınırlarını aşma.** Backend: başka modülden yalnızca `app.modules.<x>.public`. Frontend: başka feature'dan yalnızca `features/<x>/index.ts`. (CI ve lint bunu zorunlu kılar.)
5. **Üretilen dosyaları elle düzenleme:** `contracts/openapi.json`, `packages/shared/src/generated/**`, `pnpm-lock.yaml`. Conflict olursa yeniden üret (bkz. §5).
6. **Sırları commit etme.** Yeni ortam değişkeni → `.env.example` + `services/api/app/core/config.py`.
7. **ADR'ler bağlayıcıdır.** `docs/decisions/` içindeki bir kararı tersine çevirme. Gerekirse yeni ADR öner (issue aç, insan karar verir).
8. **Hot file'lara dokunacaksan ayrı, küçük bir PR aç** (bkz. §4).
9. **Yeni bağımlılık** eklemeden önce kullanıcıya sor. Gerekçeyi PR açıklamasına yaz. Expo paketleri yalnızca `npx expo install` ile eklenir.
10. **Emin değilsen dur ve insana sor.** Varsayım yaptıysan PR'da "Varsayımlar" başlığında belirt. AI asla PR onaylamaz (`gh pr review --approve` yasak) ve asla merge etmez.

## 2. Oturum Protokolü

Her oturum (yeni kişi, aynı kişinin yeni oturumu, yarım kalan iş) aynı şekilde başlar ve biter.

**Başlangıç → `start-task` skill'ini uygula.** Özetle:
1. `git fetch origin` · çalışma ağacı temiz mi kontrol et.
2. Görev belli değilse `python scripts/task.py next` → listeyi kullanıcıya göster, **kullanıcı seçsin**.
3. `python scripts/task.py start <issue-no>` → sahiplenir, branch açar (veya mevcut branch'ten devam eder). PR açmaz.
4. `gh issue view <no> --comments` → kabul kriterleri + **son Devir Notu**.
5. İlgili alanın `AGENTS.md`'sini ve issue'nun bağımlı olduğu PR'ları oku → kısa plan yaz → kullanıcı onaylasın → plan'ı issue'ya yorum olarak ekle.

**Çalışırken:** Küçük, mantıklı commit'ler at. Uzun oturumlarda `git fetch && git rebase origin/main` yap.

**Bitiş → `finish-task` skill'ini uygula.** Özetle:
1. `git rebase origin/main` → `python scripts/verify.py` **yeşil olmalı**.
2. Push → açık PR yoksa `gh pr create --draft` → PR açıklamasını doldur (AI Kullanım Raporu dahil; token ve inceleme süresini kullanıcıdan iste).
3. İş bittiyse `gh pr ready`; bitmediyse draft kalsın.
4. **Her durumda** issue'ya Devir Notu yaz (şablon `finish-task` skill'inde). Bir sonraki oturum (sen veya başkası) yalnızca bu nota bakarak devam edebilmeli.

## 3. Komutlar

| Amaç | Komut |
|---|---|
| Sıradaki uygun görevler | `python scripts/task.py next [--area backend] [--module T-03]` |
| Görevi al / devam et | `python scripts/task.py start <no> [--worktree]` |
| Üzerimdeki işler | `python scripts/task.py status` |
| **Tüm yerel kontroller (PR öncesi zorunlu)** | `python scripts/verify.py` (`--all`, `--area backend`, `--db`) |
| DB'yi başlat | `docker compose up -d db` |
| Backend'i çalıştır | `cd services/api && uvicorn app.main:app --reload` → http://localhost:8000/docs |
| Backend testleri | `cd services/api && pytest --cov` |
| OpenAPI sözleşmesini üret | `python services/api/scripts/export_openapi.py` |
| TS istemcisini üret | `pnpm contract:generate` |
| Migration oluştur | `cd services/api && alembic revision --autogenerate -m "<açıklama>"` (bkz. `db-migration` skill) |
| Web / Mobil | `pnpm --filter @hiveitu/web dev` · `pnpm --filter @hiveitu/mobile start` |

## 4. Repo Haritası ve Hot File'lar

```
apps/web/            React + Vite + MUI (tüm özellikler + admin + embed modu)
apps/mobile/         Expo (native: auth, rozet, harita/etkinlik, ilan, bildirim, profil; dersler: WebView)
packages/shared/     OpenAPI'den üretilen TS tipleri + API istemcisi
packages/tokens/     Tasarım token'ları (renk, boşluk, tipografi) — web ve mobil ortak
services/api/        FastAPI · app/modules/<modül>/ · alembic/ · tests/
contracts/           openapi.json (ÜRETİLİR)
docs/                mimari, akış, ADR'ler, backlog
scripts/             task.py, verify.py, github_bootstrap.py, ai_usage_report.py
.agents/skills/      Agent skill'leri (Claude Code için .claude/skills/ bunlara yönlendirir)
```

**Hot file'lar** (herkesin işini etkiler: ayrı küçük PR, hızlı review, CODEOWNERS onayı):
- `services/api/app/core/**`, `services/api/app/db/**`, `services/api/alembic/env.py`, `services/api/pyproject.toml`
- `apps/web/src/app/**` (shell, provider'lar, router), `apps/web/src/components/**` (ortak UI)
- `apps/mobile/app/_layout.tsx`, `apps/mobile/app/(tabs)/_layout.tsx`, `apps/mobile/src/components/**`
- `packages/tokens/**`, `packages/shared/src/client/**`
- `package.json` (tüm workspace'ler), `docker-compose.yml`, `.github/**`, `AGENTS.md` dosyaları, `docs/decisions/**`

Yeni modül, route veya ekran eklemek merkezi bir dosyayı düzenlemeyi **gerektirmez** (otomatik keşif). Bkz. alan `AGENTS.md`'leri.

## 5. Conflict Çözüm Kuralları

| Dosya | Yapılacak |
|---|---|
| `contracts/openapi.json` | Herhangi bir tarafı kabul et → `python services/api/scripts/export_openapi.py` |
| `packages/shared/src/generated/**` | Herhangi bir tarafı kabul et → `pnpm contract:generate` |
| `pnpm-lock.yaml` | `main` tarafını kabul et → `pnpm install` |
| Alembic "multiple heads" | `db-migration` skill'i: **kendi** migration'ının `down_revision`'ını yeni head'e çek |
| Başka birinin yazdığı kod | Kendi başına çözme. Kullanıcıya göster, gerekirse kodun sahibine (CODEOWNERS) sor |

## 6. Definition of Done

- [ ] Issue'daki tüm kabul kriterleri karşılandı.
- [ ] Yeni/değişen davranış için test var (backend: başarılı yol + yetkisiz + yasak rol + validasyon).
- [ ] `python scripts/verify.py` yeşil. CI yeşil.
- [ ] API değiştiyse `contracts/openapi.json` ve `packages/shared` yeniden üretildi.
- [ ] Migration varsa: tek, geri alınabilir, upgrade→downgrade→upgrade test edildi.
- [ ] UI metinleri Türkçe. Web'de 360px genişlikte ve embed modunda bozulmuyor (ders özellikleri).
- [ ] PR şablonu eksiksiz (AI aracı, token, inceleme süresi, AI/İnsan oranı).
- [ ] Issue'ya Devir Notu yazıldı.

## 7. Skill'ler (`.agents/skills/`)

| Skill | Ne zaman |
|---|---|
| `start-task` | Her oturumun başında: görev seç, sahiplen, bağlamı oku, planla |
| `finish-task` | Oturum sonunda: doğrula, push, PR, Devir Notu |
| `api-contract-change` | Endpoint eklerken veya istek/yanıt şeklini değiştirirken |
| `db-migration` | Model değişikliği, migration oluşturma, multiple-heads çözümü |
| `review-pr` | AI destekli kod incelemesi (yorum bırakır, onaylamaz) |

## 8. Dil ve Stil

- Kod, tanımlayıcılar, commit tipleri: İngilizce. UI metinleri: Türkçe. Doküman/yorum: Türkçe olabilir.
- Commit: `feat(courses): add want-to-take endpoint (#42)` (Conventional Commits + issue no).
- Ayrıntılar: [`docs/conventions.md`](docs/conventions.md).
