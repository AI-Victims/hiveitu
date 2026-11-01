# 🐝 HiveITU — İTÜ Kampüs, Ders Talebi ve Topluluk Platformu

> ### 📌 [👉 5 Kişilik Ekip Kurulum, Görev Alma ve Çift Repo (`hiveitu` + `SoftwareEng-ai-magdurlari`) Çalışma Rehberi (`EKIP_REHBERI.md`)](EKIP_REHBERI.md)
> **Ekip üyeleri (`M-01..M-05`) projeyi kendi bilgisayarlarına kurarken, task alırken ve hocanın izlediği repoyu güncellerken önce yukarıdaki rehberi okumalıdır.**

Yalnızca `@itu.edu.tr` e-posta adresleriyle kayıt olunabilen; ders talebi ve kontenjan takibini, toplu dilekçeleri (Claude Haiku 5.5 + PDF), ders topluluklarını, çalışma gruplarını, AI ders slayt asistanını (`pypdf` + `sentence-transformers` + `Chroma`), sosyal ilanları, kampüs etkinlik haritasını ve rozet oyununu birleştiren hibrit web ve mobil uygulama.

---

## 🚀 Hızlı Başlangıç (5 Kişilik Ekip İçin)

### 1. Ortamı Çalıştır
```bash
cp .env.example .env
docker compose up -d              # MySQL 8 + FastAPI (http://localhost:8000/docs)
```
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

## 🧭 Önemli Bağlantılar

- **Agent Anayasası (Claude Code & Gemini/Antigravity ortak):** [`AGENTS.md`](AGENTS.md)
  - Alan kuralları: [`services/api/AGENTS.md`](services/api/AGENTS.md) · [`apps/web/AGENTS.md`](apps/web/AGENTS.md) · [`apps/mobile/AGENTS.md`](apps/mobile/AGENTS.md) · [`packages/shared/AGENTS.md`](packages/shared/AGENTS.md)
- **Agent Skill'leri:** [`.agents/skills/`](.agents/skills/) (`start-task`, `finish-task`, `api-contract-change`, `db-migration`, `review-pr`)
- **Mimari ve 5 Kişilik İş Akışı:** [`docs/architecture.md`](docs/architecture.md) · [`docs/workflow.md`](docs/workflow.md) · [`docs/ai-policy.md`](docs/ai-policy.md)
- **Mimari Karar Kayıtları (ADR):** [`docs/decisions/`](docs/decisions/)
- **39 Görevlik Tam Backlog ve Kapsam Haritası:** [`docs/backlog.md`](docs/backlog.md) (`docs/backlog.json`)
