---
name: finish-task
description: Bir çalışma oturumunu bitirirken (iş tamamlansa da yarım kalsa da) kullan. Rebase eder, doğrulamaları çalıştırır, push eder, PR açıklamasını ve AI kullanım raporunu doldurur, issue'ya devir notu yazar.
---

# Oturumu Bitirme

Kural: **Hiçbir oturum devir notu yazılmadan bitmez.** Bir sonraki oturum (sen, ekip arkadaşın veya başka bir agent) yalnızca issue'ya bakarak kaldığın yerden devam edebilmeli.

## 1. Güncelle
```bash
git fetch origin
git rebase origin/main
```
Conflict çıkarsa kök `AGENTS.md` §5'i uygula:
- `contracts/openapi.json` → `python services/api/scripts/export_openapi.py`
- `packages/shared/src/generated/**` → `pnpm contract:generate`
- `pnpm-lock.yaml` → main tarafını al, `pnpm install`
- Alembic multiple heads → `db-migration` skill'i
- Başkasının kodu → **kendin çözme**, kullanıcıya göster

## 2. Doğrula
```bash
python scripts/verify.py          # değişen alanlar
python scripts/verify.py --db     # migration varsa (MySQL çalışıyor olmalı)
```
Kırmızıysa düzelt. Düzeltemiyorsan bunu devir notunda **açıkça** yaz ve PR'ı draft bırak. Testi skip'leyerek yeşile çevirme.

## 3. Öz-inceleme
`git diff origin/main...HEAD` çıktısını oku ve kontrol et:
- [ ] Yalnızca issue Kapsamı içindeki dosyalar mı değişti?
- [ ] Debug kodu, `print`, `console.log`, yorum satırına alınmış kod, TODO bırakılmadı mı?
- [ ] Sır/anahtar yok mu? Yeni env değişkeni `.env.example`'a eklendi mi?
- [ ] Yeni endpoint'lerde yetki kontrolü ve testleri var mı?

## 4. Commit ve push
```bash
git add -A
git commit -m "feat(<modül>): <ne yapıldı> (#<no>)"
git push --force-with-lease      # rebase sonrası gerekli; ASLA main'e değil
```

## 5. AI Token Ölçümü ve PR Açıklaması (PR'sız kullanım: `log`)
1. Kullanıcıdan `npx ccusage@latest` veya `npx tokscale@latest` (ya da online usage sayfası) üzerinden **yalnızca bu projeye (`hiveitu` / `SoftwareEng-ai-magdurlari`) ait oturumun tam token sayılarını** (`Input+Cache`, `Output`, `Toplam`) ve **İnsan İnceleme Süresini (dk)** iste. **Asla `~50k` gibi tahmini sayı yazma.**
2. **Feature PR'ında `log` çalıştırma.** PR'lı işin tek kaydı, 3. adımda doldurulan PR tablosudur; `--summary` PR tablolarını ve `docs/ai-sessions.json`'u topladığı için aynı işi JSON'a da yazmak onu iki kez saydırır. Ayrıca log dosyalarını değiştirmek feature PR'ını Kapsam dışına taşır ve diğer PR'larla conflict çıkarır (bkz. `docs/ai-policy.md` §3).
   `log` **yalnızca PR'ı olmayan kullanım** için (AI destekli PR incelemesi, doğrulama oturumu, PR'a bağlı olmayan sohbet) ve **kendi küçük PR'ında** kullanılır:
   ```bash
   python scripts/ai_usage_report.py log \
     --member "M-0X (@itu-itis...)" \
     --task "#<no>" \
     --tool "<Claude Code (AI-01) | Antigravity-Gemini (AI-02)>" \
     --model "<model-adi>" \
     --source "<ccusage | tokscale | Online Usage Page>" \
     --ratio "<80/20 | 50/50 | 25/75 | 0/100>" \
     --input-tokens <input_ve_cache_tam_sayi> \
     --output-tokens <output_tam_sayi> \
     --total-tokens <toplam_tam_sayi> \
     --review-minutes <dakika>
   ```
3. Bu branch'in açık PR'ı yoksa (`gh pr list --head <branch>` boşsa) önce aç; varsa ikincisini açma:
   ```bash
   gh pr create --draft --title "<tip>(<modül>): <ne yapıldı> (#<no>)" --body-file .github/PULL_REQUEST_TEMPLATE.md
   ```
   Sonra `gh pr view --json number,body` ile PR gövdesini al ve `.github/PULL_REQUEST_TEMPLATE.md` içindeki tüm başlıkları (özellikle `Ölçüm Kaynağı`, `Input + Cache Token`, `Output Token`, `Token Kullanımı (toplam)`) tam sayılarla doldur:
   ```bash
   gh pr edit <pr-no> --body-file pr-body.md
   ```

## 6. Durumu ayarla
- İş tamam ve DoD karşılanıyorsa: `gh pr ready <pr-no>` ve `gh issue edit <no> --add-label status:review --remove-label status:in-progress`
- İş yarım kaldıysa PR draft kalır, etiket `status:in-progress` kalır.
- Engellendiysen: `gh issue edit <no> --add-label status:blocked` ve nedenini devir notuna yaz.

## 7. Devir Notu (zorunlu)
```bash
gh issue comment <no> --body-file handoff.md
```
Şablon:
```markdown
### 🔁 Devir Notu — YYYY-MM-DD — @<github-kullanıcısı> (<Claude Code | Antigravity | ...>)
**Durum:** Devam ediyor | PR incelemede | Engellendi
**Branch / PR:** `<branch>` / #<pr-no>

**Yapılanlar**
- ...

**Kalanlar**
- [ ] ...

**Kararlar ve varsayımlar**
- ...

**Dikkat / riskler / kırmızı testler**
- ...

**Sonraki adım (ilk yapılacak iş)**
- ...
```
