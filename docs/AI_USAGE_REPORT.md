# 📊 HiveITU — Şeffaf AI Token ve İnsan İnceleme Süresi Raporu

> Bu dosya hem özel geliştirme repomuz (`hiveitu`) hem de hocanın izlediği resmi ders repomuz
> (`SoftwareEng-ai-magdurlari`) üzerinde her görev/oturum sonunda güncellenir.
> - **Ölçüm Araçları:** [`ccusage`](https://ccusage.com/) / [`tokscale`](https://github.com/junhoyeo/tokscale) / Online Account Usage
> - **Kapsam Kuralı:** Yalnızca bu dersin projesine (`hiveitu` / `SoftwareEng-ai-magdurlari`) ait oturumlar dahil edilmiştir; diğer ders/kişisel projeler filtrelenerek hariç tutulmuştur.
> - **Log Saklama Kuralı:** Tüm ekip üyelerinde `~/.claude/settings.json` içinde `"cleanupPeriodDays": 365` aktiftir (`python scripts/ai_usage_report.py --setup-logs`).

## 1. Genel Toplam

- **Kayıtlı Oturum / Görev Sayısı:** `21`
- **Toplam Input + Cache Token:** `120,110,160`
- **Toplam Output Token:** `367,911`
- **Genel Toplam Token:** `120,478,071`
- **Toplam İnsan İnceleme Süresi:** `219` dk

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
| 2026-12-09 | M-05 (@itu-itis23-halisc23) | PR'sız iş: SDR araştırması ve §9/§10 taslakları, branch silme, durum kontrolleri; #116/#119 artıkları, #80 rebase/§3.4, #54 yanıtı (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı). #60 payı #60'ın tablosunda | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 15,269,723 | 39,844 | **15,309,567** | 9 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | PR'sız iş: prod deploy/health kontrolleri, onay kontrolleri, Yusuf'a yanıt taslakları, durum kontrolleri, token hesabı; #117 artıkları (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı). #60 commit'leri #60'ın tablosunda | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 18,201,204 | 60,217 | **18,261,421** | 13 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #102 incelemesi (başka üyenin PR'ı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 3,231,673 | 10,909 | **3,242,582** | 15 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #131 incelemesi (Yusuf'un PR'ı, FR-36 a) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 2,122,115 | 6,137 | **2,128,252** | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #107 incelemesi (Yusuf'un PR'ı, çalışma grupları + FR-36 b/c) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 4,356,887 | 12,322 | **4,369,209** | 15 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #129 incelemesi | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,209,698 | 6,044 | **1,215,742** | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #135 incelemesi | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,220,266 | 6,152 | **1,226,418** | 8 |
| 2026-12-10 | M-05 (@itu-itis23-halisc23) | #121 incelemesi | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,711,371 | 9,765 | **1,721,136** | 12 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | PR'sız iş: durum özeti, #150/#159 issue'ları, egg-info geri alma, #58/#60/#99 rapor payları; #152/#138 artıkları, #157 süre ve açıklama (merge edilmiş PR'ların artık işi: PR merge edildikten sonra ölçüldüğü için PR tablosuna yazılamadı) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 14,391,157 | 44,814 | **14,435,971** | 10 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #138 incelemesi | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,593,477 | 6,399 | **1,599,876** | 8 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #138 ikinci tur kontrolü | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,290,707 | 1,819 | **1,292,526** | 3 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #4 plan araştırması (PR #160 açılmadan önce) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 1,391,872 | 2,999 | **1,394,871** | 5 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #158 incelemesi (Yusuf'un PR'ı, #115 A deploy ayarları job'u) | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 3,843,863 | 13,123 | **3,856,986** | 10 |
| 2026-12-11 | M-05 (@itu-itis23-halisc23) | #158 ikinci tur incelemesi | Claude Code (AI-01) (claude-opus-5-5) | ccusage | 50/50 | 2,147,922 | 4,775 | **2,152,697** | 5 |
