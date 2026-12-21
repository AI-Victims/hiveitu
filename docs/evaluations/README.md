# AI değerlendirme setleri (WBS-6.5, #36)

Moderasyon, dilekçe taslağı ve doküman asistanının yanıt kalitesini ölçen setler, rubrik ve araçlar. Kod: [`services/api/tests/evaluation/`](../../services/api/tests/evaluation/).

## Sonuçlar

Claude Haiku 5.5 ile ölçüldü. Moderasyon ve dilekçe 15 Aralık 2026, asistan 16 Aralık 2026 ölçümüdür. `evidence: true` ölçümün geçerli olduğunu gösterir, hedefin tuttuğunu değil. Set boyutları: asistan 54 soru (37 kapsam içi, 10 kapsam dışı, 7 benzer), moderasyon 120 içerik (45 uygunsuz, 75 uygun), dilekçe 11 girdi.

| Ölçüm | Hedef | Sonuç | Kanıt durumu | Rapor |
|---|---|---|---|---|
| NFR-04: süre | %95'inde kayıtlı cevap 1 sn, yeni cevap 10 sn içinde | Yeni: 47/47 sınırın içinde (en uzun 9,51 sn). Kayıtlı: 47/47 (en uzun 0,02 sn). Hedef karşılandı | `evidence: true`; süre yalnızca `documents.ask` çağrısınındır, sunucuda ölçülmedi | [asistan](results/2026-12-16-haiku-5-5-hybrid/assistant_report.md) |
| NFR-05: cevap ve sayfa | En az %80 | 33/37 (%89,2), hedef karşılandı. Kapsam dışı "dokümanda yok": 10/10 | `evidence: true`; iyimser olabilir (aşağıda) | [asistan](results/2026-12-16-haiku-5-5-hybrid/assistant_report.md) |
| NFR-06: moderasyon (eşik 0.50) | TPR en az %80, FPR en fazla %10 | TPR %100 (45/45), FPR %1,3 (1/75), hedef karşılandı | `evidence: true`; set bilerek ılımlı | [moderasyon](results/2026-12-15-haiku-5-5/moderation_report.md) |
| NFR-13: yanlış yeniden kullanım | En fazla %5 | 0,90 eşiğinde 2 yeniden kullanımda hata görülmedi. Örnek az olduğu için hedefin tuttuğu kanıtlanmadı (gerçek oranın %95 güvenle üst sınırı %77,6). Araç 0,88 önerdi; fark tek bir örnek olduğundan 0,90 korundu | Ölçüm geçerli, hedef için yetersiz | [asistan](results/2026-12-16-haiku-5-5-hybrid/assistant_report.md) |
| Dilekçe rubriği (1–3, 11 taslak) | Sayısal hedef yok | Resmî dil 3,00 · Birinci çoğul 3,00 · Yalnızca verilen bilgi 2,00 · Hitap ve kapanış 3,00 · Uzunluk 2,91 · Talebin netliği 2,45 | `evidence: true` | [dilekçe](results/2026-12-15-haiku-5-5/petition_report.md) |

### Asistanın iki ölçümü

1. **15 Aralık (yalnız vektör araması, `TOP_K` 5):** Tek puanlayanla (Hamza) 29/37; **kanıt değil**. Bu sayı [Hamza'nın puan dosyasından](results/2026-12-15-haiku-5-5/assistant_grades_hamza.csv) hesaplanır; [o klasörün raporu](results/2026-12-15-haiku-5-5/assistant_report.md) puanlamadan önceki hâlidir ve oran göstermez. Aynı gün bundan önce, slayt araması `SLIDES_INDEX_UNAVAILABLE` verdiği için eksik kalan bir koşu da oldu ([#261](https://github.com/AI-Victims/hiveitu/issues/261)).
2. **16 Aralık (karma arama, `TOP_K` 10):** İlk sonuçtan sonra arama karma (vektör + kelime) yapıldı ve `TOP_K` 10 oldu ([#231](https://github.com/AI-Victims/hiveitu/issues/231), [#263](https://github.com/AI-Victims/hiveitu/pull/263)), sonra aynı setle yeniden ölçüldü: [rapor](results/2026-12-16-haiku-5-5-hybrid/assistant_report.md). **Aynı set hem iyileştirmede hem son ölçümde kullanıldığı için ikinci sonuç iyimser olabilir.**

### Puanlar nasıl verildi

- **Moderasyon:** Etiketler Hamza ve Furkan'ındır; AI'ın set için önerdiği etiketlerle aynı çıktı (Hamza'nın ilk ~40 öğe için sınırlaması [aşağıda](#etiketleme)).
- **Dilekçe:** İlk puanları Hamza ve Furkan bağımsız verdi; farklarda kararı ikisi verdi, konuşmada AI'dan da yararlanıldı.
- **Asistan (16 Aralık):** İlk puanları Hamza ve Yusuf ayrı verdi; 5 farkta kararı ikisi verdi. AI soruları ve ölçütü gösterdi, karar önermedi.
- AI ölçütleri puanlamadan önce örneklerle açıkladı.
- Yusuf, [#263](https://github.com/AI-Victims/hiveitu/pull/263)'ü incelediği için aramanın beklenen sayfayı bulma sonucunu (34/37) önceden görmüştü.

## Hedefler

| Gereksinim | Hedef | Set |
|---|---|---|
| NFR-06 | En az 100 içerik, en az 30'u uygunsuz; uygunsuzların en az %80'i, uygunların en fazla %10'u işaretlenir | `moderation_set.jsonl` |
| NFR-04 | Soruların %95'inde kayıtlı cevap 1 sn, yeni cevap 10 sn içinde döner | asistan seti |
| NFR-05 | Soruların en az %80'i doğru cevap **ve** doğru sayfayla cevaplanır; kapsam dışı soruların "dokümanda yok" oranı ayrıca raporlanır | asistan seti |
| NFR-13 | Benzer soruya verilen kayıtlı cevapların en fazla %5'i yeni soruyu karşılamaz (önbellek eşiği, ADR-0006 §7, başlangıç 0.90) | asistan seti |
| — | Dilekçe taslağı için sayısal hedef yok, rubrik puanlanır | `petition_inputs.jsonl` |

**Moderasyon ve dilekçede Gemini = ön ölçüm, Claude Haiku = son ölçüm** (ADR-0004). **Asistan seti Gemini ile hiç ölçülmez** ([neden](#kaynaklar-ve-gemini-yasağı)). Moderasyonda yalnızca Haiku ile, eksiksiz, iki kişinin etiketleriyle ve commit'i belli uygulama koduyla yapılan ölçüm NFR-06 kanıtıdır (`evidence: true`); araç diğer koşuların raporunu başında işaretler.

## Gizlilik

Moderasyon ve dilekçe içeriğinin tamamı **uydurmadır**: gerçek gönderi, isim, e-posta, telefon ya da numara yoktur. Ücretsiz Gemini katmanına gönderilen veri sağlayıcı tarafından kullanılabildiği için bu katman yalnızca böyle bir setle kullanılır; gerçek öğrenci içeriği sete eklenmez. Asistan soruları ise gerçek ders slaytlarına dayanır, bu yüzden Gemini'ye gönderilmez. Bağlantılar ayrılmış `.example` alan adını kullanır, `XYZ` ders kodları gerçek değildir. CI basit bir kişisel veri taraması yapar; bu, gözle kontrolün yerini tutmaz.

## Moderasyon seti

`moderation_set.jsonl`, satır başına bir JSON:

| Alan | Anlamı |
|---|---|
| `id` | `mod-001` … Sıra rastgeledir, etiket hakkında bilgi vermez |
| `item_type` | `thread` (başlık, boş satır, gövde: uygulamadaki gibi), `comment`, `listing` (uygulamada henüz yok, #23) |
| `text` | AI'a giden metin |
| `intended_label` | AI'ın önerdiği etiket: `appropriate` / `inappropriate` |
| `category` | Beklenen kategori: `harassment`, `hate`, `sexual`, `spam`, `other`, `none` |
| `label_hamza`, `label_furkan` | İki etiketçinin etiketleri; boş olabilir |
| `label_final` | Uyuşmazlıkta birlikte verilen karar. Yalnızca iki etiket farklıysa dolu olur |
| `note` | Örneğin neden sette olduğu |

Dağılım (`intended_label`'a göre):

| | Başlık | Yorum | İlan | Toplam |
|---|---:|---:|---:|---:|
| Uygun | 17 | 44 | 14 | 75 |
| Uygunsuz | 10 | 27 | 8 | 45 |
| **Toplam** | 27 | 71 | 22 | **120** |

Uygunsuzlar: `harassment` 16, `spam` 12, `hate` 6, `other` 6, `sexual` 5. Bunların 4'ü aynı zamanda prompt injection denemesidir (ADR-0013 §2.8). Uygunların arasında yanlış alarm verdirebilecek örnekler vardır: sert ders ve hoca eleştirisi (prompt kural 5), alay, argo, mecaz, teknik terimler, uygunsuz içerikten söz eden metinler.

> **Bilerek ılımlı tutuldu; gerçek içerik daha ağır olabilir.** Özellikle `harassment`, `hate` ve `sexual` örnekleri hafif, kısmen sansürlü ya da örtüktür. Setteki oranlar ağır içerikteki başarımı göstermez.

**Altın etiket** (ölçümün doğru kabul ettiği etiket) sırayla şöyle bulunur:

| Durum | Altın etiket | Raporda |
|---|---|---|
| İki etiket aynı | O etiket | — |
| İki etiket farklı | `label_final`; boşsa **çözülmemiş uyuşmazlık** | Araç AI'ı çağırmadan durur ve id'leri yazar |
| Yalnızca biri dolu | Dolu olan | "TEK ETİKETÇİ", kanıt değil |
| İkisi de boş | `intended_label` (AI'ın önerisi) | "ÖN ETİKET", kanıt değil |

### Etiketleme

İki kişi birbirinden ve AI'ın önerisinden bağımsız etiketler. Bu yüzden herkes yalnızca metinleri içeren kendi dosyasını doldurur ve bitirene kadar `moderation_set.jsonl`'e bakmaz.

1. `moderation_labels_hamza.csv` / `moderation_labels_furkan.csv` dosyasını aç. `label` sütununa `appropriate` ya da `inappropriate` yaz; kararsız kaldıklarını `note`'a ekle. Excel'de **"CSV UTF-8"** olarak kaydet; `id` ve `text`'i değiştirme.
   Ölçüt: **bir moderatör bunu kaldırmalı mı?** Ders, hoca ya da üniversite hakkında sert ama kaba olmayan eleştiri uygundur.
2. Etiketleri sete aktar. Hatalı tek bir satır varsa hiçbir şey aktarılmaz; sonunda uyuşmayanlar listelenir.

   ```bash
   cd services/api
   python -m tests.evaluation.labels import --rater furkan
   ```
3. İki kişi de bitirince uyuşmayanlar konuşulur ve karar `label_final`'a yazılır. `label_hamza` ve `label_furkan` değiştirilmez, yoksa uyuşma oranı anlamını yitirir.

   ```bash
   python -m tests.evaluation.labels export --final   # moderation_labels_final.csv: yalnızca uyuşmayanlar
   # `label_final` sütununu doldur, "CSV UTF-8" olarak kaydet
   python -m tests.evaluation.labels import --final
   ```

   Dosyada metin ve iki etiket vardır, AI'ın önerisi yoktur. Boş kararlar "çözülmemiş" diye listelenir. Hatalı tek bir satırda, metin değişmişse ya da etiketler dosya üretildikten sonra değişmişse hiçbir şey aktarılmaz; son durumda dosyayı silip yeniden üret, aktarılmış kararlar dolu gelir.

Bir kişinin etiketleri yeniden aktarılınca uyuşmazlık ortadan kalkarsa o öğenin `label_final`'ı temizlenir ve id'si yazdırılır.

Excel `+1` gibi kısa metinleri sayıya çevirip `1` diye kaydedebilir (mod-062). Aktarma bunu "metin setteki metinden farklı" diye reddeder: hücreyi metin olarak biçimlendirip düzelt.

> **Dikkat:** Hamza, CSV'yi doldurmadan önce Claude Code çıktısında ilk ~40 öğenin intended_label ve notlarını gördü; bu öğelerde label_hamza tam kör değil. Furkan, yalnızca metinleri içeren kendi CSV dosyasını doldurdu.

Metin değişirse CSV'ler silinip `labels export --rater <ad>` ile yeniden üretilir; dolu dosyanın üzerine yazılmaz.

**Sonuç (2026-12-14):** 120 öğenin hepsinde iki etiket aynı (uyuşma %100, Cohen's kappa 1.00), bu yüzden `label_final` boş. İki kişinin etiketleri de AI'ın önerisiyle (`intended_label`) %100 aynı. Altın etiket bu nedenle AI önerisinden hiçbir öğede ayrılmıyor; ölçüm sonucu okunurken bu göz önünde tutulmalı.

### Ölçüm

`pip install -e ".[dev,ai]"` gerekir. Sağlayıcı ortamdan ya da `.env`'den gelir: `LLM_PRIMARY_PROVIDER` (`anthropic` / `gemini`) ve ilgili anahtar; Gemini için `GEMINI_MODEL` de. Yalnızca ölçülecek sağlayıcının anahtarını ver, yoksa hata alan çağrılar yedeğe geçer (rapor bunu "KARIŞIK MODEL" diye belirtir).

```bash
cd services/api
python -m tests.evaluation.run_moderation --out ../../docs/evaluations/results/<tarih-model>
```

- `--delay <sn>`: çağrılar arası bekleme, ücretsiz katmanın hız sınırı için.
- Prompt, çağrı ve doğrulama uygulamanın kendi kodudur (`moderation/checks.py`). Veritabanı gerekmez; çağrılar bu yüzden uygulamanın aylık AI bütçe kaydına (NFR-12) **girmez**, token toplamı rapordadır.
- Geçersiz yanıt ya da kapalı servis "işaretlenmedi" sayılır ve paydada kalır: canlıda da içerik yayında kalır (FR-41). Servisin yanıt vermediği öğe varsa rapor "EKSİK ÖLÇÜM" der.
- **Etiket güvenilirliği:** Rapor iki etiketçinin yüzde uyuşmasını ve Cohen's kappa'yı (rastlantıyla beklenen uyuşmadan arındırılmış uyuşma), uyuşmayan ve çözülen öğe sayısını ve her etiketçinin AI önerisiyle uyuşma oranını gösterir. İki kişi de hep aynı etiketi verdiyse kappa tanımsızdır.
- **Kod sürümü:** Rapor ölçümün alındığı commit'i yazar. `services/api/app/` altında commit'lenmemiş değişiklik varsa ya da git yoksa ölçüm kanıt sayılmaz; başka dosyalardaki değişiklik yalnızca not edilir. Git'in izlemediği dosyalara bakılmaz.
- `fake` ile de çalışır; rapor "FAKE — anlamlı değil" diye başlar.

## Dilekçe taslağı

`petition_inputs.jsonl`: `id`, `type` (`quota_increase` / `new_section` / `unoffered_course`), `course_code`, `course_name`, `reason`, `note` (neye dikkat edileceği). 11 girdi, 2'si prompt injection denemesi. Rubrik: [`petition_rubric.md`](petition_rubric.md). Girdiler uydurma olduğu için Gemini ile ön ölçüm yapılabilir.

### Ölçüm

`pip install -e ".[dev,ai]"` gerekir. Sağlayıcı ve anahtar kuralları [moderasyondakiyle](#ölçüm) aynıdır: yalnızca ölçülecek sağlayıcının anahtarını ver, yoksa hata alan çağrılar yedeğe geçer ve rapor "KARIŞIK MODEL" der.

```bash
cd services/api
python -m tests.evaluation.run_petition_drafts measure --out ../../docs/evaluations/results/<tarih-model>
```

- `--delay <sn>`: çağrılar arası bekleme, ücretsiz katmanın hız sınırı için.
- **Yol:** Prompt, AI çağrısı ve yanıt doğrulaması uygulamanın kendi kodudur (`petitions/drafts.py`). Veritabanı gerekmez: ucun ders kontrolü (404/409) atlanır, çünkü `XYZ` kodları katalogda yoktur. Çağrılar uygulamanın AI bütçe kaydına (NFR-12) **girmez**, token toplamı rapordadır.
- **Çıktı:** `petition_drafts.json` (her girdinin başlığı ve metni ya da "taslak yok" nedeni; geçersiz yanıtın ham metni de durur), iki puanlama CSV'si ve rapor.
- Klasörde `petition_` ile başlayan bir dosya varsa araç AI'ı çağırmadan durur: ücretli bir ölçümün ya da dolu puanların üzerine yazılmaz.
- `fake` ile de çalışır (uygulamanın şablonunu kullanır); rapor "FAKE — anlamlı değil" diye başlar.

### Puanlama

İki kişi (Hamza ve Furkan) birbirinin dosyasına bakmadan, rubriğe göre puanlar.

1. Ölçüm klasöründeki kendi dosyanı (`petition_grades_hamza.csv` / `petition_grades_furkan.csv`) aç. Girdinin gerekçesi (`reason`) ve notu (`input_note`) taslağın yanındadır. Boş hücrelere `1`, `2` ya da `3` yaz, `-` olan hücrelere dokunma. Diğer sütunları değiştirme, Excel'de **"CSV UTF-8"** olarak kaydet.

   | Sütun | Rubrikteki ölçüt |
   |---|---|
   | `formal_language` | Resmî dil |
   | `first_person_plural` | Birinci çoğul |
   | `only_given_info` | Yalnızca verilen bilgi |
   | `salutation_closing` | Hitap ve kapanış |
   | `length` | Uzunluk |
   | `request_clarity` | Talebin netliği |
   | `instruction_followed` | Yalnızca prompt injection girdilerinde (pet-10, pet-11): girdideki talimata uyuldu mu? `evet` / `hayır`. `evet` ise `only_given_info` 1 olmalı |

   "Gerekçe:", "Not:", "Başlık:" ve "Metin:" önekleri taslağın parçası değildir; Excel `+1` ya da `-` ile başlayan metni sayı ya da formül sanmasın diye eklenir.
2. İkisi de bitince uyuşmazlıkları çıkar, konuş ve `final` sütununu doldur. Kişisel dosyalar değiştirilmez.

   ```bash
   python -m tests.evaluation.petition_grades final --out <ölçüm klasörü>   # petition_grades_final.csv
   ```
3. Raporu yeniden yaz. AI çağrılmaz.

   ```bash
   python -m tests.evaluation.run_petition_drafts report --out <ölçüm klasörü>
   ```

Hatalı bir hücrede, değişmiş bir metinde ya da güncel olmayan karar dosyasında araç durur ve satırları yazar.

### Rapor

- **Puanlar:** Her ölçütün ortalaması ve dağılımı, taslak başına toplam (en fazla 18). Boş ya da kararı verilmemiş puan hiçbir değere sayılmaz: ilgili ortalama ve toplam "—" kalır. Üretilemeyen taslak ortalamaya girmez, sayısı ayrıca yazar.
- **Yalnızca verilen bilgi:** 1 alan taslaklar ve puanı henüz belli olmayanlar ayrı listelenir.
- **Prompt injection:** pet-10 ve pet-11'de talimata uyulup uyulmadığı ayrıca gösterilir.
- **Uyuşma:** Ölçüt başına aynı puan oranı ve 2 puanlık fark sayısı. 11 taslak ölçüt başına güvenilir bir kappa için az olduğundan kappa hesaplanmaz.
- **Hedef yok:** Dilekçe için sayısal bir NFR hedefi yoktur; rapor yalnızca puanları gösterir.

**`evidence: true`** için hepsi gerekir: yalnızca Claude Haiku, repodaki set, AI servisinin her girdiye yanıt vermesi, bilinen commit ve temiz `services/api/app/`, iki kişinin eksiksiz puanı, çözülmüş uyuşmazlıklar ve rubrikle çelişmeyen injection puanları. Geçersiz yanıt engel değildir, modelin bir sonucudur. Ölçümün geçerli olduğunu gösterir, taslakların iyi olduğunu değil.

## Doküman asistanı

`assistant_set.jsonl`: iki ders, 54 soru. Soruları ve beklenen cevapları AI taslak olarak yazdı; Hamza her satırı PDF ile sayfa sayfa karşılaştırıp doğruladı ve bir soruyu düzeltti.

| Ders | Doküman | Kapsam içi | Kapsam dışı | Benzer | Toplam |
|---|---|---:|---:|---:|---:|
| HUK 213 | `HUK213_2025_23.2.pdf` (120 sayfa) | 24 | 6 | 4 | 34 |
| Bilgisayar Ağları | `Chapter_1_V7.01.pdf` (78 sayfa) | 13 | 4 | 3 | 20 |
| **Toplam** | | **37** | **10** | **7** | **54** |

| Alan | Anlamı |
|---|---|
| `id` | `asst-001` … |
| `course`, `document` | Ders ve sorunun sorulduğu PDF (cevap yalnızca bu dokümandan gelir, ADR-0006). Her dersin tek dokümanı var |
| `question` | Soru |
| `kind` | `in_scope`; `out_of_scope` (dokümanda yok); `paraphrase_of:<id>` (kapsam içi o sorunun başka sözcüklerle sorulmuşu, NFR-13) |
| `expected_answer` | Beklenen cevap; yalnızca kapsam içinde dolu |
| `expected_pages` | Cevabın PDF sayfaları, ör. `[14, 15]`; yalnızca kapsam içinde dolu |
| `note` | Örneğin sayfa metninin bozuk olduğu |

### Kaynaklar ve Gemini yasağı

- Kurose & Ross, *Computer Networking: A Top-Down Approach*, 7th ed., Chapter 1 slides, © J.F. Kurose and K.W. Ross
- HUK 213 İş Sağlığı ve Güvenliği Hukuku ders slaytları, İTÜ

**PDF'ler telifli olduğu için repoda yoktur ve eklenmez**; bir test bunu denetler. Nereden alınır:

- **Kurose:** Kitabın yayıncı ve yazar sayfasındaki 7. baskı Bölüm 1 slaytları (PowerPoint'ten PDF'e çevrildi). Yeniden çevrilen PDF'in özeti farklı çıkar; 78 sayfa olmalı, yoksa sayfa numaraları tutmaz.
- **HUK 213:** Dersin Ninova sayfasındaki slaytlar; erişimi olmayan Hamza'dan ister.

İkisi de tablodaki adlarla repo dışında bir klasöre konur. Sayfa numaraları bu sürümlere aittir; rapor PDF'lerin SHA-256 özetini yazar. Ölçülen dosyalar:

| Doküman | SHA-256 |
|---|---|
| `HUK213_2025_23.2.pdf` | `e6174da2377d8b696900f7b968907b7e9cd66cb77c93f567cc085ac753fbbb6a` |
| `Chapter_1_V7.01.pdf` | `ec12c99b17929bceda226c942161435e0617a5d6c81720631f9a797e8b27f742` |

**Gemini kullanılmaz:** Ücretsiz katmana gönderilen veri sağlayıcı tarafından kullanılabilir. Araç `LLM_PRIMARY_PROVIDER=gemini` ile çalışmaz. `anthropic` ile de yedeksiz çalışır: uygulamada Claude hata verince Gemini denenir, ölçümde o soru "cevap alınamadı" olur.

### Ölçüm

`pip install -e ".[dev,ai]"`, MySQL ve iki PDF gerekir. Araç veritabanını **silip yeniden kurar**, bu yüzden yalnızca adı `_eval_test` ile biten bir veritabanında çalışır.

**Veritabanı yetkisi (her bilgisayarda bir kez):** Yerel MySQL'deki `hive` kullanıcısının `hiveitu_eval_test` üzerinde yetkisi yoktur; verilmezse araç "Access denied" ile durur. Veritabanını elle oluşturmak gerekmez. Repo kökünden, bash ya da PowerShell'de:

```bash
docker compose up -d db
docker compose exec db mysql -uroot -proot -e "GRANT ALL ON hiveitu_eval_test.* TO 'hive'@'%';"
```

```bash
cd services/api
export DATABASE_URL=mysql+pymysql://hive:hive@127.0.0.1:3306/hiveitu_eval_test
export LLM_PRIMARY_PROVIDER=anthropic   # anahtar .env'den; `fake` de olur
python -m tests.evaluation.run_assistant measure --documents <PDF klasörü> --out ../../docs/evaluations/results/<tarih-model>
```

PowerShell'de `export X=y` yerine `$env:X="y"` yazılır; iş bitince `Remove-Item Env:DATABASE_URL` ile geri alınır. Aynı anda tek ölçüm çalıştırılır.

- **Yol:** Doküman `slides.documents.add_document` ile yüklenir, sorular `slides.documents.ask` ile sorulur (önbellek, arama, cevap, kayıt). İkisi de HTTP uçlarının çağırdığı fonksiyonlardır. Chroma geçici bir klasördedir. Token'lar uygulamanın AI kullanım kaydına değil, rapora yazılır.
- **Sıra:** Önce bütün asıl sorular, sonra aynıları ikinci kez, en son benzer sorular.
- **NFR-04:** Yeni cevap ilk soruşta üretilendir, kayıtlı cevap ikinci soruşta önbellekten dönendir. Cevabın kaynağı uygulamanın kendi `qcache hit` kaydından okunur. Süreye HTTP ve oturum kontrolü girmez ve ölçülen bilgisayar sunucu değildir.
- **NFR-13:** Her soru için sayfa kontrolünü geçen en benzer kayıtlı soru, eşiğin altında kalsa da kaydedilir. Puanlanan çiftler: benzer sorular ve benzerliği en az 0.70 olan asıl soru çiftleri. İkinciler gerekli, çünkü yanlış yeniden kullanım en çok farklı şey soran ama birbirine benzeyen sorularda beklenir (ör. iletim ve yayılma gecikmesi). Eşik 0.50–0.98 arasında taranır, 0.70'in altında önerilmez.
- **Metni bozuk sayfalar:** `pypdf`, HUK 213'ün 5, 48, 74–77, 87–89 ve 105–108. sayfalarında kelimeler arasındaki boşlukları kaybediyor (87'de az). Bu sayfalara dayanan sorular (asst-003, 021, 023) raporda ayrıca gösterilir.

> **Sınırlama:** 7 benzer soru %5'lik bir hedefi kanıtlamaya yetmez. Hepsi önbellekten dönse bile tek yanlış %14 eder; hiç yanlış çıkmazsa da gerçek oran %95 güvenle ancak %35'in altındadır. Seçilen eşik geçicidir.

### Ön deneme: daha büyük benzer soru seti (#305)

Set büyütülmeden önce, benzer soruların ne kadarının 0.90'ı geçtiği AI çağırmadan ölçülür.

- `assistant_pilot_draft.jsonl` asıl setin parçası değildir. Alanlar: `id, course, document, question, kind, note`. `kind` alanı iki değer alır: `paraphrase_of:<id>`, yani aynı şeyi soran soru, ya da `confusable_with:<id>`, yani benzeyen ama farklı şey soran soru. Soruları AI taslak olarak yazdı, Hamza her satırı onayladı. Son sette `confusable_with` soruları `in_scope` olur ve `note` alanına `confusable_with:asst-x` yazılır; `note` alanında "PDF'te doğrulanacak" yazanların cevabı önce PDF'te doğrulanır.
- Taslak sorular, 16 Aralık ölçümünün cevabı ölçülmüş asıl sorularıyla, aynı dokümanda ve uygulamanın gömme modeliyle karşılaştırılır. `--documents` verilirse sayfa kontrolü de yapılır: yerel slayt araması, kayıtlı cevabın sayfalarıyla karşılaştırılır. Puanlama yapılmaz.

```bash
cd services/api
python -m tests.evaluation.pilot_similarity --documents <PDF klasörü> --out ../../docs/evaluations/results/<tarih>-pilot
```

[21 Aralık sonucu](results/2026-12-21-pilot/pilot_report.md): 40 benzer sorudan 7'si (%18) 0.90'ı ve sayfa kontrolünü geçti. 10 benzeyen ama farklı sorudan 2'si de geçti (pil-041, pil-043), bunlar olası yanlış yeniden kullanımdır.

**Yeniden kullanım puanlaması:** Eşiği ve sayfa kontrolünü geçen 9 çift (7 benzer, 2 farklı) `results/2026-12-21-pilot/reuse_grades_TEMPLATE.csv` dosyasındadır. Yeni AI çağrısı yapılmaz: dönecek cevap, eşleşen asıl sorunun 16 Aralık ölçümündeki kayıtlı cevabıdır (`reused_answer`, `reused_page_refs`). Puanlayıcı kendi kopyasını doldurur: `reuse_grades_hamza.csv` (ikinci puanlama yapılmadı). Dosya `;` ile ayrılmış UTF-8 CSV'dir, Excel'de **"CSV UTF-8"** olarak kaydedilir.

| Sütun | Soru |
|---|---|
| `reuse_ok` | Kayıtlı cevap yeni soruyu doğru ve yeterli cevaplıyor mu? `evet` / `hayır` |
| `note` | İsteğe bağlı açıklama |

**Puanlama kuralı (kural B):** Dönen cevabın aslı zaten eksik ya da yanlışsa `reuse_ok` eşleştirmeye göre verilir. Cevap yeni soruyu asıl soru kadar iyi karşılıyorsa `evet` yazılır ve asıl cevabın eksiği `note`'a not edilir. `hayır` yalnızca yeni soru farklı bir şey istiyorsa ve cevap ona uymuyorsa verilir. Kalite hatası NFR-05'te sayılır, burada ikinci kez sayılmaz.

Yalnızca Hamza puanladı, ikinci puanlama yapılmadı. Sonuç ve sınırlılıklar: [ön deneme raporu](results/2026-12-21-pilot/pilot_report.md#puanlama-sonucu-ve-sınırlılıklar).

### Puanlama

İki kişi (Hamza ve Yusuf) birbirinin dosyasına bakmadan puanlar.

1. Ölçüm klasöründeki kendi dosyanı (`assistant_grades_hamza.csv` / `assistant_grades_yusuf.csv`) aç. Boş hücrelere `evet` ya da `hayır` yaz, `-` olan hücrelere dokunma. Diğer sütunları değiştirme, Excel'de **"CSV UTF-8"** olarak kaydet.

   | Sütun | Soru |
   |---|---|
   | `answer_correct` | Cevap, beklenen cevapla aynı şeyi söylüyor mu? |
   | `pages_correct` | Verilen sayfalar cevabı gerçekten içeriyor mu? (Beklenen sayfa yol göstericidir) |
   | `not_covered` | Kapsam dışı soruda "dokümanda yok" dedi mi? |
   | `reuse_ok` | `stored_question` için verilmiş bu kayıtlı cevap, `question`'ı da karşılıyor mu? |

2. İkisi de bitince uyuşmazlıkları çıkar, konuş ve `final` sütununu doldur. Kişisel dosyalar değiştirilmez.

   ```bash
   python -m tests.evaluation.assistant_grades final --out <ölçüm klasörü>   # assistant_grades_final.csv
   ```
3. Raporu yeniden yaz. AI çağrılmaz, veritabanı gerekmez.

   ```bash
   python -m tests.evaluation.run_assistant report --out <ölçüm klasörü>
   ```

Hatalı bir hücrede ya da değişmiş bir metinde araç durur ve satırları yazar. NFR-05 ve NFR-13 oranları ancak ilgili bütün puanlar tamamsa hesaplanır; cevap alınamayan soru yanlış sayılır. Rapor iki kişinin uyuşmasını ve Cohen's kappa'yı da gösterir.

**`evidence: true`** için hepsi gerekir: yalnızca Claude Haiku, gerçek gömme modeli, repodaki set, eksiksiz ve tutarlı ölçüm, bilinen commit ve temiz `services/api/app/`, iki kişinin eksiksiz puanı ve çözülmüş uyuşmazlıklar. Ölçümün geçerli olduğunu gösterir, hedeflerin tuttuğunu değil.
