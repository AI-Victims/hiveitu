# ADR-0015: Slayt Asistanında Etiketli AI Açıklaması (ADR-0005'e ek)

- **Durum:** Kabul Edildi (Bağlayıcı)
- **İlgili:** ADR-0005 (yalnızca slayttan yanıt), ADR-0006 (soru önbelleği), ADR-0013 (cevap bildirme ve moderasyon); T-06 slayt asistanı soru komutları (#358); kapsamlı doğruluk ölçümü (#305)
- **Bağlam:**
  - ADR-0005 asistanın yalnızca yüklenen slaytlardan yanıt vermesini ve her iddianın yanına `[Slayt #S]` referansı koymasını zorunlu kılar. Amaç uydurma bilgiyi (hallucination) engellemektir. Bu kural korunmalıdır.
  - Ders slaytları çoğu zaman özettir: madde işaretleri, kısa tanımlar, açıklanmamış kavramlar. Öğrenci slayttaki cümleyi okuyabilir ama anlamak için benzetmeye, örneğe ya da sade bir anlatıma ihtiyaç duyar.
  - Bugün "basitçe açıkla" ya da "örnek ver" gibi istekler soru metninin parçası sayılır. Prompt "yalnızca parçalardan yanıtla" dediği için model bu istekleri görmezden gelebilir ya da "bulunamadı" diyebilir. Öğrenci isteğinin neden karşılanmadığını anlayamaz.
  - Slayt dışı bilgiyi serbestçe karıştırmak ise ADR-0005'in amacını bozar: öğrenci neyin slayttan, neyin modelden geldiğini ayıramaz.
- **Karar:**
  1. **Varsayılan davranış ADR-0005 gibi kalır.** Komutsuz sorularda cevap yalnızca slayttan üretilir, her iddia `[Slayt #S]` referansı taşır, "bulunamadı" kuralı ve benzerlik eşiği aynen geçerlidir.
  2. **Öğrenci `[ai]` komutunu yazdığında** asıl cevabın altına **"AI açıklaması (slaytta yok)"** başlıklı ayrı bir bölüm eklenebilir. Bölüm genel bilgi, uygun örnek ya da benzetme içerebilir.
  3. **Asıl cevap** `[ai]` ile de yalnızca slayta dayanır ve referans taşır. Referans süzme, `page_refs` ve "bulunamadı" kontrolü yalnızca asıl kısımda yapılır.
  4. **AI bölümünün kuralları:**
     - Bölüm etiketlidir. Başlık sabit biçimde sistem tarafından yazılır.
     - Bölüm slayt referansı taşımaz. Modelin yazdığı `[Slayt #S]` ifadelerini kod siler ve bunlar `page_refs`'e girmez. Böylece AI metni slayttan geliyormuş gibi görünemez.
     - Bölüm slayttaki bilgiyle çelişmez.
     - Asıl cevap kapsam dışıysa ("bulunamadı") bölüm yazılmaz.
     - `[ai]` yokken model bölüm başlığı üretirse bölüm atılır ve log'a uyarı düşülür.
  5. **`[basit]` yeni bilgi eklemez.** Yalnızca slayttaki bilgiyi sade dille yeniden anlatır; benzetme ya da yeni örnek eklemez. `[ai]` ile birlikte kullanılırsa AI bölümü de sade dille yazılır.
  6. **`[slayt N]` komutu (ADR-0005 §3'ten sapma):** Soru yoksa öğrenci açıkça bir slayt seçtiği için anlamsal arama ve benzerlik eşiği uygulanmaz; slaytın parçaları doğrudan modele verilir ve model slaytı açıklar ("bulunamadı" kuralı bu görevde uygulanmaz). Soru varsa arama yalnızca o slaytın parçalarında yapılır ve eşik aynen uygulanır.
  7. **ADR-0005'in "bulunamadı" kuralı ve eşik kuralı komutsuz sorularda ve soru içeren `[slayt N]` isteklerinde aynen geçerlidir.** `[ai]` yalnızca açıkça istendiğinde devreye girer. Eşiği geçen parça yoksa LLM yine çağrılmaz.
  8. **`[yeni]` ile üretilen cevaplar saklanmaz ve paylaşılmaz.** Soru önbelleğine (ADR-0006) ve vektör deposuna yazılmaz, yalnızca isteği yapan kullanıcıya döner. Bu cevap bildirilemez (`qa_id` ve `answer_version` boş). Normal cevaplar önbelleğe `[ai]`/`[basit]`/`[slayt N]` imzasıyla yazılır, böylece AI bölümlü bir cevap imzasız bir soruya dönmez.
  9. ADR-0005'in kuralları, bu ADR'nin değiştirdiği yerler dışında değişmez; bu ADR onu genişletir. Slayt dışı içerik yalnızca etiketli bölümde ve yalnızca öğrencinin isteğiyle bulunabilir.
- **Sonuçlar:**
  - **Artılar:**
    - Öğrenci anlamadığı slayt için benzetme ve örnek alabilir; isteği artık görmezden gelinmez.
    - Slayttan gelen bilgi ile modelin bilgisi ekranda ve veride ayrıdır (etiket, referans yok). ADR-0005'in doğrulanabilirlik amacı asıl cevap için korunur.
    - Varsayılan yol değişmediği için mevcut önbellek kayıtları ve komutsuz sorular etkilenmez.
  - **Riskler:**
    - **AI açıklaması yanlış olabilir.** Slayt kaynağı olmadığı için kod tarafından doğrulanamaz. Etiket ve referans yokluğu bu riski öğrenciye gösterir ama ortadan kaldırmaz. Yanlış cevap "Yanlış cevabı bildir" ile bildirilebilir (ADR-0013); `[yeni]` ile üretilen cevaplar saklanmadığı için bildirilemez (Karar 8).
    - **Doğruluk yalnızca insan puanlamasıyla ölçülebilir.** Otomatik bir ölçüt yoktur; bu yüzden ölçüm iki kişilik puanlama gerektirir (aşağıya bakın).
    - **Cevap uzar, token ve süre artar.** `[ai]` cevapları için çıktı sınırı 4096 yerine 8192'dir. Bu aylık AI bütçesini (NFR-12) etkiler. Sınıra takılan cevaplar `ANSWER_TOO_LONG` ile reddedilir ve saklanmaz.
    - **Zaman aşımı token sınırından önce gelebilir.** `app.core.llm`'deki zaman aşımı sağlayıcı başına 30 sn'dir. Prod'da gözlenen hızla (yaklaşık 100 token/sn) bu süre 8192'ye değil yaklaşık 3000 token'a yeter. Bu uzunluğa yaklaşan bir cevap `ANSWER_TOO_LONG` yerine zaman aşımına uğrar; prod'da yedek sağlayıcı olmadığı için (ADR-0004 prod notu) kullanıcı `LLM_UNAVAILABLE` görür. Aynı durum komutsuz cevapların 4096 sınırı için de geçerlidir. **Karar: risk kabul edilir ve izlenir.** #358 doğruluk koşusunda (19 Aralık, yerel) 13 `[ai]` cevabının en uzunu 7,77 sn sürdü; zaman aşımına yaklaşan ya da sınıra takılan cevap olmadı. Prod'da zaman aşımı görülürse `[ai]` sınırı zaman aşımına sığacak bir değere çekilir ya da zaman aşımı ayrı bir issue'da ele alınır (`core/llm.py` hot file).
    - Model başlığı atlayabilir ya da AI içeriğini asıl cevaba karıştırabilir. Bu, doğruluk koşusunda her `[ai]` cevabında başlığın varlığına bakılarak izlenir.
- **Ölçüm:**
  - #358 kabul kriterlerindeki **10 soruluk puanlama**: `[ai]` ile 10 soru iki kişi tarafından puanlanır (asıl cevap slayta sadık mı, AI bölümü doğru ve slaytla çelişmiyor mu, başlık var mı). Cevap süreleri ve sınıra takılan cevap sayısı not edilir.
  - **Kapsamlı ölçüm** #305'te yapılır. Sonuç bu ADR'ye eklenir; sonuç yetersizse karar yeniden gözden geçirilir.
