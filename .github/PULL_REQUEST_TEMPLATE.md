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
<!--
  ÖNEMLİ KURALLAR:
  1. Tahmini (~50k gibi) değer YAZMAYIN. `npx ccusage@latest` veya `npx tokscale@latest` ya da hesabınızın Online Usage sayfasındaki TAM token sayısını yazın.
  2. Yalnızca bu dersin projesine (hiveitu / SoftwareEng-ai-magdurlari) ait oturumları dahil edin; diğer projelerinizi karıştırmayın.
  3. Tablodaki "Değer" sütununu doldurun. CI `python scripts/ai_usage_report.py --check-env PR_BODY` ile kontrol eder.
-->

| Alan | Değer |
|---|---|
| AI Aracı | <!-- Claude Code (AI-01) / Antigravity-Gemini (AI-02) / Codex / Karma / Yok --> |
| Model | <!-- ör. claude-sonnet-4-6, claude-opus-4-6, gemini-2.5-pro --> |
| Ölçüm Kaynağı | <!-- ccusage / tokscale / Online Usage Page --> |
| Proje Filtresi Doğrulaması | <!-- [x] Yalnızca hiveitu / SoftwareEng-ai-magdurlari oturumları dahil edildi --> |
| Input + Cache Token | <!-- ör. 128450 (biliniyorsa yazın, yalnızca toplam biliniyorsa 0) --> |
| Output Token | <!-- ör. 14320 (biliniyorsa yazın, yalnızca toplam biliniyorsa 0) --> |
| Token Kullanımı (toplam) | <!-- ör. 142770 (TAM SAYI — ~ veya k kısaltması kullanmayın) --> |
| İnsan İnceleme Süresi (dk) | <!-- ör. 25 --> |
| Hedef AI / İnsan Oranı | <!-- 80/20 (kod) | 50/50 (rapor/UI/değerlendirme) | 25/75 (release) | 0/100 (PM/saha) --> |
| İnceleyen İnsan Onayı | <!-- [x] Kod ve testler satır satır incelendi --> |
