# Kullanılabilirlik Testi: 3 Öğrenci

> **Issue:** #49 (Q-09) · **WBS:** WBS-14.7 (Project Plan v1.2) · **Tarih:** 2026-12-24 · **Kolaylaştırıcı:** Hamza Can (M-03)
>
> Katılımcılar P1–P3 olarak anonimdir. Kaydedilmemiş bilgiler tahmin edilmedi, "kaydedilmedi" olarak yazıldı.

## 1. Amaç ve Yöntem

- **Amaç:** Ana akışları gerçek öğrencilerle denemek ve NFR-07'yi doğrulamak: dilekçe imzalama, ilana katılma ve check-in, özelliğin ana sayfasından en fazla 3 adım sürmeli.
- **Adım:** Ekranı değiştiren her kullanıcı hareketi, yani dokunma, tıklama ya da form gönderme.
- **Platform:** Check-in ve ilan mobil uygulamada, dilekçe telefonun tarayıcısındaki web sitesinde denendi.
- **Hesap:** Üç oturumda da öğrenci rolünde aynı hesap kullanıldı; hesap, sahibinin izniyle kullanıldı. Kayıt ve giriş bu testte denenmedi.
- **İzin:** Katılımcılardan sözlü izin alındı; yazılı onam formu yoktur.
- **Katılımcılar:** Proje ekibinin dışından öğrenciler.
- **Başlangıç noktası oturumlar arasında farklıydı:** P1 ve P2 her görevde Keşfet (harita) ekranından, P3 özelliğin kendi ekranından başladı. P1 ve P2'nin ilan ve dilekçe sayıları sayfaya gitme adımlarını da içerir.

| Alan | Değer |
|---|---|
| Cihaz | Üç oturumda da Samsung S24 FE, Android 17 (kolaylaştırıcının telefonu) |
| Mobil uygulama | Expo Go; sürüm kaydedilmedi |
| Tarayıcı | Kaydedilmedi |
| Oturum saatleri | Kaydedilmedi |

## 2. Oturumlar

| Katılımcı | Görev | Platform | Başlangıç | Adım | Süre | Sonuç | Bulgu |
|---|---|---|---|---:|---|---|---|
| P1 | Check-in | Mobil | Keşfet | **9** | Kaydedilmedi | İpucuyla tamamladı | B1 |
| P1 | İlana katılma | Mobil | Keşfet | 3 | Kaydedilmedi | Tamamladı | — |
| P1 | Dilekçe imzalama | Web (telefon) | Keşfet | 5 (4 sayfayı bulma, 1 imza) | Kaydedilmedi | Tamamladı | B2 |
| P2 | Check-in | Mobil | Keşfet | 2 | Kaydedilmedi | Tamamladı | — |
| P2 | İlana katılma | Mobil | Keşfet | 3 | Kaydedilmedi | Tamamladı | — |
| P2 | Dilekçe imzalama | Web (telefon) | Keşfet | 3 | Kaydedilmedi | Tamamladı | — |
| P3 | Check-in | Mobil | Keşfet | 2 | Kaydedilmedi | Tamamladı, ipucu yok | — |
| P3 | İlana katılma | Mobil | İlanlar | 2 | Kaydedilmedi | Tamamladı, ipucu yok | — |
| P3 | Dilekçe imzalama | Web (telefon) | Dilekçeler | 1 | Kaydedilmedi | Tamamladı, ipucu yok | — |

## 3. NFR-07 Sonucu (en fazla 3 adım)

| Görev | P1 | P2 | P3 | Hedefi karşılayan |
|---|---|---|---|---|
| Check-in | 9, **aştı** | 2 | 2 | 2/3 |
| İlana katılma | 3 | 3 | 2 | 3/3 |
| Dilekçe imzalama | 1 (sayfadan sonra) | 3 | 1 | 3/3 |

Bütün görevler tamamlandı. İlan ve dilekçe hedefi üç katılımcıda da karşıladı. Check-in'in en kısa yolu 2 adımdır, ama P1 doğru lokasyonu ararken hedefi aştı.

## 4. Bulgular (önem sırasıyla)

Öncelikler kullanılabilirlik önceliğidir, hata önem derecesi değildir.

| No | Öncelik | Bulgu | Görüldüğü yer | Öneri | Issue |
|---|---|---|---|---|---|
| B1 | Yüksek | Check-in yapılacak doğru lokasyonu bulmak zor olabiliyor. P1, Merkezi Derslik B'yi bulana kadar birkaç lokasyon denedi ve ipucu aldı | 1/3 katılımcı | Lokasyon seçimini kolaylaştırmak. Yakındaki lokasyonu önermek, konumun yalnızca check-in anında okunması kararıyla (ADR-0010) çelişmeyecek biçimde değerlendirilmeli | Yok |
| B2 | Orta | Dilekçeler sayfasını bulmak zor olabiliyor. P1 web'de 4 adımda buldu; imza ise tek adım | 1/3 katılımcı | Sayfaya giden yolu kısaltmak | Yok |
| B3 | Orta | Mobil uygulamanın "Hızlı geçiş" menüsünde Dilekçeler ve Topluluklar yok | Test sırasında kolaylaştırıcı fark etti, kodda doğrulandı | İki bağlantıyı menüye eklemek | #491 |

Katılımcılardan ek yorum gelmedi.

## 5. Sınırlamalar

- Üç katılımcı, tek gün. B1 ve B2 birer kişide görüldü, genellenemez.
- P1'e check-in'de cevabı söylemeyen bir ipucu verildi. İpucunun kaçıncı adımda verildiği kaydedilmedi.
- Başlangıç noktası farklı olduğu için P3'ün sayıları P1 ve P2 ile doğrudan karşılaştırılamaz.
- Bir katılımcı testten önce uygulamanın yalnızca kayıt aşamasını görmüştü; denenen üç görevi önceden görmemişti.
- Görev süreleri kaydedilmedi.
- İlana katılma web'de denenmedi. Dilekçe imzalama mobil uygulamada katılımcılarla denenmedi; uygulama web'in dilekçe sayfasını içinde açar. Ekipten Cemalcan (M-02) uygulamada denedi, bu bir katılımcı sonucu değildir.
- Bilgisayar ekranında ve iPhone'da denenmedi.
