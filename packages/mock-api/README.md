# @hiveitu/mock-api — Sözleşmeden Mock API (#44, F-08)

Web ve mobil ekranlar, API'leri hazır olmadan bu sunucuya karşı geliştirilir ve denenir.

```bash
pnpm install
pnpm mock            # http://localhost:4010 (MOCK_PORT, MOCK_HOST ile değişir)
```

**Node 22.18 veya üstü gerekir.** Sunucu TypeScript'i derlemeden, Node'un type stripping desteğiyle
çalıştırır (`node src/main.ts`). `node -v` daha eskiyse Node'u güncelleyin (CI `.nvmrc`: 22).

## Uygulamayı mock'a bağlamak

Ayrı bir "mock modu" bayrağı yok: uygulamanın API adresini mock'a çevirmek yeterli.

| Uygulama | Ayar |
|---|---|
| Mobil (Expo Go, telefon) | `apps/mobile/.env` → `EXPO_PUBLIC_API_URL=http://<bilgisayarın LAN IP'si>:4010` (açılışta yazdırılır) |
| Mobil (simülatör) | `EXPO_PUBLIC_API_URL=http://localhost:4010` (Android emülatörü: `http://10.0.2.2:4010`) |
| Web | API adresini okuyan değişken (#5'te belirlenir) → `http://localhost:4010` |

CORS her kaynağa açık. Sunucu `0.0.0.0`'da dinler, aynı ağdaki telefonlar erişebilir.

## Demo hesaplar

Hepsinin şifresi **`hive-demo`**. Kişiler uydurmadır.

| Hesap | Rol |
|---|---|
| `ogrenci@itu.edu.tr` | öğrenci (bazı ders talepleri, topluluk üyelikleri, imzalar var) |
| `demo@itu.edu.tr` | öğrenci, demo hesabı (konumsuz check-in, ADR-0010 §4) |
| `moderator@itu.edu.tr` | öğrenci + topluluk moderatörü (BLG 223E) |
| `admin@itu.edu.tr` | yönetici |

## Neler var

- **Rotalar sözleşmeden üretilir:** açılışta `contracts/openapi.json` okunur; oradaki her uç tanınır.
  - Handler'ı yazılmış uç seed verisinden yanıt verir.
  - Handler'ı olmayan uç `501 {"error":{"code":"NOT_MOCKED",…}}` döner (ADR-0008 zarfı).
  - Sözleşmede olmayan yol `404`, yanlış metot `405`; korumalı uç token'sız `401 UNAUTHORIZED`.
- **Mock'lanan alanlar:** oturum (giriş, yenileme, çıkış, mobil→web handoff, `users/me`), health,
  dersler (arama, detay, dönem, talep ekle/kaldır, taleplerim), topluluklar (benimkiler, üyelik,
  başlık, yorum ve duyurular), dilekçeler (liste, oluştur, imzala/geri çek), slayt dokümanları
  (liste, paylaşılan sorular ve soru sorma), sosyal ilanlar (liste, aç, düzenle, iptal, katıl/ayrıl),
  konumlar.
- **Durum bellektedir:** imza, talep, üyelik, başlık ve yorumlar sonraki isteklerde görünür.
  Sunucu yeniden başlayınca seed'e döner.
- **İlanlar ve sorular:** ilan zamanları sunucu açılışına göre gelecekte verilir. Slayt sorusu yapay
  zekâsız yanıtlanır: saklı bir soruyla aynı ya da en az iki anlamlı sözcüğü ortaksa o cevap döner,
  değilse `is_not_covered: true`.

Hata kodları backend'dekilerle aynıdır (ör. `COURSE_NOT_FOUND`, `PETITION_ALREADY_SIGNED`,
`COMMUNITY_MEMBERS_ONLY`, `TOKEN_EXPIRED`), ama iş kurallarının tamamı taklit edilmez
(eşiğe ulaşan dilekçe için topluluk açılışı, moderasyon ve AI kontrolü yok; imza eşiği sabit 50).

## Denetim uçları (sözleşmede yok, yalnızca mock)

| İstek | Ne yapar |
|---|---|
| `POST /__mock/reset` | Tüm durumu seed'e döndürür (oturumlar dahil) |
| `POST /__mock/expire-tokens` | Tüm erişim token'larını süresi dolmuş sayar: istemcinin yenileme akışını denemek için |

## Geliştirme

- `src/handlers/<alan>.ts`: uçlar; anahtar sözleşmedeki yolla birebir aynı (`"GET /api/v1/courses"`).
- `src/seed/*.ts`: seed verisi. Tipler `@hiveitu/shared`'ın üretilen şemalarından gelir: sözleşme
  değişip `pnpm contract:generate` çalışınca uyumsuz seed/handler `typecheck`'te kırılır.
- `pnpm --filter @hiveitu/mock-api test`: sözleşme testi (her handler sözleşmede var, 501/404/401
  davranışı, seed dolu) ve `createApiClient` ile uçtan uca test. CI'da `pnpm -r test` ile çalışır.
