# apps/web — Web Kuralları (React · TypeScript · Vite · MUI · Leaflet)

Kök `AGENTS.md` geçerlidir. Bu klasörün iskeleti **F-05** görevinde kurulur. O görev bitmeden burada özellik geliştirme.

## Hedef Yapı
```
apps/web/
  src/
    app/                 # HOT: shell, provider'lar (Theme, QueryClient, Auth), router kurulumu
    components/          # HOT: birden fazla feature'ın kullandığı ortak UI
    features/
      <feature>/
        routes.tsx       # bu feature'ın route'ları + nav öğeleri (otomatik keşfedilir)
        pages/           # sayfa bileşenleri
        components/      # yalnızca bu feature'a ait bileşenler
        api.ts           # TanStack Query hook'ları (shared client üzerinden)
        index.ts         # diğer feature'lara AÇIK tek giriş noktası
        *.test.tsx
    embed/               # embed modu düzeni (shell'siz) + handoff sayfası (T-11.2)
  e2e/                   # Playwright
```

Feature'lar: `auth`, `catalog`, `communities`, `petitions`, `study-groups`, `slides`, `listings`, `events`, `notifications`, `profile`, `admin`.

## Kurallar
- **Route kaydı otomatik:** `src/app/router` her `features/*/routes.tsx` dosyasını `import.meta.glob` ile toplar. Yeni sayfa için merkezi router'ı düzenleme.
- **Feature izolasyonu:** Başka bir feature'ın iç dosyasını import etme. Yalnızca `features/<x>/index.ts`. ESLint `no-restricted-imports` / boundaries kuralı bunu zorunlu kılar.
- **Veri erişimi** yalnızca `@hiveitu/shared` istemcisi + TanStack Query ile yapılır. `fetch`/`axios` doğrudan kullanılmaz. Tipler üretilmiş şemadan gelir, elle tip yazma.
- **UI kütüphanesi yalnızca MUI.** Renk, boşluk ve font değerleri tema ile `@hiveitu/tokens`'tan gelir. Hard-coded hex/px yazma.
- **Harita:** Leaflet (`react-leaflet`). Pinler yalnızca önceden tanımlı kampüs lokasyonlarından gelir.
- **Polling (T-03):** `refetchInterval` 5–10 sn. Sekme görünür değilken durur (`refetchIntervalInBackground: false`).
- **Metinler Türkçe.** Erişilebilirlik: etkileşimli her öğenin label'ı olmalı, klavye ile kullanılabilmeli.

## Embed Modu (T-11 · ADR-0003)
Ders özellikleri (`catalog`, `communities`, `petitions`, `study-groups`, `slides`) mobil uygulamada WebView içinde açılır:
- Bu sayfalar `/embed/...` altında **shell olmadan** (üst bar/yan menü yok) çalışmalıdır.
- 360px genişlikte yatay kaydırma olmamalı. Dokunma hedefleri ≥ 44px.
- Mobil ile iletişim yalnızca `src/embed/bridge.ts` (postMessage) üzerinden yapılır. Token asla URL'de taşınmaz, tek kullanımlık handoff kodu kullanılır.

## Test
- Bileşen/hook: Vitest + React Testing Library (`*.test.tsx`, dosyanın yanında).
- Akış: Playwright (`e2e/`). CI'da API çağrıları `page.route` ile mock'lanır.
- Komutlar: `pnpm --filter @hiveitu/web lint | typecheck | test | e2e | build`.
