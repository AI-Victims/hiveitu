# 📊 HiveITU — Şeffaf AI Token ve İnsan İnceleme Süresi Raporu

> Bu dosya hem özel geliştirme repomuz (`hiveitu`) hem de hocanın izlediği resmi ders repomuz
> (`SoftwareEng-ai-magdurlari`) üzerinde her görev/oturum sonunda güncellenir.
> - **Ölçüm Araçları:** [`ccusage`](https://ccusage.com/) / [`tokscale`](https://github.com/junhoyeo/tokscale) / Online Account Usage
> - **Kapsam Kuralı:** Yalnızca bu dersin projesine (`hiveitu` / `SoftwareEng-ai-magdurlari`) ait oturumlar dahil edilmiştir; diğer ders/kişisel projeler filtrelenerek hariç tutulmuştur.
> - **Log Saklama Kuralı:** Tüm ekip üyelerinde `~/.claude/settings.json` içinde `"cleanupPeriodDays": 365` aktiftir (`python scripts/ai_usage_report.py --setup-logs`).

## 1. Genel Toplam

- **Kayıtlı Oturum / Görev Sayısı:** `4`
- **Toplam Input + Cache Token:** `31,839,847`
- **Toplam Output Token:** `86,202`
- **Genel Toplam Token:** `31,926,049`
- **Toplam İnsan İnceleme Süresi:** `65` dk

## 2. Görev / Oturum Bazlı Ayrıntılı Kayıtlar

| Tarih | Üye | Görev / Issue | AI Aracı & Model | Kaynak | AI/İnsan | Input+Cache | Output | Toplam Token | İnceleme (dk) |
|---|---|---|---|---|---|---:|---:|---:|---:|
| 2026-12-06 | M-03 (@itu-itis23-canha22) | #89 #90 Windows doğrulaması (Cenk'in PR'ları) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 724,184 | 3,949 | **728,133** | 15 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #89/#90 rebase | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,417,229 | 4,830 | **1,422,059** | 5 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #101 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 17,393,421 | 39,509 | **17,432,930** | 25 |
| 2026-12-08 | M-05 (@itu-itis23-halisc23) | #105 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 12,305,013 | 37,914 | **12,342,927** | 20 |
