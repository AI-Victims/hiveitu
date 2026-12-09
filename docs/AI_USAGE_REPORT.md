# 📊 HiveITU — Şeffaf AI Token ve İnsan İnceleme Süresi Raporu

> Bu dosya hem özel geliştirme repomuz (`hiveitu`) hem de hocanın izlediği resmi ders repomuz
> (`SoftwareEng-ai-magdurlari`) üzerinde her görev/oturum sonunda güncellenir.
> - **Ölçüm Araçları:** [`ccusage`](https://ccusage.com/) / [`tokscale`](https://github.com/junhoyeo/tokscale) / Online Account Usage
> - **Kapsam Kuralı:** Yalnızca bu dersin projesine (`hiveitu` / `SoftwareEng-ai-magdurlari`) ait oturumlar dahil edilmiştir; diğer ders/kişisel projeler filtrelenerek hariç tutulmuştur.
> - **Log Saklama Kuralı:** Tüm ekip üyelerinde `~/.claude/settings.json` içinde `"cleanupPeriodDays": 365` aktiftir (`python scripts/ai_usage_report.py --setup-logs`).

## 1. Genel Toplam

- **Kayıtlı Oturum / Görev Sayısı:** `7`
- **Toplam Input + Cache Token:** `48,128,225`
- **Toplam Output Token:** `142,592`
- **Genel Toplam Token:** `48,270,817`
- **Toplam İnsan İnceleme Süresi:** `90` dk

## 2. Görev / Oturum Bazlı Ayrıntılı Kayıtlar

| Tarih | Üye | Görev / Issue | AI Aracı & Model | Kaynak | AI/İnsan | Input+Cache | Output | Toplam Token | İnceleme (dk) |
|---|---|---|---|---|---|---:|---:|---:|---:|
| 2026-12-06 | M-03 (@itu-itis23-canha22) | #89 #90 Windows doğrulaması (Cenk'in PR'ları) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 724,184 | 3,949 | **728,133** | 15 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #89/#90 rebase | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,417,229 | 4,830 | **1,422,059** | 5 |
| 2026-12-07 | M-05 (@itu-itis23-halisc23) | #101 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 17,393,421 | 39,509 | **17,432,930** | 25 |
| 2026-12-08 | M-05 (@itu-itis23-halisc23) | #105 incelemesi (M-01'in PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 12,305,013 | 37,914 | **12,342,927** | 20 |
| 2026-12-08 | M-05 (@itu-itis23-halisc23) | PR'sız iş: #110 ready/merge kontrolü, #98 ölçüm sonu, #100 durumu, shell kuralları | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 3,564,779 | 13,442 | **3,578,221** | 5 |
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | Durum kontrolleri ve merge yardımı (#98/#100/#105/#101, #1/#4/#44, #99/#60, #113 notu) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 7,510,886 | 27,450 | **7,538,336** | 10 |
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | #54 incelemesi (M-03'ün PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 5,212,713 | 15,498 | **5,228,211** | 10 |
