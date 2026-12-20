# 🐝 HiveITU — 5 Kişilik Ekip Kurulum, Görev Alma ve Çalışma Rehberi

Bu rehber, 5 ekip üyesinin kendi bilgisayarında projeyi sıfırdan kurması, AI agent'larla (**Claude Code `AI-01`** ve **Gemini / Antigravity `AI-02`**) birbirinin kodunu bozmadan paralel çalışması ve tek ana repoda (`AI-Victims/hiveitu`) çalışması için hazırlanmıştır.

---

## 🧭 1. Tek Ana Repo: `AI-Victims/hiveitu`

Kod, raporlar, issue'lar, proje board'u ve PR'lar tek repoda durur: **`https://github.com/AI-Victims/hiveitu`**. Hoca ve asistan (TA) da bu repoyu izler. Bilgisayarınızdaki klasörün tek bir `remote`'u (`origin`) vardır.

> **Eski resmi repo:** Dönemin başında raporlar `itu-itis23-bastugy22/SoftwareEng-ai-magdurlari` reposundaydı. Hocanın kararıyla raporlar commit geçmişleriyle birlikte bu repoya taşındı (#57); ders rehberindeki yollarla [`docs/`](docs/) altında durur (#380). O repoya artık push yapılmaz, PR açılmaz.

### Ekip Üyeleri ve Rolleri

| Kod | Ekip Üyesi | GitHub Kullanıcı Adı | Rolü |
|---|---|---|---|
| **M-01** | Yusuf Ensar Baştuğ (150220108) | `@itu-itis23-bastugy22` | Backend, Mobile & DevOps Developer / Project Manager |
| **M-02** | Cemalcan Sağlam (150220721) | `@itu-itis22-saglamc22` | Mobile & Frontend Developer / Product Owner |
| **M-03** | Hamza Can (150220005) | `@itu-itis23-canha22` | Backend & AI Integration Developer / Scrum Master |
| **M-04** | Furkan Efe Öztürk (150230095) | `@itu-itis24-ozturkf23` | Frontend Developer (Web) & UI/UX Designer / Documentation Lead |
| **M-05** | Cenk Halis (150230711) | `@itu-itis23-halisc23` | Backend, Mobile & DevOps Developer / QA Lead |

---

## 🛠️ 2. İlk Kurulum (Herkes Kendi Bilgisayarında 1 Kez Yapar)

### Adım 2.1 — Gerekli Araçları Kurun
Bilgisayarınızda **Git**, **Python 3.12**, **Node.js 22 (ve pnpm)**, **Docker Desktop** ve **GitHub CLI (`gh`)** kurulu olmalıdır.

**Windows (PowerShell):**
```powershell
winget install --id Git.Git
winget install --id Python.Python.3.12
winget install --id OpenJS.NodeJS.LTS
winget install --id GitHub.cli
npm install -g pnpm
```

**macOS (Homebrew) / Linux:**
```bash
brew install git python@3.12 node@22 pnpm gh
```

### Adım 2.2 — Git Kimliğinizi, Log Saklama Süresini (`365 Gün`) ve GitHub CLI Girişinizi Yapın
Commit'lerinizin kendi GitHub profilinizle eşleşmesi için GitHub kullanıcı adınızı ve GitHub hesabınıza bağlı `@itu.edu.tr` e-postanızı tanımlayın:

```bash
git config --global user.name "itu-itisXX-kullaniciadiniz"
git config --global user.email "kullaniciadiniz@itu.edu.tr"

# GitHub CLI ile tarayıcı üzerinden giriş yapın:
gh auth login
# Seçimler: GitHub.com -> HTTPS -> Yes -> Login with a web browser
```

> **🚨 ÇOK ÖNEMLİ (Claude Code 30 Günlük Log Silmesini Engelleme):**
> Claude Code varsayılan olarak yerel kullanım loglarını 30 gün sonra siler. Dönem boyunca tüm token verilerinizin korunması için projeyi klonladıktan hemen sonra şu komutu **1 kez mutlaka çalıştırın** (`~/.claude/settings.json` içine `"cleanupPeriodDays": 365` ekler):
> ```bash
> python scripts/ai_usage_report.py --setup-logs
> ```

### Adım 2.3 — Projeyi Klonlayın ve `gh`'nin Varsayılan Reposunu Seçin

```bash
# 1. Ana repoyu klonlayın (bu otomatik olarak 'origin' olur)
git clone https://github.com/AI-Victims/hiveitu.git
cd hiveitu

# 2. gh komutlarının (ve task.py'nin) bu repoyu kullanmasını sağlayın
gh repo set-default AI-Victims/hiveitu

# 3. Bağlantıyı doğrulayın
git remote -v
```
`git remote -v` çıktısında yalnızca şunları görmelisiniz:
```text
origin  https://github.com/AI-Victims/hiveitu.git (fetch)
origin  https://github.com/AI-Victims/hiveitu.git (push)
```
Eski kurulumdan kalan bir `softeng` remote'unuz varsa kaldırın: `git remote remove softeng`.

### Adım 2.4 — Ortam Değişkenlerini ve Backend Sanal Ortamını Kurun

**Windows (PowerShell):**
```powershell
copy .env.example .env
cd services\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd ..\..

# Kurulumun sağlam olduğunu tek komutla test edin:
python scripts/verify.py
```

**macOS / Linux:**
```bash
cp .env.example .env
cd services/api
python3.12 -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -e ".[dev]"
cd ../..

# Kurulumun sağlam olduğunu tek komutla test edin:
python3 scripts/verify.py
```

---

## 📋 3. Görev (Task) Alma ve AI Agent ile Çalışma

Kimse `main` dalında doğrudan kod yazmaz. Her görev bir **GitHub Issue** numarasıyla başlar.

### Adım 3.1 — Sıradaki Başlanabilir Görevleri Görün
Bağımlılıkları tamamlanmış ve henüz kimsenin almadığı görevleri listelemek için:

```bash
python scripts/task.py next
```
Belirli bir alanı filtrelemek için:
```bash
python scripts/task.py next --area backend
python scripts/task.py next --area web
python scripts/task.py next --area mobile
```
Şu anda ekipte kimin hangi görev üzerinde çalıştığını görmek için:
```bash
python scripts/task.py status
```

### Adım 3.2 — Görevi Sahiplenin ve Branch Açın
Örneğin Issue `#2` üzerinde çalışacaksanız:

```bash
python scripts/task.py start 2
```
Bu komut otomatik olarak:
1. Issue `#2`'nin başkasına atanmış olup olmadığını kontrol eder (çakışmayı önler).
2. Issue'yu GitHub'da **size atar (`Assignee`)** ve etiketini `status:in-progress` yapar.
3. Bilgisayarınızda `feat/2-...` adında yeni bir branch açar.

> **💡 İpucu (Aynı Bilgisayarda İki AI Agent Paralel Çalıştırma):**
> Aynı anda iki farklı görevde iki ayrı agent çalıştırmak isterseniz `--worktree` bayrağını kullanın:
> ```bash
> python scripts/task.py start 5 --worktree
> ```
> Bu komut `.worktrees/` altında tamamen izole ikinci bir çalışma klasörü açar; iki agent birbirinin dosyalarını asla bozmaz.

### Adım 3.3 — AI Agent'a (`Claude Code` veya `Antigravity / Gemini`) Ne Söylemelisiniz?

Kullandığınız AI agent aracında proje klasörünü açın. Agent'larımız repodaki [`AGENTS.md`](AGENTS.md) kurallarını ve [`.agents/skills/`](.agents/skills/) altındaki becerileri otomatik okur.

**Oturuma Başlarken Agent'a Verilecek Komut:**
> *"Issue #2 için `start-task` skill'ini uygula. Issue kapsamını (`Scope`), kabul kriterlerini ve varsa son Devir Notunu oku, bana kısa uygulama planını çıkar."*

**Çalışırken Altın Kurallar:**
- Her Issue'nun içinde **Kapsam (`Scope`)** listesi vardır. Agent yalnızca o klasörlere dokunabilir.
- Başka bir backend modülünün iç dosyaları (`models.py`, `service.py`) doğrudan import edilemez; yalnızca `app.modules.<modül>.public` kullanılabilir.

**Oturum Biterken (İş Bitse de Yarım Kalsa da) Agent'a Verilecek Komut:**
> *"`finish-task` skill'ini uygula."*

Agent bu komutla:
1. `origin/main` üzerine rebase yapar.
2. `python scripts/verify.py` ile tüm testleri, lint kurallarını ve OpenAPI sözleşmesini kontrol eder.
3. PR açıklamasındaki **🤖 AI Kullanım Raporu** tablosunu doldurur.
4. Issue altına **🔁 Devir Notu** (ne yapıldı, ne kaldı, bir sonraki adım ne) yazar. Böylece siz veya başka bir ekip arkadaşı sonraki oturumda sıfır kayıpla devam eder.

---

## 🚀 4. Push Etme, Pull Request Açma ve AI Kullanım Raporu

### Adım 4.1 — Yerel Doğrulamayı Çalıştırın
Push etmeden önce mutlaka çalıştırın:
```bash
python scripts/verify.py
```
`✅ Tüm doğrulama adımları başarıyla geçti!` mesajını gördüğünüzden emin olun.

### Adım 4.2 — Token Kullanımınızı `ccusage` veya `tokscale` ile Ölçün ve Kaydedin

Hocanın duyurusu gereği token sayıları **tahmini (`~50k` gibi) yazılamaz**; yerel loglardan ([`ccusage`](https://ccusage.com/) veya [`tokscale`](https://github.com/junhoyeo/tokscale)) ya da hesabınızın Online Usage sayfasından **tam sayı** olarak alınmalı ve **yalnızca bu dersin projesine (`hiveitu`) ait oturumlar** raporlanmalıdır:

```bash
# Seçenek 1: ccusage (Referans Araç) ile oturum bazlı token'ları görme
npx ccusage@latest session

# Seçenek 2: Tokscale (Claude Code, Codex ve Antigravity destekler)
npx tokscale@latest
```

> **💡 Sadece Bu Dersin Projesini Filtreleme:**
> Başka dersler veya kişisel projeler için kullandığınız oturumları **rapora dahil etmeyin.** `ccusage` / `tokscale` çıktısında yalnızca `hiveitu` (eski oturumlar için `SoftwareEng-ai-magdurlari`) klasörüne ait oturumların token sayılarını alın.
> İsterseniz `npx ccusage@latest session --json > ccusage.json` çıktısını şu komutla otomatik filtreleyebilirsiniz:
> ```bash
> python scripts/ai_usage_report.py --import-ccusage ccusage.json
> ```

**PR'sız AI Kullanımının Kaydı (`log`):**
Kural [`docs/ai-policy.md` §3](docs/ai-policy.md#3-zorunlu-pr-takibi-ve-raporlama)'tedir. Kısaca:

- **PR'lı işin tek kaydı, PR açıklamasındaki AI Kullanım Raporu tablosudur.** Feature PR'larında `log` çalıştırmayın. Çalıştırırsanız `--summary` aynı işi iki kez sayar.
- `log` yalnızca PR'ı olmayan AI kullanımı içindir:
  - AI destekli PR incelemesi (`review-pr` skill'i),
  - doğrulama oturumu,
  - bir PR'a bağlı olmayan sohbet (araştırma, rapor, wireframe, claude.ai sohbeti).
- `log`, [`docs/ai-sessions.json`](docs/ai-sessions.json) ve [`docs/AI_USAGE_REPORT.md`](docs/AI_USAGE_REPORT.md) dosyalarını birlikte yazar. Bu kayıtları kendi küçük PR'ında gönderin.

Örnek: #132'nin AI destekli incelemesini kaydetmek:

```bash
python scripts/ai_usage_report.py log \
  --member "M-03 (@itu-itis23-canha22)" \
  --task "#132 incelemesi" \
  --tool "Claude Code (AI-01)" \
  --model "claude-opus-5-5" \
  --source "ccusage" \
  --ratio "50/50" \
  --input-tokens 48210 \
  --output-tokens 6130 \
  --total-tokens 54340 \
  --review-minutes 15
```

### Adım 4.3 — Branch'inizi Push Edin
```bash
git add -A
git commit -m "feat(courses): add want-to-take counter endpoint (#12)"
git push -u origin HEAD
```

### Adım 4.4 — Pull Request Açın ve Zorunlu AI Kullanım Raporunu Doldurun
GitHub'da `AI-Victims/hiveitu` reposunda PR açın (veya `gh pr create --fill` kullanın).
PR şablonundaki şu tabloyu **tam sayılarla doldurmanız zorunludur** (`~` veya `k` kısaltması kullanılırsa CI hata verir):

| Alan | Örnek Değer | Açıklama |
|---|---|---|
| **AI Aracı** | `Claude Code (AI-01)` / `Antigravity-Gemini (AI-02)` | Kullandığınız araç |
| **Model** | `claude-sonnet-4-6` / `gemini-2.5-pro` | Kullandığınız model |
| **Ölçüm Kaynağı** | `ccusage` / `tokscale` / `Online Usage Page` | Veriyi aldığınız referans araç |
| **Proje Filtresi Doğrulaması** | `[x] Yalnızca hiveitu / SoftwareEng-ai-magdurlari oturumları dahil edildi` | Diğer projelerin karıştırılmadığı onayı |
| **Input + Cache Token** | `128450` | Giriş + önbellek token sayısı |
| **Output Token** | `14320` | Çıkış token sayısı |
| **Token Kullanımı (toplam)** | `142770` | **Tam sayı** (`~` veya `k` yasak) |
| **İnsan İnceleme Süresi (dk)** | `25` | İnceleme ve düzeltme süresi (dk) |
| **Hedef AI / İnsan Oranı** | `80/20` | Kod: `80/20`, Rapor/UI/Değerlendirme: `50/50`, Release: `25/75`, Saha/PM: `0/100` |
| **İnceleyen İnsan Onayı** | `[x] Kod ve testler satır satır incelendi` | İnsan sorumluluk onayı |

---

## 📄 5. Raporlar (Teslim Dokümanları)

Ders raporları ders rehberindeki adlarla [`docs/`](docs/) altındadır: `Charter.md`, `ProjectPlan.md`, `RequirementsSpec.md`, `RequirementsAnalysis.md`, `DesignSpec.md` (görselleriyle; Design Spec görselleri `ds_` ön ekli). Her teslim rehberdeki dalda (`docs/design-spec` gibi) yazılır ve release'in hedefi o PR dalıdır. Rapor değişiklikleri de kod gibi yapılır: issue → `python scripts/task.py start <no>` ile açılan branch → PR → ekip onayı → merge.

> **Önemli:** Raporların eski commit geçmişi bu repoda durur (`git log --follow docs/ProjectPlan.md`). Raporları başka klasöre taşıyan veya yeniden yazan değişiklikleri ayrı ve küçük bir PR'da yapın.

---

## ⚡ 6. Günlük Hızlı Komut Kopya Kağıdı (Cheat Sheet)

| Ne Yapmak İstiyorum? | Çalıştırılacak Komut |
|---|---|
| Sıradaki hazır görevleri gör | `python scripts/task.py next` |
| Kim hangi görevde çalışıyor gör | `python scripts/task.py status` |
| Issue `#14`'ü al ve branch aç | `python scripts/task.py start 14` |
| `main`'deki son değişiklikleri kendi branch'ime al | `git fetch origin && git rebase origin/main` |
| Tüm testleri, lint'i ve OpenAPI sözleşmesini doğrula | `python scripts/verify.py` |
| Branch'imi ana repoya (`hiveitu`) gönder | `git push -u origin HEAD` |
| Dönem içi/sonu toplam AI Token ve İnceleme Süresi raporunu üret | `python scripts/ai_usage_report.py --summary` |
