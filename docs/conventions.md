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

## 2. Standart API Hata Zarfı (F-03)
Tüm `4xx`/`5xx` yanıtları aynı JSON yapısını döner:
```json
{
  "error": {
    "code": "COURSE_QUOTA_PETITION_ALREADY_SIGNED",
    "message": "Bu dilekçeyi zaten imzaladınız.",
    "details": {}
  }
}
```

## 3. Sayfalama ve Polling
- Liste endpoint'leri: `?cursor=<id_veya_ts>&limit=20` (maksimum `limit=100`).
- Ders topluluğu tartışma yorumları (`T-03`): Sayfa açıkken 5–10 saniyede bir `?since=<iso8601_utc>` parametresiyle yalnızca yeni/güncellenen kayıtlar çekilir; arka planda sekme gizliyken polling durdurulur.
