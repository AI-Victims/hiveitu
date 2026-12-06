# R-03 Yedeği: Render + Aiven MySQL

> Project Plan v1.2 §6 **R-03**: "Railway deployment problems or plan limits/costs block the cloud deployment."
> Yedek plan: "switch to a free alternative (e.g. Render + Aiven MySQL)"; demo için son çare yerel Docker.
> Bu belge yalnızca **geçiş adımlarını ve bilinen engelleri** anlatır. Yedek ortam önceden kurulmaz.

## Ne zaman geçilir?

Railway'de şu sorunlardan biri çözülemezse, karar ekipçe verilir (`TBD`: son tarih, ADR-0012 Consequences):
- Hesap, ödeme ya da plan limiti deploy'u engelliyor.
- AI imajı (~1 GB sıkıştırılmış, ~2,5 GB açılmış) ya da çalışma belleği planın sınırlarını aşıyor.
- Volume ya da pre-deploy migration beklendiği gibi çalışmıyor.

## Bilinen engeller (geçmeden önce doğrulanacak)

Bu maddeler Render ve Aiven'ın güncel ücretsiz plan koşullarına göre **doğrulanmadı**; geçiş kararından önce kontrol edilmeli.

| Konu | Neden önemli | Kontrol |
|---|---|---|
| Kalıcı disk | Chroma verisi (`/data/chroma`) kalıcı diskte durmalı. Ücretsiz web servisinde kalıcı disk yoksa her yeniden başlatmada indeks kaybolur. | Render'da disk hangi planla geliyor? |
| Pre-deploy komutu | Migration'lar (`alembic upgrade head`) yeni sürümden önce çalışmalı. | Render'da pre-deploy komutu ücretsiz planda var mı? Yoksa migration başlangıç komutuna eklenir: `alembic upgrade head && uvicorn …`. |
| Uyku | Ücretsiz servis boşta kalınca uyuyorsa ilk istek yavaşlar (NFR-03 yük testi, saha testi, demo). | Uyku süresi ve kalkış süresi. |
| Bellek | AI imajı torch ve embedding modelini belleğe yükler. | Ücretsiz planın RAM sınırı yetiyor mu? |
| Aiven MySQL | MySQL 8 olmalı (ADR-0001); bağlantı TLS ister. | Sürüm, depolama sınırı, bağlantı sayısı; `DATABASE_URL`'e TLS parametresi gerekiyor mu? |

## Geçiş adımları

1. **Aiven:** Ücretsiz MySQL servisi aç. Bağlantı bilgilerinden `DATABASE_URL=mysql+pymysql://<user>:<parola>@<host>:<port>/<db>` oluştur (TLS gerekiyorsa sürücü parametresini ekle; doğrulanacak).
2. **Render:** Web Service → repo `AI-Victims/hiveitu`, root `services/api`, Docker ile build. Build argümanı `EXTRAS=[ai]`.
3. Değişkenler: [railway.md §4](railway.md#4-api-servisinin-değişkenleri) ile aynı; yalnızca `DATABASE_URL` Aiven'a göre. `PORT`'u Render verir (imaj `${PORT:-8000}` kullanır).
4. Kalıcı disk varsa `/data/chroma`'ya bağla ve yazma iznini kontrol et ([railway.md §3.3](railway.md#33-chroma-volume)).
5. Migration: pre-deploy komutu varsa `alembic upgrade head`; yoksa başlangıç komutuna ekle (bkz. tablo).
6. Deploy otomasyonu: `deploy.yml` Railway'e özgü. Render'ın GitHub auto-deploy'u kullanılabilir, ama CI'ı beklemez. Render'a özgü bir workflow ayrı bir iş olur (`.github/**` hot file).
7. `/api/v1/health` → `"env":"prod"`. `CORS_ORIGINS`, `WEB_BASE_URL` ve istemci adresleri yeni adrese göre güncellenir.

## Demo için son çare: yerel Docker

Public URL yoktur (D-05'i karşılamaz), saha testinde kullanılamaz. Yalnızca demo için:

```bash
docker compose up -d   # MySQL + API, http://localhost:8000/docs
```

AI özellikleri için API imajı `EXTRAS="[ai]"` ile build edilmelidir.
