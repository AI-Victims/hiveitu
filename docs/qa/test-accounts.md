# Test hesapları: rol atama ve askıya alma

Rol atama ve askıya alma için admin uçları var (`PUT /api/v1/admin/users/{user_id}/roles` ve
askıya alma), ama web'de bunları kullanan admin ekranı henüz yok. Tur 1 ve regresyon
testlerinde (#47, #48, #50) moderatör, kulüp temsilcisi ve admin hesapları
`services/api/scripts/manage_users.py` aracıyla hazırlanır (#81). Prod'daki **ilk admin** de
yalnızca bu araçla atanır.

## Test hesabı açma

1. Uygulamadan bir `@itu.edu.tr` adresiyle kayıt ol ve e-postadaki bağlantıyla hesabı doğrula.
   Araç hesap oluşturmaz, şifre almaz. E-postası doğrulanmamış hesaba rol verilmez.
2. Aracı aşağıdaki gibi çalıştırıp rolleri ata.

## Komutlar

`services/api` klasöründen çalıştırılır. Veritabanı `DATABASE_URL` ortam değişkeniyle seçilir
(`.env` dosyasından da okunur).

```bash
python scripts/manage_users.py set-roles <email> <rol> [<rol> ...]
python scripts/manage_users.py set-status <email> active|suspended
python scripts/manage_users.py show <email>
```

- **Roller:** `student`, `community_moderator`, `club_representative`, `admin`. Bir hesabın
  birden çok rolü olabilir.
- **`set-roles` rolleri verilen kümeyle değiştirir, ekleme yapmaz.** Öğrenci rolünü korumak için
  onu da yaz: `set-roles ali@itu.edu.tr student community_moderator`. Listede `student`
  yoksa araç uyarı yazar ama komutu uygular. Aynı komutu tekrar çalıştırmak sonucu değiştirmez.
- **`set-status suspended`:** kullanıcının açık oturumları bir sonraki istekte
  `403 ACCOUNT_SUSPENDED` alır. `active` hesabı geri açar, ama eski oturumlar geri gelmez;
  kullanıcı yeniden giriş yapmalı (ADR-0007 §4, FR-43).
- **`show`:** e-posta, roller, durum ve doğrulama bilgisini yazar.
- E-posta büyük/küçük harf ve baştaki/sondaki boşluklardan bağımsız eşleşir.
- Başarılı komut sonucu tek satırda yazar ve 0 ile çıkar. Bilinmeyen e-posta, geçersiz rol ya da
  durum, rol verilmemesi, doğrulanmamış hesaba rol atama veya veritabanına bağlanılamaması
  Türkçe hata mesajıyla 1 ile çıkar ve hiçbir şeyi değiştirmez.

Örnek:

```bash
cd services/api
python scripts/manage_users.py set-roles test.moderator@itu.edu.tr student community_moderator
# test.moderator@itu.edu.tr | roller: community_moderator, student | durum: active | e-posta: doğrulandı
```

## Prod (Railway)

Railway'in iç veritabanı adresine yerel makineden erişilemediği için `railway run` yerine
araç API servisinin içinde `railway ssh` ile çalıştırılır (2026-12-17'de prod'da denendi, #281).
Kurulum (SSH anahtarı, ilk bağlantı): `docs/deploy/railway.md` §3.5. Komutlar repo kökünden
tek satırda çalışır; oturum imajın `/app` klasöründe açılır:

```bash
railway ssh --service api -- python scripts/manage_users.py show <email>
railway ssh --service api -- python scripts/manage_users.py set-roles <email> student club_representative
```

- **Önce `show` ile mevcut rollere bak** (yalnızca okur). `set-roles` rolleri baştan yazar;
  listeye mevcut rollerin hepsini ve yeni rolü yaz. İlk admin için: `set-roles <email> student admin`.
- `<email>` yerine adresi doğrudan yaz (`ali@itu.edu.tr`). `<` ve `>` işaretleri kalırsa zsh
  bunları dosya yönlendirmesi sanar ve komut sunucuya gitmez.
- Komut modunda (`railway ssh --service api -- python …`) düz `python` uygulamanın ortamını
  kullanır. Etkileşimli `railway ssh` oturumunda ise `/opt/venv/bin/python` gerekir; düz
  `python` orada `ModuleNotFoundError` verir (`docs/deploy/railway.md` §3.5).
- Anahtarın parolası varsa her komutta sorulur (2026-12-17'de denendi). `railway ssh` oturumu
  root olarak açılır (`docs/deploy/railway.md`); araç yalnızca veritabanına yazdığı için bu
  sorun değil (`set-roles` 2026-12-17'de bu oturumda çalıştı).
- Rol bir sonraki istekte geçerli olur (roller her istekte veritabanından okunur); uygulamadaki
  menüler için sayfayı yenilemek yeterli olabilir.
- Prod'da rol atayan kişi, kime hangi rolü verdiğini ilgili PR'a ya da issue'ya yazar.
- Ayrı bir staging ortamı yok: test turları ve regresyon testleri prod'da yapılır ve test
  hesapları da prod'da açılır. Sürümden önce veritabanı sıfırlanmaz (karar
  2026-12-24, ADR-0012 §1, #479): test içerikleri kaldırılır, test hesapları askıya alınır (#39).
  Demo hesaplarına dokunulmaz; admin ve diğer roller olduğu gibi kalır.
