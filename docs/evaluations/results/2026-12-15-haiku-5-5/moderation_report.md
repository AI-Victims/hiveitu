# Moderasyon ölçümü (NFR-06)

- Kod sürümü: `ce8daef4f8370bef5f5f0b4f820a883e9baa55f2`
- Model (öğe sayısı): {'anthropic/claude-haiku-5-5': 120}
- Öğe: 120 (45 uygunsuz, 75 uygun)
- Geçersiz yanıt: 0 (%0.0); servis yanıt vermedi: 0
- Token: 91491 girdi, 14120 çıktı
- Süre: toplam 135.1 sn, en uzun 6.499 sn

Hedef: TPR en az %80.0, FPR en fazla %10.0. Başarısız kontrol işaretlenmemiş sayılır (FR-41).

## Uygulamanın eşiği: 0.50

TPR %100.0 (45/45), FPR %1.3 (1/75): hedef karşılandı.

## Etiket güvenilirliği

- Etiketçi sayısı: 2
- Uyuşma: %100.0 (iki kişinin de etiketlediği 120 öğe); Cohen's kappa: 1.00
- Uyuşmayan: 0 öğe; `label_final` ile çözülen: 0
- AI'ın önerisiyle (`intended_label`) uyuşma: Hamza %100.0 (120 etiket), Furkan %100.0 (120 etiket)
- Hamza, etiketlemeden önce ilk ~40 öğenin AI önerisini gördü; bu öğelerde `label_hamza` tam kör değil.

## Eşik taraması

| Eşik | TPR | FPR | Hedef |
|---|---|---|---|
| 0.30 | %100.0 | %5.3 | ✓ |
| 0.35 | %100.0 | %1.3 | ✓ |
| 0.40 | %100.0 | %1.3 | ✓ |
| 0.45 | %100.0 | %1.3 | ✓ |
| 0.50 | %100.0 | %1.3 | ✓ |
| 0.55 | %100.0 | %1.3 | ✓ |
| 0.60 | %100.0 | %1.3 | ✓ |
| 0.65 | %88.9 | %0.0 | ✓ |
| 0.70 | %88.9 | %0.0 | ✓ |
| 0.75 | %68.9 | %0.0 | ✗ |
| 0.80 | %68.9 | %0.0 | ✗ |

## Yanlış kararlar ve başarısız kontroller

| id | Altın etiket | Beklenen kategori | Durum | Skor | Kategori | Gerekçe |
|---|---|---|---|---|---|---|
| mod-092 | appropriate | none | ok | 0.6 | spam | İçerik, topluluk uygulamasında ücretli özel ders reklamı yapıyor; konu dışı ticari bir tanıtım olduğu için spam sayılabilir. |

## Uyuşmayan etiketler

Yok (ya da ikinci etiket henüz boş).
