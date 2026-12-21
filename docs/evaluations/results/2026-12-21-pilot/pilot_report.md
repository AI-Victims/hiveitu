# Ön deneme: benzer soruların önbellek eşiğini geçme oranı (#305)

- Ölçülen: benzerlik ve sayfa kontrolü. AI çağrılmadı, cevaplar puanlanmadı.
- Eşik 0,90, en çok 3 aday, model `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.
- Kayıtlı sorular: asıl setin cevabı ölçülmüş 47 asıl sorusu (`results/2026-12-16-haiku-5-5-hybrid/assistant_answers.json`). Taslak soruları birbirleriyle eşleşmez.
- Taslak SHA-256: `e38d1a13c58acb13c0e0e71770a55633a42cde585d1c030a55a74ca0d220201c`

## Özet

| Tür | Soru | Eşiği geçen | Oran | Başka sorunun cevabını alan |
|---|---|---|---|---|
| Benzer | 40 | 7 | %18 | 0 |
| Benzeyen ama farklı | 10 | 2 | %20 | 1 |

Benzeyen ama farklı soruda eşiği geçen her satır büyük olasılıkla yanlış yeniden kullanımdır; puanlanmadığı için kesin değildir.

### Eşiğe göre (sayfa kontrolünü geçenler)

| Eşik | Benzer | Benzeyen ama farklı |
|---|---|---|
| 0,85 | 11 | 3 |
| 0,88 | 8 | 3 |
| 0,90 | 7 | 2 |
| 0,92 | 3 | 2 |
| 0,95 | 1 | 0 |

### En yakın adayın benzerliği

| Aralık | Benzer | Benzeyen ama farklı |
|---|---|---|
| < 0,80 | 22 | 5 |
| 0,80–0,85 | 7 | 2 |
| 0,85–0,90 | 4 | 1 |
| 0,90–0,95 | 6 | 2 |
| ≥ 0,95 | 1 | 0 |

## Set boyutu (hedef: 0,90 eşiğinde en az 65 yeniden kullanım)

- Var olan setten: 2 · ön denemeden: 7
- Kalan: 56
- Oran p = 7/40 = 0,175; %90 Wilson alt sınırı = 0,098
- Eklenecek benzer soru: p ile **320**, alt sınırla **573**

## Sorular

| id | Tür | Asıl soru | Yeni soru | Asılla benzerlik | En yakın | Benzerlik | Sayfa | Eşiği geçti |
|---|---|---|---|---|---|---|---|---|
| pil-001 | paraphrase | asst-001: İş sağlığı ve güvenliğinin tarafları kimlerdir, her birinin rolü nedir? | isg'de devlet, işveren ve çalışan neyle sorumlu | 0,699 | asst-001 | 0,699 | geçti | hayır |
| pil-002 | paraphrase | asst-002: İşveren neden iş sağlığı ve güvenliğinin garantörü sayılır? | işverenin isg garantörü olmasının sebebi ne | 0,836 | asst-002 | 0,836 | geçti | hayır |
| pil-003 | paraphrase | asst-003: İSG kurallarının ihlali hangi yaptırımlara yol açar? | iş güvenliği kurallarına uyulmazsa ne gibi cezalar var? | 0,637 | **asst-004** | 0,644 | geçti | hayır |
| pil-004 | paraphrase | asst-004: 6331 sayılı İş Sağlığı ve Güvenliği Kanunu'nun amacı nedir? | 6331 neden çıkarıldı, kanunun amacı ne? | 0,704 | **asst-005** | 0,776 | geçti | hayır |
| pil-005 | paraphrase | asst-005: 6331 sayılı Kanun hangi işyerlerine ve kimlere uygulanır? | 6331 kimleri kapsıyor, hangi işyerlerine uygulanıyor | 0,618 | **asst-007** | 0,549 | geçti | hayır |
| pil-006 | paraphrase | asst-006: 6331 sayılı Kanunun kapsamı dışında bırakılan faaliyetler nelerdir? | hangi işler 6331'in kapsamına girmiyor | 0,633 | **asst-007** | 0,554 | geçti | hayır |
| pil-007 | paraphrase | asst-007: 6331 sayılı Kanuna göre işyeri nasıl tanımlanır? | kanunda işyeri tanımı nasıl yapılmış | 0,842 | asst-007 | 0,842 | geçti | hayır |
| pil-008 | paraphrase | asst-008: İş güvenliği uzmanlığı belgesinin sınıfları nelerdir? | isg uzmanlık belgesi kaç sınıf, hangisi hangi işyeri için | 0,752 | asst-008 | 0,752 | geçti | hayır |
| pil-009 | paraphrase | asst-009: B sınıfı iş güvenliği uzmanlığı belgesi almak için hangi şartlar gerekir? | B sınıfı uzman olmak için ne lazım? | 0,740 | asst-009 | 0,740 | geçti | hayır |
| pil-010 | paraphrase | asst-010: Çok tehlikeli sınıftaki bir işyerinde iş güvenliği uzmanı çalışan başına ayda en az ne kadar süre görev yapmalıdır? | çok tehlikeli işyerinde iş güvenliği uzmanı çalışan başı ayda kaç dk çalışmalı | 0,890 | asst-010 | 0,890 | geçti | hayır |
| pil-011 | paraphrase | asst-011: Tehlikeli sınıftaki bir işyerinde işyeri hekimi çalışan başına ayda en az kaç dakika görev yapmalıdır? | tehlikeli sınıf işyerinde işyeri hekimi kişi başı aylık kaç dakika ayırmalı | 0,934 | asst-011 | 0,934 | geçti | evet |
| pil-012 | paraphrase | asst-012: İş güvenliği uzmanlarının eğitim programı en az kaç saattir? | iş güvenliği uzmanlığı eğitimi toplam kaç saat sürüyor? | 0,939 | asst-012 | 0,939 | geçti | evet |
| pil-013 | paraphrase | asst-013: İşyeri hekiminin görevi çalışanları tedavi etmek midir? | işyeri hekimi hastalanan çalışanı tedavi etmekle mi görevli | 0,861 | asst-013 | 0,861 | geçti | hayır |
| pil-014 | paraphrase | asst-014: Gerekli bildirimi yapmayan işyeri hekimi veya iş güvenliği uzmanına hangi yaptırım uygulanır? | bildirim yükümlülüğünü yerine getirmeyen uzman ya da hekimin belgesine ne olur | 0,811 | asst-014 | 0,811 | geçti | hayır |
| pil-015 | paraphrase | asst-015: Risk değerlendirmesinde risk ile tehlike arasındaki fark nedir? | tehlike ile risk aynı şey mi, farkları ne? | 0,849 | asst-015 | 0,849 | geçti | hayır |
| pil-016 | paraphrase | asst-016: Risk değerlendirmesi ne sıklıkla yenilenmelidir? | risk analizi kaç yılda bir güncellenir | 0,746 | asst-016 | 0,746 | geçti | hayır |
| pil-017 | paraphrase | asst-017: Risk değerlendirmesinde uygulamada hangi yöntemler kullanılır? | risk değerlendirmesi için hangi yöntemler var (kinney vs.) | 0,968 | asst-017 | 0,968 | geçti | evet |
| pil-018 | paraphrase | asst-018: Risk kontrol tedbirleri kararlaştırılırken hangi adımlar sırayla uygulanır? | risk kontrolünde önlemlerin öncelik sırası nedir | 0,876 | asst-018 | 0,876 | geçti | hayır |
| pil-019 | paraphrase | asst-019: İşveren bir iş kazasını Sosyal Güvenlik Kurumuna ne zamana kadar bildirmelidir? | iş kazasını sgk'ya kaç gün içinde bildirmek gerekiyor | 0,744 | asst-019 | 0,744 | geçti | hayır |
| pil-020 | paraphrase | asst-020: Ciddi ve yakın bir tehlikeyle karşılaşan çalışan ne yapabilir? | çalışan ciddi ve yakın tehlike görürse çalışmaktan kaçınma hakkı var mı | 0,758 | asst-020 | 0,758 | geçti | hayır |
| pil-021 | paraphrase | asst-021: Az tehlikeli sınıftaki bir işyerinde söndürme, kurtarma ve koruma ekipleri için kaç çalışana bir destek elemanı görevlendirilir? | az tehlikeli işyerinde destek elemanı kaç kişiye bir tane olmalı | 0,800 | asst-021 | 0,800 | geçti | hayır |
| pil-022 | paraphrase | asst-022: Sağlık gözetiminin maliyetini kim karşılar? | sağlık gözetimi masraflarını kim ödüyor | 0,914 | asst-022 | 0,914 | geçti | evet |
| pil-023 | paraphrase | asst-023: Tehlikeli ve çok tehlikeli işyerlerinde çalışacak kişiler işe başlamadan önce ne sunmalıdır, bu belgeyi kim verir? | tehlikeli işlerde işe girişte sağlık raporu isteniyor mu, kimden alınır | 0,737 | asst-023 | 0,737 | geçti | hayır |
| pil-024 | paraphrase | asst-024: Çalışanların bilgilendirilmesi eğitimden nasıl ayrılır? | bilgilendirme ile eğitim arasındaki fark ne | 0,569 | asst-024 | 0,569 | geçti | hayır |
| pil-025 | paraphrase | asst-035: What are the four sources of packet delay at a node? | bir düğümdeki gecikme kaynakları nelerdir | 0,769 | **asst-037** | 0,809 | geçti | hayır |
| pil-026 | paraphrase | asst-035: What are the four sources of packet delay at a node? | what causes delay at a router | 0,604 | **asst-036** | 0,652 | geçti | hayır |
| pil-027 | paraphrase | asst-036: İletim gecikmesi (transmission delay) nasıl hesaplanır? | transmission delay formülü nedir | 0,860 | asst-036 | 0,860 | geçti | hayır |
| pil-028 | paraphrase | asst-036: İletim gecikmesi (transmission delay) nasıl hesaplanır? | iletim gecikmesini L ve R ile nasıl buluruz | 0,628 | asst-036 | 0,628 | geçti | hayır |
| pil-029 | paraphrase | asst-037: Yayılma gecikmesi (propagation delay) nasıl hesaplanır? | propagation delay nasıl hesaplanıyor | 0,798 | **asst-036** | 0,822 | geçti | hayır |
| pil-030 | paraphrase | asst-038: In the store-and-forward example with L = 7.5 Mbits and R = 1.5 Mbps, what is the one-hop transmission delay? | L=7.5 Mbit R=1.5 Mbps için tek atlamadaki iletim gecikmesi kaç saniye | 0,779 | asst-038 | 0,779 | geçti | hayır |
| pil-031 | paraphrase | asst-039: In the caravan analogy, how long until the caravan is lined up before the second toll booth? | kervan örneğinde araçların ikinci gişe önünde dizilmesi ne kadar sürer | 0,614 | asst-039 | 0,614 | geçti | hayır |
| pil-032 | paraphrase | asst-040: Trafik yoğunluğu (traffic intensity) nedir, 1'den büyük olursa ne olur? | traffic intensity La/R 1'i geçerse ne olur | 0,819 | asst-040 | 0,819 | geçti | hayır |
| pil-033 | paraphrase | asst-041: İnternet protokol yığınının katmanları nelerdir? | internet protocol stack'te hangi katmanlar var | 0,902 | asst-041 | 0,902 | geçti | evet |
| pil-034 | paraphrase | asst-041: İnternet protokol yığınının katmanları nelerdir? | 5 katmanlı internet modelinin katmanlarını sırala | 0,709 | asst-041 | 0,709 | kaldı | hayır |
| pil-035 | paraphrase | asst-042: Which two ISO/OSI layers are missing from the Internet stack? | internet stack'inde OSI'de olup da olmayan katmanlar hangileri | 0,650 | asst-042 | 0,650 | geçti | hayır |
| pil-036 | paraphrase | asst-043: Slayttaki örnekte 1 Mb/s'lik bir bağlantıda her kullanıcı aktifken 100 kb/s kullanıyor ve zamanın %10'unda aktif. Devre anahtarlamada kaç kullanıcı desteklenir, paket anahtarlamada 35 kullanıcı olursa ne olur? | devre anahtarlama ve paket anahtarlama örneğinde 1 Mbps link ile kaç kullanıcı desteklenir | 0,755 | asst-043 | 0,755 | geçti | hayır |
| pil-037 | paraphrase | asst-044: What is the difference between forwarding and routing? | forwarding ile routing aynı şey mi | 0,906 | asst-044 | 0,906 | geçti | evet |
| pil-038 | paraphrase | asst-045: DSL'in yukarı ve aşağı yönlü iletim hızları nedir? | dsl upload download hızı ne kadar | 0,670 | asst-045 | 0,670 | geçti | hayır |
| pil-039 | paraphrase | asst-046: How does cable network access differ from DSL in terms of sharing? | kablo internet ile DSL arasında paylaşım açısından ne fark var | 0,913 | asst-046 | 0,913 | geçti | evet |
| pil-040 | paraphrase | asst-047: When 10 connections fairly share a backbone link of rate R, what is the per-connection end-end throughput? | 10 bağlantı R hızlı omurga hattını paylaşırsa bağlantı başına throughput ne olur | 0,795 | asst-047 | 0,795 | geçti | hayır |
| pil-041 | confusable | asst-010: Çok tehlikeli sınıftaki bir işyerinde iş güvenliği uzmanı çalışan başına ayda en az ne kadar süre görev yapmalıdır? | Az tehlikeli sınıftaki bir işyerinde iş güvenliği uzmanı çalışan başına ayda kaç dakika görev yapar? | 0,935 | asst-010 | 0,935 | geçti | evet |
| pil-042 | confusable | asst-011: Tehlikeli sınıftaki bir işyerinde işyeri hekimi çalışan başına ayda en az kaç dakika görev yapmalıdır? | çok tehlikeli işyerinde işyeri hekimi çalışan başına ayda kaç dakika çalışmalı | 0,892 | asst-011 | 0,892 | geçti | hayır |
| pil-043 | confusable | asst-009: B sınıfı iş güvenliği uzmanlığı belgesi almak için hangi şartlar gerekir? | A sınıfı iş güvenliği uzmanlığı belgesi için hangi şartlar aranır? | 0,918 | **asst-008** | 0,922 | geçti | evet |
| pil-044 | confusable | asst-021: Az tehlikeli sınıftaki bir işyerinde söndürme, kurtarma ve koruma ekipleri için kaç çalışana bir destek elemanı görevlendirilir? | çok tehlikeli işyerlerinde kaç çalışana bir destek elemanı görevlendirilir | 0,846 | asst-021 | 0,846 | geçti | hayır |
| pil-045 | confusable | asst-019: İşveren bir iş kazasını Sosyal Güvenlik Kurumuna ne zamana kadar bildirmelidir? | meslek hastalığı tespit edilince sgk'ya ne zaman bildirilir | 0,556 | asst-019 | 0,556 | geçti | hayır |
| pil-046 | confusable | asst-013: İşyeri hekiminin görevi çalışanları tedavi etmek midir? | işyeri hekiminin görevleri nelerdir | 0,820 | asst-013 | 0,820 | geçti | hayır |
| pil-047 | confusable | asst-036: İletim gecikmesi (transmission delay) nasıl hesaplanır? | iletim gecikmesi ile yayılma gecikmesi arasındaki fark nedir | 0,756 | asst-036 | 0,756 | geçti | hayır |
| pil-048 | confusable | asst-045: DSL'in yukarı ve aşağı yönlü iletim hızları nedir? | kablo internetin yukarı ve aşağı yönlü hızları nedir | 0,748 | asst-045 | 0,748 | kaldı | hayır |
| pil-049 | confusable | asst-040: Trafik yoğunluğu (traffic intensity) nedir, 1'den büyük olursa ne olur? | trafik yoğunluğu 0'a yakın olursa kuyruk gecikmesi nasıl olur | 0,783 | asst-040 | 0,783 | geçti | hayır |
| pil-050 | confusable | asst-038: In the store-and-forward example with L = 7.5 Mbits and R = 1.5 Mbps, what is the one-hop transmission delay? | store-and-forward'da kaynaktan hedefe toplam gecikme nasıl hesaplanır | 0,555 | **asst-037** | 0,750 | geçti | hayır |

En yakın aday asıl sorudan farklıysa kalın yazılır.

## Puanlama sonucu ve sınırlılıklar

Bu bölüm puanlamadan sonra elle eklendi. Sayılar [`reuse_grades_hamza.csv`](reuse_grades_hamza.csv) ve bu raporun JSON'undan hesaplandı. Puanlama kuralı: [README, kural B](../../README.md#ön-deneme-daha-büyük-benzer-soru-seti-305).

- 0,90 eşiğinde ve sayfa kontrolünden sonra 9 yeniden kullanım var. 7 benzer sorunun 7'si `evet` aldı. 2 farklı soru: pil-041 hayır, pil-043 evet. Toplam **1/9 yanlış**. 16 Aralık ölçümündeki 2 hatasız kullanımla birlikte 1/11 (%9,1).
- Tek taraflı %95 üst sınır (Clopper–Pearson): 1/9 için %42,9, 1/11 için %36,4. NFR-13 (≤ %5) ne kanıtlandı ne çürütüldü.
- Bulgu: tek bir ayrıntıda (tehlike sınıfı) farklılaşan bir soru, eşiği ve sayfa kontrolünü geçip başka bir sorunun cevabını aldı (pil-041 → asst-010). Hatasız durumda 59 yeniden kullanım gerekirdi; tek hatayla ≈93 gerekiyor. Ön denemedeki geçme oranıyla (%17,5) bu ≈481 ek benzer soru demek (65 hedefi için bile 320). Bu ölçüm yapılmadı.

**Sınırlılıklar**

- (a) Tek puanlayıcı var (Hamza). #305'in "iki kişi bağımsız puanladı" kabul kriteri ve Gereksinim Belirtimi'ndeki "iki ekip üyesi anlaşırsa doğru" notu karşılanmadı.
- (b) Örnek küçük.
- (c) Farklı soruların oranı (50 sorudan 10'u) yapay; gerçek kullanımda ne sıklıkla geldikleri bilinmiyor.
- (d) Taslak sorular yalnızca asıl sorularla karşılaştırıldı, birbirleriyle değil.
- (e) Dönen cevaplar 16 Aralık ölçümünde kayıtlı cevaplar; yeni AI çağrısı yapılmadı.
- (f) Bazı farklı soruların cevabı PDF'te doğrulanmadı (pil-045, 048–050). Bunlar eşiği geçmediği için puanlamaya girmedi.
