# AI değerlendirme setleri (WBS-6.5, #36)

Moderasyon, dilekçe taslağı ve doküman asistanının yanıt kalitesini ölçen setler, rubrik ve araçlar. Kod: [`services/api/tests/evaluation/`](../../services/api/tests/evaluation/).

**Durum:** Gerçek modelle ölçüm henüz yapılmadı. Moderasyon setinde Hamza'nın ve Furkan'ın etiketleri tamam (120'şer), uyuşmazlık yok. Asistan seti ders seçimi bekliyor.

## Hedefler

| Gereksinim | Hedef | Set |
|---|---|---|
| NFR-06 | En az 100 içerik, en az 30'u uygunsuz; uygunsuzların en az %80'i, uygunların en fazla %10'u işaretlenir | `moderation_set.jsonl` |
| NFR-04 | Soruların %95'inde kayıtlı cevap 1 sn, yeni cevap 10 sn içinde döner | asistan seti |
| NFR-05 | Soruların en az %80'i doğru cevap **ve** doğru sayfayla cevaplanır; kapsam dışı soruların "dokümanda yok" oranı ayrıca raporlanır | asistan seti |
| NFR-13 | Benzer soruya verilen kayıtlı cevapların en fazla %5'i yeni soruyu karşılamaz (önbellek eşiği, ADR-0006 §7, başlangıç 0.90) | asistan seti |
| — | Dilekçe taslağı için sayısal hedef yok, rubrik puanlanır | `petition_inputs.jsonl` |

**Gemini = ön ölçüm, Claude Haiku = son ölçüm** (ADR-0004). Yalnızca Haiku ile, eksiksiz, iki kişinin etiketleriyle ve commit'i belli uygulama koduyla yapılan ölçüm NFR-06 kanıtıdır (`evidence: true`); araç diğer koşuların raporunu başında işaretler.

## Gizlilik

Bütün içerik **uydurmadır**: gerçek gönderi, isim, e-posta, telefon ya da numara yoktur. Ücretsiz Gemini katmanına gönderilen veri sağlayıcı tarafından kullanılabildiği için bu katman yalnızca böyle bir setle kullanılır; gerçek öğrenci içeriği sete eklenmez. Bağlantılar ayrılmış `.example` alan adını kullanır, `XYZ` ders kodları gerçek değildir. CI basit bir kişisel veri taraması yapar; bu, gözle kontrolün yerini tutmaz.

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

`petition_inputs.jsonl`: `id`, `type` (`quota_increase` / `new_section` / `unoffered_course`), `course_code`, `course_name`, `reason`, `note` (neye dikkat edileceği). 11 girdi, 2'si prompt injection denemesi. Puanlama: [`petition_rubric.md`](petition_rubric.md). Taslakları üreten betik, dilekçe ucu (#209) `main`'e girince eklenecek.

## Doküman asistanı

`assistant_set_TEMPLATE.jsonl` yalnızca biçimi gösterir. İki ders seçilince en az 50 soru (en az 10'u kapsam dışı) `assistant_set.jsonl`'e yazılacak; `run_assistant.py` şimdilik iskelettir, metrikleri hazırdır.

| Alan | Anlamı |
|---|---|
| `id` | `asst-001` … |
| `course`, `document` | Ders ve sorunun sorulduğu doküman (cevap yalnızca bu dokümandan gelir, ADR-0006) |
| `question` | Soru |
| `kind` | `in_scope`; `out_of_scope` (dokümanda yok); `paraphrase_of:<id>` (o sorunun başka sözcüklerle sorulmuşu, NFR-13) |
| `expected_answer` | Beklenen cevap; kapsam dışında boş |
| `expected_pages` | Cevabın sayfa/slayt numaraları, ör. `[14, 15]`; kapsam dışında `[]` |
