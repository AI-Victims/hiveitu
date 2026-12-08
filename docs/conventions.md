# Kodlama, Git ve API Standartları (`docs/conventions.md`)

## 1. İsimlendirme ve Dil
- **Kod, dosya adları, DB tablo/kolon adları, API alanları:** İngilizce.
  - Python & JSON & SQL: `snake_case` (`want_to_take_count`, `study_groups`).
  - TypeScript değişken/fonksiyon: `camelCase`; React bileşenleri ve tipler: `PascalCase`.
- **Kullanıcı arayüzü (Web & Mobil) metinleri ve hata mesajları:** Türkçe.
- **Branch adları:** `feat/<issue-no>-<kisa-slug>`, `fix/<issue-no>-<kisa-slug>`, `contract/<issue-no>-<kisa-slug>`.
- **Commit mesajları (Conventional Commits):**
  - `feat(petitions): add pdf export endpoint (#34)`
  - `fix(badges): validate geofence radius on check-in (#48)`
  - `contract(listings): add capacity fields to ListingOut (#29)`

## 2. Standart API Hata Zarfı (F-02)
Tüm `4xx`/`5xx` yanıtları aynı JSON yapısını döner (F-02 ile `services/api/app/core/errors.py` içinde geldi):
```json
{
  "error": {
    "code": "COURSE_QUOTA_PETITION_ALREADY_SIGNED",
    "message": "Bu dilekçeyi zaten imzaladınız.",
    "details": {}
  }
}
```
- `code`: makinece okunur, `BÜYÜK_HARF_SNAKE_CASE`; değiştirmek kırıcı değişikliktir. `message`: Türkçe, kullanıcıya gösterilebilir.
- Hata fırlatmak için `AppError` ve alt sınıfları (`BadRequestError`, `UnauthorizedError`, `ForbiddenError`, `NotFoundError`, `ConflictError`) kullanılır. Router'lar zarfı OpenAPI'de `responses=error_responses(404, ...)` ile belgeler.
- **`HTTPException` yerine `AppError` alt sınıflarını kullanın.** `HTTPException`'ın İngilizce varsayılan metinleri ve tanımsız durum kodları (ör. 418) genel bir Türkçe mesaja düşer. Bu yalnızca bir güvenlik ağıdır.
- **Güvenlik bağımlılıklarında `auto_error=False` + `UnauthorizedError` kullanın.** Örnek: `HTTPBearer(auto_error=False)`, kimlik bilgisi yoksa `raise UnauthorizedError()`. Varsayılan `auto_error=True`, framework'ün İngilizce `"Not authenticated"` hatasını fırlatır.
- Validasyon hataları `422 VALIDATION_ERROR` döner, alanlar `details.fields` içindedir. Kullanıcının gönderdiği değer yanıta eklenmez.
- Beklenmeyen hatalar `500 INTERNAL_ERROR` döner ve iç ayrıntı içermez.

## 3. Sayfalama ve Polling
- Liste endpoint'leri: `?cursor=<opaque>&limit=20` (varsayılan 20, en fazla `limit=100`). Yardımcı: `services/api/app/core/pagination.py`.
- Yanıt: `{"items": [...], "next_cursor": "<opaque>" | null}`. `next_cursor` null ise son sayfadır. Sonraki sayfa için `next_cursor` değeri aynen `cursor` olarak geri gönderilir.
- Cursor **opaktır**: içinde son öğenin sıralama değerleri (ör. `created_at`, `id`) kodlanmıştır. İstemci onu çözmez veya üretmez. Bozuk cursor (NaN/Infinity veya sütun tipine uymayan değer dahil) `400 INVALID_CURSOR` döner.
- `paginate(..., order_by=(...))` kuralları (ADR-0008):
  - **Son sütun benzersiz olmalı** (genelde `id`), örneğin `(Item.created_at, Item.id)`. `paginate` bunu kontrol edemez, çağıran sağlar. Aksi halde eşit değerli öğeler sayfa sınırında kaybolur veya tekrarlanır.
  - **Tüm sıralama sütunları `NOT NULL` olmalı.** Nullable sütun verilirse `paginate` `ValueError` fırlatır.
- Ders topluluğu tartışma yorumları (`T-03`): Sayfa açıkken 5 saniyede bir, önceki yanıttaki `next_since` değeri `?since=` olarak gönderilir ve yalnızca yeni/güncellenen yorumlar gelir (ADR-0009). Son 2 saniyede yazılan veya değişen bir yorum bir sonraki çağrıda tekrar gelir (ADR-0009 §1.5); istemci yorumları `id` ile günceller. Sekme gizliyken veya uygulama arka plandayken polling durdurulur.
