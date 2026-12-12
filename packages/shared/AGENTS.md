# packages/shared — Paylaşılan API Tipleri ve İstemci

Kök `AGENTS.md` geçerlidir. İskelet **F-04** görevinde kurulur.

## Ne var
```
packages/shared/
  src/generated/api.d.ts   # ÜRETİLİR (openapi-typescript ← contracts/openapi.json). ELLE DÜZENLEME.
  src/client/              # HOT: createApiClient({ baseUrl, getAccessToken, onUnauthorized, ... }) (openapi-fetch tabanlı)
  src/index.ts             # dışa açılan tipler + istemci
```

## Akış (sözleşme önce, ADR-0002)
1. Backend `schemas.py` / `router.py` değişir.
2. `python services/api/scripts/export_openapi.py` → `contracts/openapi.json`
3. `pnpm contract:generate` → `src/generated/api.d.ts`
4. Üçü **aynı PR'da** commit edilir. CI, her ikisinin güncel olduğunu kontrol eder.

## Kurallar
- Buraya uygulama mantığı, React bileşeni veya platforma özel kod (DOM, React Native) koyma. Hem web hem mobilde çalışmalı.
- Paket derlenmeden, TypeScript kaynağı olarak tüketilir (`main`/`exports` → `src/index.ts`): web (Vite) ve mobil (Metro) kendi derleyicisiyle derler. Mobilde bu #6'da doğrulanır.
- `src/generated/` altında conflict olursa: herhangi bir tarafı kabul et → `pnpm contract:generate`.
- İstemci API'sini (`src/client`) değiştirmek web ve mobili birlikte etkiler. Ayrı PR aç, iki tarafın sahibi de onaylasın.
