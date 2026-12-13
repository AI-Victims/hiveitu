# @hiveitu/mobile

Expo (SDK 58) + Expo Router uygulaması. Kurallar: [`AGENTS.md`](AGENTS.md).

## Çalıştırma

```bash
pnpm install                       # repo kökünde, bir kez
cp apps/mobile/.env.example apps/mobile/.env
pnpm --filter @hiveitu/mobile start
```

- Expo `.env`'i **`apps/mobile/`'dan** okur; kökteki `.env` mobile geçmez.
- `EXPO_PUBLIC_API_URL`:
  - iOS simülatörü: `http://localhost:8000`
  - Android emülatörü: `http://10.0.2.2:8000`
  - Telefon (Expo Go): bilgisayarın LAN IP'si, ör. `http://192.168.1.10:8000`. IP'yi bul: macOS `ipconfig getifaddr en0`, Windows `ipconfig` (IPv4 Address). Telefon ve bilgisayar aynı Wi‑Fi'de olmalı.
- `.env` değişince Metro'yu `--clear` ile yeniden başlat: `pnpm --filter @hiveitu/mobile start --clear`.

## Kontroller

```bash
pnpm --filter @hiveitu/mobile lint
pnpm --filter @hiveitu/mobile typecheck
pnpm --filter @hiveitu/mobile test
```

## Yapı

- `app/_layout.tsx`: provider'lar ve oturum kapısı (girişli → sekmeler, değil → `/sign-in`).
- `app/(tabs)/`: Keşfet, İlanlar, Dersler, Bildirimler, Profil. Route dosyaları ince; ekran `src/features/<feature>/screens/`'ta.
- `src/lib/secureStore.ts` (token'lar), `src/lib/api.ts` (paylaşılan istemci), `src/lib/session.tsx` (oturum durumu), `src/lib/queryClient.ts` (TanStack Query), `src/theme.ts` (`@hiveitu/tokens` eşlemesi).
