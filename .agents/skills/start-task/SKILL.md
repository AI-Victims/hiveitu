---
name: start-task
description: Bir GitHub issue'su üzerinde çalışmaya başlarken veya yarım kalmış bir göreve devam ederken kullan. Her oturumun başında çalıştırılır. Görevi sahiplenir, branch açar, devir notlarını ve bağlamı okur, plan çıkarır.
---

# Görev Başlatma / Devam Etme

Amaç: Hangi kişi veya oturum olursa olsun, işe **aynı bağlamla** başlamak ve başkasının işini ezmemek.

## 1. Ortamı kontrol et
```bash
git fetch origin --prune
git status --porcelain        # boş değilse DUR: kullanıcıya commit'lenmemiş değişiklikleri göster
gh auth status                # başarısızsa kullanıcıdan `gh auth login` iste
```

## 2. Görevi seç
- Kullanıcı issue numarası verdiyse onu kullan.
- Vermediyse `python scripts/task.py next` çalıştır (`--area`/`--module` ile filtrelenebilir). "Başlanabilir" listesini kullanıcıya göster ve **seçimi kullanıcıya bırak**. Kendi başına görev seçme.
- Kullanıcının zaten üzerinde çalıştığı işler için: `python scripts/task.py status`.

## 3. Sahiplen
```bash
python scripts/task.py start <no>            # aynı klasörde branch
python scripts/task.py start <no> --worktree # aynı kişi paralel agent çalıştıracaksa
```
Script şunları yapar: başkasına atanmışsa durur, issue'yu sana atar, `status:in-progress` etiketi ekler ve branch açar (`feat/<no>-<slug>`). Branch uzakta zaten varsa **devam modunda** açar.
- Script **PR açmaz**; PR'ı iş push edilince `finish-task` skill'i (§5) açar.
- Script bağımlılıkları kontrol etmez. Issue'daki `Depends-On` işleri açıksa kullanıcıya bildir (`task.py next` yalnızca bağımlılıkları kapanmış işleri listeler).
- Script "başkasına atanmış" derse **dur** ve kullanıcıya bildir. `--force` yalnızca kullanıcı açıkça isterse kullanılır.

## 4. Bağlamı oku (sırayla, atlamadan)
1. `gh issue view <no> --comments`: Amaç, **Kapsam**, **Kabul Kriterleri**, `Depends-On` ve **en son "Devir Notu"**. Devir notundaki "Sonraki adım" senin ilk işin.
2. Dokunacağın alanın `AGENTS.md` dosyası (`services/api/`, `apps/web/`, `apps/mobile/`, `packages/shared/`).
3. Bağımlı issue'ların merge edilmiş PR'ları: `gh pr list --search "<bağımlı-issue-no>" --state merged` → kullanacağın `public.py` fonksiyonları / endpoint'ler.
4. İlgili ADR'ler (`docs/decisions/`).
5. Devam modundaysan: `git log origin/main..HEAD --oneline` ve `git diff origin/main...HEAD`.

## 5. Plan yap ve onay al
Kısa bir plan yaz:
- Değişecek/eklenecek dosyalar (hepsi Kapsam içinde mi?)
- Endpoint/şema değişiklikleri (varsa `api-contract-change` skill'i gerekir)
- Migration (varsa `db-migration` skill'i)
- Yazılacak testler
- Açık sorular / varsayımlar

Planı kullanıcıya göster, **onay al**, sonra issue'ya ekle:
```bash
gh issue comment <no> --body-file plan.md   # başlık: "### 📋 Plan — <tarih> — <araç>"
```

## 6. Kapsam bekçiliği
Çalışırken Kapsam dışında bir dosyayı değiştirme ihtiyacı doğarsa: **dur**. Kullanıcıya açıkla. Bu bir hot file ise ayrı küçük PR önerisi, başka bir modülse o modülün sahibine `public.py` talebi veya yeni issue önerisi sun.
