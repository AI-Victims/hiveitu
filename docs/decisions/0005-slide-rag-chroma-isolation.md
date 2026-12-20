# ADR-0005: Ders Slayt Asistanı (RAG) — Ders Bazlı Chroma Koleksiyon İzolasyonu ve Yalnızca Slayttan Yanıt Kuralı

- **Durum:** Kabul Edildi (Bağlayıcı)
- **Bağlam:** `T-06` kapsamında yüklenen PDF ders slaytları `pypdf` ile parçalanıp `sentence-transformers` ile vektörleştirilerek Chroma üzerinde indekslenir. Asistan yalnızca ilgili ders topluluğu üyelerine açıktır ve slayt dışından bilgi uydurmamalıdır (hallucination engeli).
- **Karar:**
  1. Her dersin vektörleri Chroma içinde `course_<course_id>` koleksiyonunda tutulur ve her chunk metadata'sında `course_id`, `deck_id`, `slide_number` (sayfa no) saklanır.
  2. Sorgulama öncesinde kullanıcının ilgili ders topluluğuna üye olduğu doğrulanır.
  3. Benzerlik skoru belirlenen eşiğin altındaysa LLM çağrılmadan doğrudan `"Bu sorunun yanıtı yüklenen ders slaytlarında bulunamadı."` yanıtı ve boş referans listesi dönülür.
  4. Eşik üstü chunk'lar bulunduğunda sistem prompt'u yalnızca verilen chunk'ları kullanmayı ve her iddianın yanına `[Slayt #S]` referansı eklemeyi zorunlu kılar.

Bu karar ADR-0015 ile genişletildi (etiketli AI açıklaması ve soru komutları).
