---
name: api-contract-change
description: Yeni bir API endpoint'i eklerken veya mevcut bir endpoint'in istek/yanıt şeklini, adını ya da yolunu değiştirirken kullan. Backend ile web/mobil arasındaki sözleşmeyi (OpenAPI + paylaşılan TS istemcisi) güvenle günceller.
---

# API Sözleşmesi Değişikliği (ADR-0002)

Sözleşmenin kaynağı FastAPI kodudur (`schemas.py` + `router.py`). Bundan `contracts/openapi.json`, ondan da `packages/shared/src/generated/api.d.ts` üretilir.

## Ne zaman ayrı bir "contract PR" gerekir?
- **Gerekir:** Frontend'i başka biri yazacak ve backend implementasyonunu beklemeden başlamak istiyorsa. Bu durumda önce yalnızca sözleşme merge edilir, iki taraf paralel ilerler.
- **Gerekmez:** Aynı kişi aynı issue'da backend + frontend'i birlikte yapıyorsa. Sözleşme o PR'ın içinde değişir.

## Adımlar
1. **Şemaları yaz:** `app/modules/<modül>/schemas.py` (Pydantic v2). Alan adları `snake_case`, tipler kesin, gereken yerde `Field(min_length=..., max_length=...)`.
2. **Endpoint imzasını yaz:** `router.py` içinde `response_model`, `status_code`, yetki bağımlılığı. Contract PR'da gövde henüz yoksa `app.core.errors.not_implemented()` ile **501** döndür.
3. **Fonksiyon adını dikkatli seç:** operationId = `<tag>_<fonksiyon_adı>`, istemci metodları buradan türer. Sonradan değiştirmek kırıcıdır.
4. **Üret:**
   ```bash
   python services/api/scripts/export_openapi.py
   pnpm contract:generate        # JS iskeleti (F-01/F-04) kurulduysa
   ```
5. **Kırıcı değişiklik kontrolü:** Değişen/silinen alanlar ve endpoint'ler için:
   ```bash
   git diff origin/main -- contracts/openapi.json
   git grep -n "<alan_veya_operation_adı>" -- apps packages
   ```
   - Alan **ekleme** (opsiyonel) → güvenli.
   - Alan **silme/yeniden adlandırma**, tip değiştirme, zorunlu hale getirme → kırıcı. Kullanan kod varsa **aynı PR'da** düzelt ya da önce yeni alanı ekle, eskisini `deprecated=True` yap, kaldırmayı ayrı bir issue'ya bırak.
6. **Test:** En az bir test, endpoint'in OpenAPI'de beklenen şekilde göründüğünü veya 501/başarılı yanıt verdiğini doğrulasın.
7. **PR:** Başlıkta `[contract]` etiketi kullan, `type:contract` label'ı ekle. CODEOWNERS gereği backend ve frontend sahiplerinden birer onay gerekir. Contract PR'ları **küçük** tutulur ve hızlı merge edilir. Bekleyen tarafı issue'da etiketle.
