# apps/mobile — Mobil Kuralları (Expo · React Native · TypeScript · Expo Router)

Kök `AGENTS.md` geçerlidir. Bu klasörün iskeleti **F-06** görevinde kurulur. O görev bitmeden burada özellik geliştirme.

## Kapsam (faz 1)
- **Native ekranlar:** auth (T-01), harita + etkinlikler (T-08), rozet oyunu (T-09), sosyal ilanlar (T-07), bildirimler + profil (T-10).
- **WebView:** Ders kataloğu, topluluklar, dilekçeler, çalışma grupları, slayt asistanı. Bunlar için **native ekran yazma** (opsiyonel kapsam, ayrı karar gerekir). Tek bir `courses-webview` feature'ı web'in `/embed/*` sayfalarını açar (T-11.3).

## Hedef Yapı
```
apps/mobile/
  app/                       # Expo Router: dosya = route. Dosyalar İNCE olur, ekranı feature'dan re-export eder.
    _layout.tsx              # HOT: kök provider'lar
    (tabs)/_layout.tsx       # HOT: sekme yapısı (Keşfet, İlanlar, Dersler, Bildirimler, Profil)
    (tabs)/listings/index.tsx  → export { default } from "@/features/listings/screens/ListingsScreen"
  src/
    features/<feature>/{screens,components,hooks,api.ts,index.ts}
    components/              # HOT: ortak UI
    lib/secureStore.ts       # token saklama (expo-secure-store) için TEK yer
    lib/api.ts               # @hiveitu/shared istemcisinin mobil kurulumu
```
Feature'lar: `auth`, `events` (harita + takvim), `badges`, `listings`, `notifications`, `profile`, `courses-webview`.

## Kurallar
- Paket eklerken **yalnızca** `npx expo install <paket>` (SDK uyumlu sürüm). `ios/` ve `android/` klasörleri commit edilmez (CNG).
- Token'lar **yalnızca** `src/lib/secureStore.ts` ile saklanır. AsyncStorage'a token yazma.
- Veri erişimi `@hiveitu/shared` istemcisi + TanStack Query ile yapılır. Renk/boşluk değerleri `@hiveitu/tokens`'tan gelir.
- Feature izolasyonu: başka feature'dan yalnızca `index.ts` üzerinden import.
- **Konum (T-09):** Yalnızca ön planda (foreground) izin istenir, yalnızca check-in anında konum okunur. Arka plan takibi yok, konum geçmişi cihazda veya sunucuda saklanmaz. Konum yalnızca kesin konum izniyle okunur: yaklaşık izinde (Android "Yaklaşık", iOS'ta "Kesin Konum" kapalı) okunmaz ve kullanıcıya ayarları açma seçeneği sunulur. Okuma 20 sn içinde sonuçlanmazsa konum alınamamış sayılır (#30).
- **Demo modu (FR-35, ADR-0010 §4, T-09.2):** Sunucu tarafındadır. Admin'in işaretlediği demo hesabı (`PUT /admin/users/{id}/demo`) `POST /checkins`'i `latitude` ve `longitude` göndermeden çağırır; sunucu mesafe kontrolünü atlar, check-in ve kazanılan rozetleri `is_demo` ile kaydeder. `GET /badges` yanıtında `demo_mode` true ise mobil konum izni istemeden ve konum okumadan, listeden seçilen lokasyonla konumsuz check-in yapar; demo hesabına konumla check-in seçeneği sunulmaz (M-01 kararı, 2026-12-18, #30). Demo modu her check-in'den önce sunucudan okunur. Sunucu, demo hesabından konumlu gelen isteği yine normal check-in olarak kaydeder. İstemci tarafında konum simülasyonu ya da bunun için bir ortam değişkeni yoktur; diğer hesapların konumsuz isteği 403 `DEMO_MODE_FORBIDDEN` alır.
- API adresi `EXPO_PUBLIC_API_URL`'den gelir. Telefonda test ederken LAN IP kullan.
- Metinler Türkçe. Dokunma hedefleri ≥ 44pt. `accessibilityLabel` zorunlu.

## Test
- Birim/bileşen: `jest-expo` + React Native Testing Library.
- UI akışları (Q-03): Maestro (`apps/mobile/.maestro/`).
- Komutlar: `pnpm --filter @hiveitu/mobile lint | typecheck | test | start`.
