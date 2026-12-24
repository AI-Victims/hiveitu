# HiveITU v1.0.0 Sürüm Notları

> **Issue:** #39 (Q-04) · **WBS:** WBS-13.4 (Project Plan v1.2) · **Tarih:** 2026-12-24 · **Hazırlayan:** Hamza Can (M-03)
>
> İlk tam sürüm. Kapsam Requirements Specification v1.1'dir; kapsamdaki gereksinimler FR numaralarıyla verildi.

## 1. HiveITU nedir?

İTÜ öğrencileri için web ve mobil uygulama. Ders talebi, dilekçe, ders toplulukları, çalışma grupları, slayt asistanı, ilanlar, kampüs etkinlikleri ve rozet oyununu birleştirir. Yalnızca `@itu.edu.tr` adresiyle kayıt olunur.

| Parça | Nasıl açılır? |
|---|---|
| Web | https://web-production-3dcf5077.up.railway.app |
| Mobil | Expo Go ile, ekibin bilgisayarından. Mağaza sürümü ve APK yoktur |

## 2. Özellikler

**Hesap ve erişim (FR-01–FR-05, FR-39)**
- İTÜ e-postasıyla kayıt, e-posta doğrulama, giriş ve çıkış.
- Dört rol: öğrenci, topluluk moderatörü, kulüp temsilcisi, yönetici.
- Mobilde ders özellikleri ikinci bir giriş istemeden uygulama içinde açılır.

**Dersler ve talep (FR-06–FR-08)**
- Dönemin ders kataloğu, arama, "almak istediklerim" listesi ve hoca tercihi.
- Ders başına talep ve hoca tercihi sayıları.

**Topluluklar ve çalışma grupları (FR-09–FR-12, FR-18–FR-21)**
- Her ders için topluluk: duyurular, tartışmalar, yorumlar ve sabitleme.
- Açık ya da özel çalışma grupları, davet ve katılım istekleri.

**Dilekçeler (FR-13–FR-17)**
- Kontenjan artırma, yeni şube ve açılmayan ders dilekçeleri; imzalama ve imzayı geri çekme.
- AI destekli taslak.
- Dilekçeyi imzalayan herkes tek sayfalık resmî dilekçe formunu alır. Ders, imza tarihi, ad ve e-posta dolu gelir; bölüm, numara, gerekçe ve imza gibi alanlar elle doldurulur. Dilekçenin uygulamadaki başlığı ve metni PDF'te yer almaz. Dilekçeyi açan da önce imzalar. PDF tarayıcıda açılır, oradan indirilir.
- Açılmayan ders dilekçesi imza eşiğine ulaşınca dersin topluluğu açılır.

**Slayt asistanı (FR-22–FR-27)**
- Açılan dokümandan, sayfa göstererek cevap verir. Cevap dokümanda yoksa bunu söyler.
- Soruya eklenen komutlar: `[slayt N]` belirli bir slaytı açıklatır, `[basit]` daha sade anlatım, `[ai]` cevabın altına "AI açıklaması (slaytta yok)" başlıklı ayrı bir bölüm ekler, `[yeni]` saklanan cevabı kullanmadan yeni cevap üretir ve bu cevap saklanmaz.
- Aynı ya da benzer soruda saklanan cevabı kullanır; dokümana sorulan sorular topluluk üyelerine listelenir.
- Kullanıcı başına günlük AI hakkı vardır ve kalan hak gösterilir.

**İlanlar, etkinlikler ve rozetler (FR-28–FR-35)**
- Spor, oyun ve diğer kategorilerde ilan; katılma ve ayrılma.
- Etkinlik takvimi, kampüs haritası ve "Şu an" filtresi.
- 23 kampüs noktasında check-in, lokasyon ve aktivite rozetleri. Konum yalnızca check-in anında okunur, saklanmaz.

**Bildirimler ve profil (FR-36–FR-38, FR-48)**
- Uygulama içi bildirimler; rozetleri, toplulukları ve ilanları gösteren profil. Lokasyon rozetleri gizlenebilir.

**Moderasyon ve yönetim (yönetim ekranları yalnızca web, FR-40–FR-47)**
- İçerik bildirme: topluluk içerikleri ve slayt cevapları web'de ve mobilin Dersler sekmesinde, ilanlar yalnızca web'de.
- Paylaşılan içerikte AI ön kontrolü.
- Yalnızca web'de: sıralanabilen ve filtrelenebilen moderasyon kuyruğu; kullanıcı ve rol yönetimi, CSV ile ders listesi, imza eşiği, kulüpler ve kampüs noktaları.

**Görünüm:** Web ve mobilde ortak tasarım, açık ve koyu temalar.

## 3. Gereksinim Belgesinden Farklar

| Gereksinim | Requirements Specification v1.1 | v1.0.0 |
|---|---|---|
| FR-16 | PDF'i yalnızca dilekçeyi açan alır; PDF'te dilekçenin metni ve imza sayısı bulunur | PDF'i imzalayan herkes alır, dilekçeyi açan da önce imzalar. PDF resmî dilekçe formudur: dilekçenin başlığı ve metni yer almaz, imza sayısı sayfa altında yazar (#499) |

`docs/RequirementsSpec.md` yeni davranışa göre güncellendi; yayımlanan v1.1 sürümü eski metni içerir.

## 4. Bilinen Sınırlar

Durumlar 2026-12-24'te GitHub'dan okundu.

| Issue | Sınır |
|---|---|
| — | Slayt asistanında `[ai]` komutlu istekler 10 saniyeyi aşabiliyor (yerel ölçümde 16 yeni cevaptan 2'si, en uzunu 11,06 sn; 24 Aralık'ta canlıda 5 istekten dördü 5,22–8,69 sn, biri 11,45 sn). Komutsuz sorularda NFR-04 karşılandı. Düzeltmesi bu sürümde yok |
| #490 | Web'de Bildirimler ve Profil, 360 px genişlikte çok uzun bir kelimede yana kayıyor |
| #501 | Check-in'de doğru lokasyonu bulmak zor olabiliyor; kullanılabilirlik testinde 3 öğrenciden biri 9 adım attı (hedef en fazla 3) |
| #489 | Merkezi Derslik B'nin kapısında check-in ilk denemelerde reddedilebiliyor; nedeni doğrulanmadı |
| #261 | Slayt araması yerel koşularda aralıklı hata verdi; canlıda görülmedi, nedeni bilinmiyor |

- 23 kampüs noktasının 5'i sahada denendi (`docs/qa/campus-field-test.md`).
- Etkinlik oluşturma, moderasyon ve yönetim ekranları mobilde yoktur.
- AI hizmetine ulaşılamazsa yeni cevap ve taslak üretilmez; saklanan cevaplar ve öteki özellikler çalışır.

## 5. Kurulum ve Belgeler

- Yerel kurulum: `README.md`
- Test sonuçları: `docs/qa/test-report.md`
- Railway kontrol listesi: `docs/release/railway-checklist.md`
- AI kullanım özeti: `docs/release/ai-usage-summary.md`
