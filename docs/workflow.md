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

## 3. GitHub Project Board Otomatik Senkronizasyonu

Issue, PR ve review hareketleri [`.github/workflows/project-sync.yml`](../.github/workflows/project-sync.yml) ve [`scripts/project_sync.py`](../scripts/project_sync.py) tarafından **AI-Victims Project #1 (`HiveITU`)** panosundaki `Status` sütunuyla otomatik senkronize edilir (#166, PR #170).

### 3.1. Kurulum ve Repo Ayarları

Ayarlar GitHub üzerinde **Settings → Secrets and variables → Actions** altından yapılır:

| Tür | Ad | Değer / Kapsam | Açıklama |
|---|---|---|---|
| **Secret** | `PROJECT_SYNC_TOKEN` | **60 gün süreli** fine-grained PAT (`Resource owner: AI-Victims`, bitiş: `2027-02-09`) | Sahibi ve yenileme sorumlusu: `@itu-itis22-saglamc22` (M-02). Token tanımlı değilse iş akışı hata vermeden uyarı yazıp senkronu atlar. |
| **Variable** | `ENABLE_PROJECT_SYNC` | `true` | Olay bazlı ve gecelik senkronizasyonu etkinleştirir (`true` değilse yalnızca elle `workflow_dispatch` ile çalışır). |
| **Variable** *(opsiyonel)* | `PROJECT_OWNER` | `AI-Victims` | Varsayılan: repository owner. |
| **Variable** *(opsiyonel)* | `PROJECT_NUMBER` | `1` | Varsayılan: `1`. |

**`PROJECT_SYNC_TOKEN` minimum izin kapsamı:**
- **Repository permissions** *(yalnızca `AI-Victims/hiveitu`)*: `Issues` (`Read-only`), `Pull requests` (`Read-only`), `Contents` (`Read-only`).
- **Organization permissions** *(`AI-Victims`)*: `Projects` (`Read and write`).

**Süresi dolarsa:** Süresi dolmuş bir token secret olarak tanımlı kalmaya devam ettiği için güvenli atlama devreye girmez; ilk GraphQL isteği `HTTP 401` (`GraphQLError`) ile kırmızı biter ve bütün açık PR'larda başarısız kontrol olarak görünür. Çözüm, `@itu-itis22-saglamc22` (M-02) tarafından token'ın aynı minimum kapsamla yenilenip `PROJECT_SYNC_TOKEN` secret'ının güncellenmesidir.

**Güvenlik notu:** İş akışı `scripts/project_sync.py` betiğini her zaman `default_branch` (`main`) üzerinden okur, `permissions: contents: read` kullanır ve secret/girdi değerlerini yalnızca `env:` ile aktarır. `pull_request` olaylarında workflow dosyasının kendisi PR branch'inden okunduğu için token yetkileri yukarıdaki minimum kapsam ve 60 günlük süreyle sınırlandırılır.

### 3.2. İlk / Manuel Tam Senkron (`workflow_dispatch`) ve Gecelik Tarama

Kurulum sonrası ilk toplu hizalama veya onarım için GitHub arayüzünden **Actions → Project Board Sync → Run workflow** (`Branch: main`) kullanılır:

1. `PROJECT_SYNC_TOKEN` secret'ını ve `ENABLE_PROJECT_SYNC=true` değişkenini ekle.
2. Önizleme için **`dry_run: true`**, **`include_closed: true`** seçerek çalıştır ve `Job Summary` tablosunu kontrol et.
3. Gerçek ilk tam senkronizasyon için **`dry_run: false`**, **`include_closed: true`** seçerek tekrar çalıştır.

Parametreler:
- `dry_run` *(varsayılan: `false`)*: Board'a yazmadan yalnızca `Job Summary` önizlemesi üretir.
- `include_closed` *(varsayılan: `false`)*: Kapalı issue ve merge edilmiş PR'ları da `Done` sütununa ekler.
- `closed_since` *(opsiyonel, `YYYY-MM-DD`)*: Kapalı öğeler için alt tarih sınırı (boş bırakılırsa tümü dahil edilir).

Normal çalışma sırasında iş akışı iki biçimde tetiklenir:
- **Olay bazlı:** `issues`, `pull_request` ve `pull_request_review` olaylarında öğe bazlı concurrency grubu (`project-sync-<no>`, `cancel-in-progress: false`) ile ilgili kartları ve bağlı issue'ları anlık günceller.
- **Gecelik güvenlik taraması (`schedule`):** Her gün `04:00 UTC` (`07:00 TRT`, `0 4 * * *`) tüm açık issue ve PR'ları yeniden değerlendirip ardışık olaylarda kaçan kartları düzeltir.

### 3.3. Durum (`Status`) Eşleme Kuralları ve Elle Taşıma Uyarısı

Betik, kartların `Status` değerini aşağıdaki öncelik sırasıyla hesaplar:

| Durum (Issue / PR) | Hedef Sütun | Fallback |
|---|---|---|
| Kapalı issue veya `MERGED` / `CLOSED` PR | `Done` | — |
| `status:blocked` etiketi *(yalnızca issue)* | `Blocked` | `Backlog` |
| `status:review` etiketi *(yalnızca issue)* | `In review` | — |
| Açık non-draft PR (veya `Closes #no` ile bağlı açık non-draft PR): `CHANGES_REQUESTED` | `In progress` | — |
| Açık non-draft PR (veya bağlı açık non-draft PR): `APPROVED` | `Ready to merge` | `In review` |
| Açık non-draft PR (veya bağlı açık non-draft PR): inceleme bekliyor | `In review` | — |
| Draft PR (veya bağlı draft PR) | `In progress` | — |
| `status:in-progress` etiketi *(yalnızca issue)* veya atanmış + tüm bağımlılıkları tamam açık issue | `In progress` | — |
| Atanmamış + tüm `Depends-On` bağımlılıkları tamam açık issue | `Ready` | `Backlog` |
| Açık bağımlılığı kalan issue (atanmış olsa bile) | `Backlog` | — |

- **Bağımlılık notu:** Hem satır içi `Depends-On:` hem de issue formundaki `### Bağımlılıklar (Depends-On)` başlığı okunur. Yalnızca `COMPLETED` kapanan issue'lar ve `MERGED` PR'lar bağımlılığı tamamlar; `NOT_PLANNED` kapanışları kendi kartını `Done` yapar ancak bağlı issue'ları `Ready`'ye terfi ettirmez.

> **⚠️ Önemli — Board'da kartları elle taşımayın:** `Status` sütununun doğruluk kaynağı issue/PR durumu, etiketler, review kararları ve `Depends-On` bağımlılıklarıdır. Bir kart Project Board üzerinde elle başka bir sütuna taşınırsa, ilgili issue/PR üzerindeki **bir sonraki olayda** veya en geç **gecelik taramada (`04:00 UTC`)** betik tarafından etiket/PR/bağımlılık durumuna göre otomatik olarak geri alınır. Kalıcı durum değişikliği için kartı sürüklemek yerine ilgili issue etiketini (`status:blocked`, `status:in-progress`, `status:review`), atamasını veya PR durumunu güncelleyin. PR kartları için durum yalnızca draft/ready, merge/kapanma ve review kararıyla değişir.

### 3.4. `Sprint` (`Iteration`) Alanı

`project-sync.yml` ve `scripts/project_sync.py` yalnızca `Status` alanını yönetir; **`Sprint` (`Iteration`) alanını otomatik olarak değiştirmez**. Sprint planlama, kartların sprint'e atanması ve sprint kapanışları `#63` (`[P-01]`) kapsamında ekip ve PM / Scrum Master (`@itu-itis23-bastugy22`, `@itu-itis23-canha22`) tarafından elle yönetilir.
