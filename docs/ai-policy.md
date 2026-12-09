# AI Agent Çalışma Modeli ve Efor Politikası

Bu projede AI agent'lar bağımsız otonom kaynaklar olarak değil, **atanmış ekip üyesinin gözetiminde çalışan ekip üyeleri** olarak konumlandırılmıştır. Her PR'ın insan sorumlusu, PR'ı açan ve onaylayan ekip üyeleridir.

## 1. Tanımlı AI Agent Rolleri

| Kod | Araç | Birincil Sorumluluklar |
|---|---|---|
| **AI-01** | **Claude** (Claude Code / Claude API) | Tüm ekip üyeleri için birincil kod ve test üretimi (`code & test generation`), teknik dokümantasyon taslağı hazırlama ve PR kod inceleme (`review-pr` skill) desteği. |
| **AI-02** | **Gemini** (Gemini / Antigravity) | Araştırma ve beyin fırtınası, dokümantasyon/rapor yazımı, UI/UX wireframe taslakları oluşturma ve kod/test üretim desteği. |

## 2. Zorunlu AI / İnsan Efor Oranları

Her görev (GitHub Issue) aşağıdaki 4 efor kategorisinden birine etiketlenir (`ai-effort:*`):

| Görev Türü | AI Oranı | İnsan Oranı | İnsan Ekip Üyesinin Zorunlu Rolü |
|---|---:|---:|---|
| **Kodlama ve Birim/Entegrasyon Testi** | **%80** | **%20** | Prompt/spesifikasyon yazımı, üretilen kodun satır satır incelenmesi, düzeltme ve entegrasyon doğrulaması. |
| **Raporlar, UI/UX Wireframe, Test Stratejisi, AI Yanıt Kalitesi Değerlendirmesi** | **%50** | **%50** | Tasarım kararları, değerlendirme kriterleri, rubrik puanlaması ve nihai metin/tasarım düzenlemesi. |
| **Sürüm / Release Hazırlığı (`WBS-13.4` / `Q-04`)** | **%25** | **%75** | AI yalnızca sürüm notu taslağı ve kontrol listesi üretir; ortam doğrulaması, migrasyon kontrolü ve yayın onayı insandadır. |
| **Proje Yönetimi, Müşteri (TA) İletişimi, Kampüs Saha Testleri (`WBS-9.4`)** | **%0** | **%100** | Tamamen insan ekip üyeleri tarafından yürütülür. |

## 3. Zorunlu PR Takibi ve Raporlama

- Her AI çıktısı incelenmiş bir Pull Request'ten geçer. AI agent'ların PR onaylaması (`gh pr review --approve`) veya merge etmesi yasaktır.
- Her PR açıklamasında `.github/PULL_REQUEST_TEMPLATE.md` içindeki **🤖 AI Kullanım Raporu** tablosu doldurulur:
  1. Kullanılan AI aracı (`AI-01` / `AI-02`) ve model adı
  2. Toplam token kullanımı
  3. İnsan inceleme süresi (dakika)
  4. Hedef AI/İnsan oranı (`80/20`, `50/50`, `25/75`, `0/100`)
- CI'daki `pr-governance` işi (`python scripts/ai_usage_report.py --check-env PR_BODY`) bu tablo eksikse PR'ı kırmızıya düşürür.
- **PR'lı işin tek kaydı, o PR'ın açıklamasındaki AI Kullanım Raporu tablosudur.** PR'lı bir iş `docs/ai-sessions.json`'a ayrıca yazılmaz; yazılırsa iki kez sayılır.
- `docs/ai-sessions.json` (ve `log`'un aynı anda yazdığı `docs/AI_USAGE_REPORT.md`) **yalnızca PR'ı olmayan AI kullanımını** tutar:
  - AI destekli PR incelemeleri (`review-pr` skill'i),
  - doğrulama oturumları,
  - bir PR'a bağlı olmayan sohbetler (araştırma, rapor, wireframe vb.).

  Bu kayıtlar `python scripts/ai_usage_report.py log ...` ile eklenir ve kendi küçük PR'ında gönderilir; feature PR'larında `log` çalıştırılmaz.
- Dönem içi ve sonu raporları için `--summary`, merge edilmiş tüm PR'ların tablolarını ve `docs/ai-sessions.json`'daki PR'sız kayıtları **toplayarak** tek özet üretir:
  ```bash
  python scripts/ai_usage_report.py --summary
  ```
