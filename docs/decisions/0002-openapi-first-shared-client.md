# ADR-0002: OpenAPI Şemasından Otomatik Üretilen Paylaşılan TypeScript İstemcisi

- **Durum:** Kabul Edildi (Bağlayıcı)
- **Bağlam:** Hem React Web (`apps/web`) hem de Expo Mobil (`apps/mobile`) aynı FastAPI backend'ini tüketiyor. İstemcilerde elle `fetch` ve TypeScript arayüzü yazılması, backend ile istemciler arasında sessiz tip uyuşmazlıklarına yol açar.
- **Karar:**
  1. Tek doğruluk kaynağı FastAPI `schemas.py` ve `router.py` imzalarıdır.
  2. `python services/api/scripts/export_openapi.py` komutu deterministik `contracts/openapi.json` dosyasını üretir.
  3. `packages/shared` paketi bu dosyadan TypeScript tiplerini (`src/generated/api.d.ts`) ve tipli API istemcisini üretir.
  4. CI her PR'da hem `contracts/openapi.json` hem de `packages/shared` üzerinde drift (güncellik) kontrolü yapar.
