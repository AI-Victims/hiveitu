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

## 5. PR açıklamasını doldur
`gh pr view --json number,body` ile mevcut gövdeyi al ve şablondaki tüm başlıkları doldur:
- Özet, değişen alanlar, nasıl test edildi, varsayımlar, ekran görüntüsü (UI ise)
- **AI Kullanım Raporu:** `AI aracı` ve `Model` alanlarını sen doldur. `Token kullanımı (toplam)` ve `İnsan inceleme süresi (dk)` değerlerini **kullanıcıya sor**, uydurma. `AI / İnsan oranı` issue'daki `AI-Effort` değeridir (ör. `80/20`).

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
