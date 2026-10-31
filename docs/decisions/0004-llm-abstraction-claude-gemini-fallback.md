# ADR-0004: Birleşik LLM Soyutlama Katmanı — Claude Haiku 5.5 Birincil, Gemini Yedek ve Fake Test Sağlayıcısı

- **Durum:** Kabul Edildi (Bağlayıcı)
- **Bağlam:** Dilekçe taslağı üretimi (`T-04`), ders slayt asistanı (`T-06`) ve otomatik içerik moderasyonu (`T-12`) LLM kullanır. Sağlayıcı kesintilerine karşı yedeklilik ve CI/yerel testlerde sıfır maliyet/sıfır ağ bağımlılığı gereklidir.
- **Karar:**
  1. Modüller `anthropic` veya `google-genai` SDK'larını doğrudan çağıramaz; yalnızca `app.core.llm` servisini kullanır.
  2. `app.core.llm` birincil olarak **Claude API (Claude Haiku 5.5)** çağırır; zaman aşımı veya `5xx`/kota hatasında otomatik olarak **Gemini API** yedek sağlayıcısına düşer (`fallback`).
  3. `LLM_PRIMARY_PROVIDER=fake` (varsayılan `dev` ve `test` ayarı) seçildiğinde deterministik yanıt döner; böylece 5 geliştiricinin testleri API anahtarı olmadan saniyeler içinde çalışır.
  4. Prompt şablonları kod içine gömülmez; `app/modules/<modül>/prompts/v1_*.md` altında versiyonlu tutulur.
