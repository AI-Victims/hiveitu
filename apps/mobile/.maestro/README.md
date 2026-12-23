# HiveITU mobil UI akışları (Maestro, #37)

Bu dizin mobil uygulamanın temel UI akışlarını Maestro ile doğrulamak için kullanılır.
Akışlar `apps/mobile/app.json` içindeki Android paket kimliğini (`tr.edu.itu.hiveitu`) kullanır.

## Ön koşullar

- Android emülatörü veya gerçek cihaz, kurulu HiveITU dev/standalone build
- Çalışan API (`EXPO_PUBLIC_API_URL`) ve test hesabı
- Maestro CLI (`maestro --version`)

Akışlar `TEST_EMAIL` ve `TEST_PASSWORD` ortam değişkenlerini kullanır. `checkin.yaml`
deterministik olması için **demo modu açık** bir hesapla çalıştırılmalıdır; aksi hâlde
cihazdan konum izni ve kampüs içi konum gerekir.

## Çalıştırma

```bash
export TEST_EMAIL="demo@itu.edu.tr"
export TEST_PASSWORD="<parola>"
maestro test apps/mobile/.maestro/sign-in.yaml
maestro test apps/mobile/.maestro/checkin.yaml
maestro test apps/mobile/.maestro/explore.yaml
maestro test apps/mobile/.maestro/listings.yaml
```

PowerShell:

```powershell
$env:TEST_EMAIL = "demo@itu.edu.tr"
$env:TEST_PASSWORD = "<parola>"
maestro test apps/mobile/.maestro/checkin.yaml
```

## Akışlar

| Dosya | Kapsam |
|---|---|
| `sign-in.yaml` | Temiz uygulama durumundan ITU e-postasıyla giriş ve Keşfet ekranının açılması |
| `checkin.yaml` | Hızlı geçiş menüsünden Check-in ekranına gitme ve ilk lokasyonda check-in |
| `explore.yaml` | Keşfet ekranında harita/takvim görünümleri ve zaman filtreleri |
| `listings.yaml` | İlanlar sekmesi ve kategori filtrelerinin görünmesi |

> Not: Bu makinede Android SDK/emülatör ve Maestro CLI bulunmadığı için akışlar burada
> koşturulamamıştır; Android ortamı olan bir üye tarafından çalıştırılıp yeşil sonuç
> doğrulanmalıdır.
