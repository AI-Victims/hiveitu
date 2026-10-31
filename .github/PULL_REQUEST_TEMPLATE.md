## Özet
<!-- Bu PR ne yapıyor? Hangi issue'yu kapatıyor veya ilerletiyor? -->
Closes #

## Kapsam Kontrolü
- [ ] Yalnızca bağlı issue'nun **Kapsam (Scope)** bölümündeki yollara dokunuldu.
- [ ] Hot file değişikliği varsa ayrı ve küçük tutuldu.
- [ ] API değiştiyse `contracts/openapi.json` ve `packages/shared` yeniden üretildi.
- [ ] DB migration varsa: tek dosya, `downgrade()` dolu ve `upgrade -> downgrade -> upgrade` test edildi.
- [ ] `python scripts/verify.py` yerelde yeşil.

## Nasıl Test Edildi?
<!-- Eklenen/çalıştırılan otomatik testler ve manuel adımlar -->
- 

## Varsayımlar / Notlar
<!-- Belirsiz kalan ve varsayımla ilerlenen noktalar (yoksa "Yok" yazın) -->
- Yok

## 🤖 AI Kullanım Raporu (Zorunlu — CI tarafından doğrulanır)
<!-- Tablodaki "Değer" sütununu doldurun. CI `scripts/ai_usage_report.py --check-pr-body` ile kontrol eder. -->

| Alan | Değer |
|---|---|
| AI Aracı | <!-- Claude Code (AI-01) / Gemini-Antigravity (AI-02) / Karma / Yok --> |
| Model | <!-- ör. Claude Opus 4.6, Claude Sonnet 4.6, Gemini 2.5 Pro --> |
| Token Kullanımı (toplam) | <!-- ör. 48500 veya ~50k (AI kullanılmadıysa 0) --> |
| İnsan İnceleme Süresi (dk) | <!-- ör. 25 --> |
| Hedef AI / İnsan Oranı | <!-- 80/20 (kod) | 50/50 (rapor/UI/değerlendirme) | 25/75 (release) | 0/100 (PM/saha) --> |
| İnceleyen İnsan Onayı | <!-- [x] Kod ve testler satır satır incelendi --> |
