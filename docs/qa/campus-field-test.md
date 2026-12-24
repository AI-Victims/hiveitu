# Kampüs Saha Testi: Check-in Yarıçapları

> **Issue:** #38 (Q-03) · **WBS:** WBS-9.4 (Project Plan v1.2) · **Tarih:** 2026-12-24 · **Test eden:** Hamza Can (M-03)
>
> Gözlemler test edene aittir. Kaydedilmemiş bilgiler tahmin edilmedi, "kaydedilmedi" olarak yazıldı.

## 1. Ortam

| Alan | Değer |
|---|---|
| Yer | İTÜ Ayazağa Kampüsü |
| Telefon | Samsung S24 FE, Android 17 |
| Uygulama | HiveITU mobil, Expo Go |
| API | Canlı (Railway) |
| Bağlantı | Mobil veri |
| Test edilen commit | Kaydedilmedi |

## 2. Yöntem ve Kabul Kuralı

- Test eden, Keşfet haritasında lokasyonu seçip "Check-in yap" düğmesine bastı. Demo modu kullanılmadı.
- Saatler ekran görüntülerinin kayıt saatidir. 6 numaralı satırın ekran görüntüsü yoktur. Görüntüler repoya konmadı.
- **Kabul kuralı:** Lokasyon noktasına mesafe yarıçapa eşit ya da ondan küçükse check-in kabul edilir.
- **Gösterilen mesafe:** Uygulama ret mesafesini 10 m'ye yukarı yuvarlar. Örneğin "170 m", 160 m'den fazla ve en çok 170 m demektir. Kabulde mesafe gösterilmez.
- **"Bugün zaten check-in yaptınız" kabul sayılır:** Mesafe, günlük kayıttan önce kontrol edilir. 17 numaralı deneme bunu gösteriyor: o gün check-in yapılmış lokasyon, uzaktan yine mesafe hatası verdi.
- Yarıçaplar `services/api/app/modules/locations/seed.py` dosyasındandır; ekranda gösterilen yarıçaplar bunlarla aynıydı.

## 3. Ölçümler

"Kabul (tekrar)", "Bugün zaten check-in yaptınız" mesajıdır.

| No | Saat | Lokasyon | Yarıçap | Durulan yer | Beklenen | Sonuç | Gösterilen mesafe | Not |
|---:|---|---|---:|---|---|---|---|---|
| 1 | 14:24 | Merkezi Derslik B | 60 m | Gölet Yurtları | Sınırda | Kabul | — | Haritada noktaya uzaklık yaklaşık 60 m. Rozetler: Merkezi Derslik B, İlk Adım |
| 2 | 14:38 | Bilgisayar ve Bilişim Fakültesi | 60 m | Gölet Yurtları | Ret | Ret | 240 m | |
| 3 | 14:39 | Kimya-Metalurji Fakültesi | 70 m | Gölet Yurtları | Ret | Ret | 150 m | |
| 4 | 14:39 | Elektrik-Elektronik Fakültesi | 80 m | Gölet Yurtları | Ret | Ret | 350 m | |
| 5 | 14:40 | Merkezi Derslik A | 60 m | Gölet Yurtları | Ret | Ret | 520 m | |
| 6 | 14:40–14:48 arası | Merkezi Derslik B | 60 m | Merkezi Derslik B, kapı önü | Kabul | **Ret** | Kaydedilmedi | Beklenmedik. Yaklaşık 3–4 deneme; kesin sayı ve saatler kaydedilmedi |
| 7 | 14:47 | Bilgisayar ve Bilişim Fakültesi | 60 m | Merkezi Derslik B, kapı önü | Ret | Ret | 160 m | |
| 8 | 14:48 | Merkezi Derslik B | 60 m | Merkezi Derslik B, kapı önü | Kabul | Kabul (tekrar) | — | 6 numaradaki retlerden sonra |
| 9 | 14:52 | Bilgisayar ve Bilişim Fakültesi | 60 m | Bilgisayar ve Bilişim, kapı önü | Kabul | Kabul | — | Rozet: Bilgisayar ve Bilişim Fakültesi |
| 10 | 14:54 | Bilgisayar ve Bilişim Fakültesi | 60 m | Bina içi, Z kodlu sınıfların katı (ana girişin bir kat altı) | Kabul | Kabul (tekrar) | — | |
| 11 | 14:55 | Elektrik-Elektronik Fakültesi | 80 m | Bilgisayar ve Bilişim binasının yanı | Ret | Ret | 170 m | |
| 12 | 14:59 | Elektrik-Elektronik Fakültesi | 80 m | Elektrik-Elektronik, kantin kapısı | Kabul | Kabul | — | Rozet: Elektrik-Elektronik Fakültesi |
| 13 | 15:00 | Elektrik-Elektronik Fakültesi | 80 m | Bina içi, zemin kat, Z kodlu sınıfların önü | Kabul | Kabul (tekrar) | — | |
| 14 | 15:01 | Elektrik-Elektronik Fakültesi | 80 m | Bina içi, 5. blok, 1. kat | Kabul | Kabul (tekrar) | — | |
| 15 | 15:02 | Merkezi Derslik A | 60 m | Elektrik-Elektronik'in ön kapısının karşısı, yol kenarı | Ret | Ret | 170 m | |
| 16 | 15:04 | Kimya-Metalurji Fakültesi | 70 m | Elektrik-Elektronik'in ön kapısının karşısı, yol kenarı | Ret | Ret | 350 m | Bkz. bulgu B3 |
| 17 | 15:08 | Merkezi Derslik B | 60 m | Elektrik-Elektronik'in ön kapısının karşısı, yol kenarı | Ret | Ret | 330 m | O gün bu lokasyonda check-in vardı |
| 18 | 15:16 | Kimya-Metalurji Fakültesi | 70 m | Kimya-Metalurji, ön giriş | Kabul | Kabul | — | Rozet: Kimya-Metalurji Fakültesi |
| 19 | 15:16 | Kimya-Metalurji Fakültesi | 70 m | Bina içi, 3. kat, 301 numaralı derslik önü | Kabul | Kabul (tekrar) | — | |
| 20 | 15:20 | Elektrik-Elektronik Fakültesi | 80 m | Kimya-Metalurji binasının yakını (kesin yer kaydedilmedi) | Ret | Ret | 210 m | O gün bu lokasyonda check-in vardı |
| 21 | 15:28 | Merkezi Derslik A | 60 m | Bina içi, zemin kat, kantin önü | Kabul | Kabul | — | Rozetler: Merkezi Derslik A, Kampüs Gezgini |
| 22 | 15:29 | Merkezi Derslik A | 60 m | Merkezi Derslik A, ana giriş | Kabul | Kabul (tekrar) | — | |
| 23 | 15:47 | Elektrik-Elektronik Fakültesi | 80 m | Elektrik-Elektronik'in ön kapısının karşısı, yol kenarı | Belirsiz | Ret | 110 m | O gün bu lokasyonda check-in vardı |
| 24 | 15:47 | Elektrik-Elektronik Fakültesi | 80 m | Elektrik-Elektronik, ön kapının hemen önü | Kabul | Kabul (tekrar) | — | 23 numaralı denemeden 24 saniye sonra |

## 4. Özet

6 numaralı satır tek deneme olmadığı ve sayısı kesin bilinmediği için toplamlara katılmadı.

| Ölçü | Sayı |
|---|---:|
| Sonucu kayıtlı deneme | 23 |
| Kabul | 12 (5 yeni check-in, 7 tekrar) |
| Ret | 11 |
| Beklenen sonucu veren | 21 |
| Beklenen sonucu önceden kesin olmayan | 2 (no 1 kabul, no 23 ret) |
| Ayrıca: sayısı kesin olmayan beklenmedik ret | Yaklaşık 3–4 (no 6) |

| Lokasyon | Yarıçap | Girişte / kapıda | Bina içinde | Uzaktan ret (gösterilen) |
|---|---:|---|---|---|
| Merkezi Derslik A | 60 m | Kabul | Kabul | 170, 520 m |
| Merkezi Derslik B | 60 m | Önce ret, sonra kabul | **Yapılamadı:** binaya girilemedi (kapalı olduğu düşünülüyor) | 330 m |
| Bilgisayar ve Bilişim Fakültesi | 60 m | Kabul | Kabul | 160, 240 m |
| Elektrik-Elektronik Fakültesi | 80 m | Kabul (kantin kapısı ve ön kapı) | Kabul (iki yer) | 110, 170, 210, 350 m |
| Kimya-Metalurji Fakültesi | 70 m | Kabul | Kabul | 150, 350 m |

## 5. Bulgular ve Yarıçap Önerisi

- **B1. Uzaktan check-in kabul edilmedi.** Uzaktan yapılan 11 denemenin hepsi reddedildi. Kaydedilen en küçük ret mesafesi 110 m (yarıçap 80 m); yarıçapın hemen dışı (ör. 60 m yarıçapta 70 m) denenmedi.
- **B2. Merkezi Derslik B'nin kapısında ilk denemeler reddedildi, sonraki deneme kabul edildi.** Olası neden, doğrulanmadı: telefon konumunun geç güncellenmesi ya da o an düşük doğrulukta olması. Mesafeler kaydedilmediği için neden ayırt edilemiyor.
- **B3. Elektrik-Elektronik'in ön kapısı yarıçapın içinde, karşısındaki yol kenarı dışında.** Yol kenarında 110 m ile ret, kapının hemen önünde kabul alındı (no 23, 24). 80 m yarıçap ön kapı için yeterli. Aynı bölgedeki 16 numaralı denemenin 350 m'si, koordinatlara göre noktaya en az yaklaşık 120 m uzaklık demektir; 110 m'den farkın olası nedeni, doğrulanmadı: durulan yerin tam aynı olmaması ya da telefon konumundaki sapma.
- **B4. Gölet Yurtları'ndan Merkezi Derslik B'ye check-in kabul edildi.** Uzaklık yaklaşık 60 m, yarıçap 60 m: sınırda ve kurala uygun.
- **B5. Bina içinde konum yeterli oldu.** Girilebilen 4 binada, 5 ayrı noktada yapılan denemelerin hepsi kabul edildi.
- **B6. Günlük tekrar ve rozetler beklendiği gibi çalıştı.** Aynı gün ikinci check-in yeni rozet vermedi. "Kampüs Gezgini" rozeti 5. farklı lokasyonda geldi.

**Yarıçap önerisi (test eden):** Test edilen 5 lokasyonun yarıçapı değiştirilmesin. Merkezi Derslik B'de yarıçap küçültülürse kapıdaki retler artabilir.

## 6. Harita ve Ders Sayfası (mobil veri)

| Kontrol | Sonuç |
|---|---|
| Harita | Düzgün açıldı |
| Ders sayfası (gömülü görünüm) | Düzgün çalıştı |
| Doküman asistanı | Kayıtlı sorulardan biri soruldu, cevap düzgün geldi; süresi kaydedilmedi |

Bu kontrollerin saati ve açılan ders kaydedilmedi.

## 7. Sınırlamalar

- Tek telefon, tek işletim sistemi (Android), tek gün ve tek kişi. iOS'ta denenmedi.
- 23 lokasyonun 5'i test edildi. Diğer 18 lokasyonun koordinatı ve yarıçapı sahada doğrulanmadı.
- Merkezi Derslik B'nin içinde ölçüm yapılamadı; binaya girilemedi.
- Telefonun bildirdiği konum doğruluğu kaydedilmedi.
- Ertesi gün aynı lokasyonda yeniden check-in denenmedi.
- Başka kullanıcılardan geri bildirim alınmadı; #38'in başlığındaki geri bildirim turu yapılmadı.
