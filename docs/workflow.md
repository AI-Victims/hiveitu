# 5 Kişilik Ekip + AI Agent Çalışma Akışı

Bu rehber, 5 ekip üyesinin **aynı anda veya farklı zamanlarda** Claude Code (`AI-01`) ve Gemini / Antigravity (`AI-02`) ile birbirinin kodunu bozmadan nasıl çalışacağını açıklar.

## 1. Önerilen 5 Kişilik Alan Dağılımı (CODEOWNERS ile Uyumlu)

Herkes her modüle katkıda bulunabilir ancak sıcak dosyaların (hot files) ve PR incelemelerinin hızlı ilerlemesi için birincil sorumluluklar şöyle ayrılmıştır:

| Rol Kodu | Odak Alanı | Birincil Modüller |
|---|---|---|
| **Dev-1** | Backend Çekirdeği, DB, Auth, Ders & Topluluk API | `F-02`, `F-03`, `T-01` (API), `T-02` (API), `T-03` (API), `T-05` (API) |
| **Dev-2** | AI Servisleri (Claude/Gemini), RAG, Dilekçe, Moderasyon API | `F-09`, `T-04` (API+AI+PDF), `T-06` (RAG+Chroma), `T-12` (API+AI Mod), `T-07..T-10` (API desteği) |
| **Dev-3** | Web Çekirdeği, Paylaşılan SDK, Ders Özellikleri UI & Embed Modu | `F-01`, `F-04`, `F-05`, `T-11.2` (Web Embed), `T-02..T-06` (Web UI) |
| **Dev-4** | Web Sosyal/Harita/Profil UI, Admin Paneli, Playwright E2E | `T-01` (Web), `T-07..T-10` (Web), `T-12` (Admin Web), `Q-02` (E2E) |
| **Dev-5** | Mobil (Expo) Çekirdeği, Native Ekranlar, Rozet Oyunu, WebView Köprüsü | `F-06`, `T-01` (Mobil), `T-07..T-10` (Mobil Native), `T-11.3` (Mobil WebView) |

## 2. Oturum Yaşam Döngüsü (Adım Adım)

### Adım 1 — Görev Seç ve Kilitle (`start-task`)
```bash
python scripts/task.py next                 # Bağımlılıkları bitmiş hazır görevleri gör
python scripts/task.py start <issue-no>     # Issue'yu kendine ata, branch aç
```
Aynı bilgisayarda **iki farklı AI agent'ı aynı anda** iki farklı görevde çalıştıracaksan:
```bash
python scripts/task.py start 18 --worktree  # .worktrees/feat-18-... altında izole klasör açar
```

### Adım 2 — Agent ile Planla ve Kodla
Agent'ına sadece şunu söylemen yeterli:
> *"Issue #18 için `start-task` skill'ini uygula, kapsamı ve son devir notunu oku, plan çıkar."*

Agent:
1. Issue gövdesindeki **Kapsam (Scope)** yollarını ve önceki **Devir Notu**'nu okur.
2. Yalnızca izin verilen klasörlerde kodu ve testleri yazar.
3. API şeması değiştiyse `python services/api/scripts/export_openapi.py` ve `pnpm contract:generate` çalıştırır.

### Adım 3 — Doğrula ve Devir Notu Bırak (`finish-task`)
Oturum biterken (iş tamamlanmış olsa da, **yarım kalmış olsa da**):
> *"`finish-task` skill'ini uygula."*

Agent:
1. `git fetch origin && git rebase origin/main` yapar.
2. `python scripts/verify.py` çalıştırır (Ruff + Pytest ≥%70 + Mimari Sınır + OpenAPI kontrolü).
3. PR açıklamasındaki **AI Kullanım Raporu** tablosunu (token kullanımı + senin inceleme süren) doldurur.
4. Issue'ya standart **🔁 Devir Notu** yorumunu yazar. Böylece 3 saat sonra başka bir arkadaşın (veya senin yeni bir agent oturumun) aynı issue'yu açtığında "Sonraki adım" satırından sıfır kayıpla devam eder.
