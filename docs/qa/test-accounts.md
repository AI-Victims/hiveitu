# Test hesapları: rol atama ve askıya alma

Rol atama ve askıya alma için henüz uç yok (admin paneli T-12'de gelecek). Tur 1 ve regresyon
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

> **Doğrulanmadı.** Bu bölüm #43 (Railway kurulumu) bitince Railway'de denenecek ve güncellenecek.

Railway'in iç veritabanı adresine yerel makineden erişilemediği için `railway run` yerine
API servisinin içinde `railway ssh` ile çalıştırılır (servis adı #43'te belli olacak):

```bash
railway ssh   # API servisini seç
python scripts/manage_users.py set-roles <email> student admin
```

- Prod'da rol atayan kişi, kime hangi rolü verdiğini ilgili PR'a ya da issue'ya yazar.
- Ayrı bir staging ortamı yok: test turları ve regresyon testleri prod'da yapılır ve test
  hesapları da prod'da açılır. Sürümden önce veritabanı sıfırlanır ve yalnızca seed verisi
  yüklenir (ADR-0012 taslağı, #80; Test Strategy §7, #58). İlk admin sıfırlamadan sonra
  yeniden atanır.
