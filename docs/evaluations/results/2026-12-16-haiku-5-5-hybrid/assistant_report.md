# Doküman asistanı ölçümü (NFR-04, NFR-05, NFR-13)

- Kanıt sayılır mı (`evidence`): evet. Ölçümün geçerli olduğunu gösterir, hedeflerin tuttuğunu değil.
- Kod sürümü: `a55588568bd094a1993b69ebdfc0a52e88463e7a`
- Model (cevap sayısı): {'anthropic/claude-haiku-5-5': 52}
- Gömme modeli: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
- Ayarlar: `top_k` 10, `similarity_threshold` 0.35, `qcache_similarity_threshold` 0.9, `qcache_top_k` 3, `qcache_min_page_overlap` 1
- Token: 129611 girdi, 19457 çıktı
- Sorular: 37 kapsam içi, 10 kapsam dışı, 7 benzer
- `HUK213_2025_23.2.pdf`: 120 sayfa, 185 parça, SHA-256 `e6174da2377d8b696900f7b968907b7e9cd66cb77c93f567cc085ac753fbbb6a`
- `Chapter_1_V7.01.pdf`: 78 sayfa, 91 parça, SHA-256 `ec12c99b17929bceda226c942161435e0617a5d6c81720631f9a797e8b27f742`

## NFR-04: süre

Hedef: cevapların en az %95.0 kadarı sınırın içinde. Süre `documents.ask` çağrısınındır: HTTP, oturum kontrolü ve istemci ağı dahil değildir, ölçülen bilgisayar da sunucu değildir.

| Cevap | Sayı | Sınır | Sınır içinde | Medyan | En uzun | Hedef |
|---|---|---|---|---|---|---|
| Yeni (ilk soruş) | 47 | 10 sn | %100.0 | 1.60 sn | 9.51 sn | karşılandı |
| Yeni, yalnızca AI çağrılanlar | 47 | 10 sn | %100.0 | 1.60 sn | 9.51 sn | karşılandı |
| Kayıtlı (ikinci soruş) | 47 | 1 sn | %100.0 | 0.01 sn | 0.02 sn | karşılandı |
| Kayıtlı, benzer sorudan | 2 | 1 sn | %100.0 | 0.05 sn | 0.05 sn | karşılandı |

İlk soruşta başka bir sorunun kayıtlı cevabını alan asıl sorular (yeni sayılmaz): yok.

## NFR-05: cevap kalitesi

Hedef: kapsam içi soruların en az %80.0 kadarında hem cevap hem sayfa doğru.

- Puanlanan soru: 47/47
- Doğru cevap ve doğru sayfa: %89.2: karşılandı
- Kapsam dışı soruda "dokümanda yok": %100.0 (uygulamanın kendi işareti: 10/10)

### Metni bozuk sayfalar

Bu sayfalarda `pypdf` kelimeler arasındaki boşlukları kaybediyor, arama zorlaşabilir.

| Soru | Sayfalar | Doğru |
|---|---|---|
| asst-003 | 5 | ✗ |
| asst-021 | 77 | ✓ |
| asst-023 | 87, 88, 90 | ✗ |

Doğru oranı bu sorularda %33.3, diğer kapsam içi sorularda %94.1.

## NFR-13: benzer soruya verilen kayıtlı cevap

Hedef: yeniden kullanılan cevapların en fazla %5.0 kadarı yeni soruyu karşılamaz.

> **Örneklem küçük:** sette 7 benzer soru var, 22 çift puanlanıyor. 20'den az yeniden kullanımda tek bir yanlış %5'i aşar; hiç yanlış çıkmaması da oranın %5'in altında olduğunu göstermez. Bu sonuçla seçilen eşik geçicidir.

- Uygulamanın eşiği 0.90: 2 yeniden kullanım, 0 yanlış (%0.0): karşılandı
- Hiç yanlış yok; bu örneklemle gerçek oranın %95 güvenle üst sınırı %77.6
- Hedefi tutan ve en çok yeniden kullanım sağlayan eşik: 0.88 (3 yeniden kullanım)

| Eşik | Yeniden kullanım | Yanlış | Oran | Hedef |
|---|---|---|---|---|
| 0.50 * | 22 | 14 | %63.6 | ✗ |
| 0.52 * | 22 | 14 | %63.6 | ✗ |
| 0.54 * | 22 | 14 | %63.6 | ✗ |
| 0.56 * | 22 | 14 | %63.6 | ✗ |
| 0.58 * | 22 | 14 | %63.6 | ✗ |
| 0.60 * | 22 | 14 | %63.6 | ✗ |
| 0.62 * | 22 | 14 | %63.6 | ✗ |
| 0.64 * | 22 | 14 | %63.6 | ✗ |
| 0.66 * | 22 | 14 | %63.6 | ✗ |
| 0.68 * | 22 | 14 | %63.6 | ✗ |
| 0.70 | 22 | 14 | %63.6 | ✗ |
| 0.72 | 21 | 13 | %61.9 | ✗ |
| 0.74 | 18 | 11 | %61.1 | ✗ |
| 0.76 | 16 | 10 | %62.5 | ✗ |
| 0.78 | 14 | 9 | %64.3 | ✗ |
| 0.80 | 13 | 8 | %61.5 | ✗ |
| 0.82 | 9 | 5 | %55.6 | ✗ |
| 0.84 | 5 | 1 | %20.0 | ✗ |
| 0.86 | 3 | 0 | %0.0 | ✓ |
| 0.88 | 3 | 0 | %0.0 | ✓ |
| 0.90 | 2 | 0 | %0.0 | ✓ |
| 0.92 | 2 | 0 | %0.0 | ✓ |
| 0.94 | 2 | 0 | %0.0 | ✓ |
| 0.96 | 1 | 0 | %0.0 | ✓ |
| 0.98 | 0 | 0 | — | — |

\* 0.70 altında iki asıl sorunun eşleşmesi puanlanmaz; bu satırlarda yanlışlar eksik sayılmış olabilir, o yüzden eşik önerilmez.

## Puanlama güvenilirliği

- İki kişinin de puanladığı hücre: 106; uyuşma %95.3; Cohen's kappa 0.84
- Uyuşmayan hücre: 5; kararla çözülen: 5

## Sorular

| id | Tür | Kaynak | Süre | İkinci | Sayfalar | Aday (benzerlik, sayfa kontrolü) |
|---|---|---|---|---|---|---|
| asst-001 | in_scope | new | 9.51 sn | 0.01 sn | 2, 7, 25, 34, 104 | — |
| asst-002 | in_scope | new | 5.23 sn | 0.01 sn | 17, 22, 24 | asst-001 (0.81, ✓) |
| asst-003 | in_scope | new | 5.77 sn | 0.01 sn | 105, 107, 109, 119 | asst-001 (0.41, ✗) |
| asst-004 | in_scope | new | 2.12 sn | 0.01 sn | 7 | asst-001 (0.67, ✓) |
| asst-005 | in_scope | new | 2.66 sn | 0.01 sn | 18 | asst-004 (0.75, ✓) |
| asst-006 | in_scope | new | 5.15 sn | 0.01 sn | 19 | asst-005 (0.82, ✓) |
| asst-007 | in_scope | new | 2.47 sn | 0.01 sn | 20 | asst-004 (0.78, ✓) |
| asst-008 | in_scope | new | 3.79 sn | 0.01 sn | 37, 38 | asst-004 (0.61, ✗) |
| asst-009 | in_scope | new | 1.27 sn | 0.01 sn | 38 | asst-008 (0.84, ✓) |
| asst-010 | in_scope | new | 1.13 sn | 0.01 sn | 41 | asst-008 (0.63, ✓) |
| asst-011 | in_scope | new | 1.23 sn | 0.01 sn | 49 | asst-010 (0.86, ✓) |
| asst-012 | in_scope | new | 1.50 sn | 0.01 sn | 42 | asst-010 (0.81, ✓) |
| asst-013 | in_scope | new | 1.57 sn | 0.01 sn | 43 | asst-011 (0.64, ✗) |
| asst-014 | in_scope | new | 3.49 sn | 0.01 sn | 53, 54 | asst-002 (0.65, ✗) |
| asst-015 | in_scope | new | 6.18 sn | 0.01 sn | 55, 60, 68 | asst-003 (0.36, ✗) |
| asst-016 | in_scope | new | 2.67 sn | 0.01 sn | 69 | asst-015 (0.78, ✓) |
| asst-017 | in_scope | new | 0.93 sn | 0.01 sn | 70 | asst-016 (0.83, ✓) |
| asst-018 | in_scope | new | 2.68 sn | 0.01 sn | 67 | asst-015 (0.69, ✓) |
| asst-019 | in_scope | new | 1.30 sn | 0.01 sn | 83 | asst-014 (0.65, ✓) |
| asst-020 | in_scope | new | 6.72 sn | 0.01 sn | 78, 80, 103, 112 | asst-001 (0.59, ✓) |
| asst-021 | in_scope | new | 1.47 sn | 0.01 sn | 77 | asst-010 (0.72, ✓) |
| asst-022 | in_scope | new | 1.19 sn | 0.01 sn | 91 | asst-013 (0.53, ✗) |
| asst-023 | in_scope | new | 4.05 sn | 0.01 sn | 87 | asst-020 (0.74, ✓) |
| asst-024 | in_scope | new | 1.29 sn | 0.01 sn | 94 | asst-012 (0.60, ✓) |
| asst-025 | out_of_scope | new | 0.69 sn | 0.01 sn | — | asst-018 (0.43, ✓) |
| asst-026 | out_of_scope | new | 0.65 sn | 0.01 sn | — | asst-012 (0.51, ✓) |
| asst-027 | out_of_scope | new | 1.22 sn | 0.01 sn | — | asst-019 (0.67, ✓) |
| asst-028 | out_of_scope | new | 1.01 sn | 0.01 sn | — | asst-012 (0.68, ✓) |
| asst-029 | out_of_scope | new | 1.14 sn | 0.01 sn | — | asst-001 (0.83, ✓) |
| asst-030 | out_of_scope | new | 0.69 sn | 0.01 sn | — | asst-027 (0.53, ✗) |
| asst-031 | paraphrase_of:asst-016 | new | 0.89 sn | — | 69 | asst-016 (0.76, ✓) |
| asst-032 | paraphrase_of:asst-019 | new | 1.61 sn | — | 83 | asst-019 (0.82, ✓) |
| asst-033 | paraphrase_of:asst-008 | new | 1.77 sn | — | 37 | asst-008 (0.80, ✓) |
| asst-034 | paraphrase_of:asst-013 | similar | 0.05 sn | — | 43 | asst-013 (0.94, ✓) |
| asst-035 | in_scope | new | 3.13 sn | 0.01 sn | 45, 46 | — |
| asst-036 | in_scope | new | 1.62 sn | 0.01 sn | 20, 26, 46 | asst-035 (0.73, ✓) |
| asst-037 | in_scope | new | 2.40 sn | 0.01 sn | 46 | asst-036 (0.84, ✓) |
| asst-038 | in_scope | new | 1.39 sn | 0.01 sn | 26 | asst-036 (0.71, ✓) |
| asst-039 | in_scope | new | 2.16 sn | 0.01 sn | 47 | asst-037 (0.34, ✗) |
| asst-040 | in_scope | new | 1.91 sn | 0.01 sn | 49 | asst-039 (0.32, ✓) |
| asst-041 | in_scope | new | 1.57 sn | 0.01 sn | 61 | asst-035 (0.47, ✗) |
| asst-042 | in_scope | new | 1.60 sn | 0.01 sn | 62 | asst-041 (0.38, ✓) |
| asst-043 | in_scope | new | 2.31 sn | 0.01 sn | 31 | asst-038 (0.41, ✗) |
| asst-044 | in_scope | new | 2.57 sn | 0.01 sn | 28 | asst-041 (0.49, ✓) |
| asst-045 | in_scope | new | 1.41 sn | 0.01 sn | 14 | asst-038 (0.61, ✗) |
| asst-046 | in_scope | new | 2.25 sn | 0.01 sn | 14, 16 | asst-045 (0.54, ✓) |
| asst-047 | in_scope | new | 1.62 sn | 0.01 sn | 55 | asst-043 (0.47, ✓) |
| asst-048 | out_of_scope | new | 0.66 sn | 0.01 sn | — | asst-041 (0.37, ✗) |
| asst-049 | out_of_scope | new | 0.70 sn | 0.02 sn | — | asst-043 (0.39, ✓) |
| asst-050 | out_of_scope | new | 0.66 sn | 0.01 sn | — | asst-044 (0.33, ✗) |
| asst-051 | out_of_scope | new | 1.39 sn | 0.01 sn | — | asst-041 (0.54, ✓) |
| asst-052 | paraphrase_of:asst-035 | new | 2.35 sn | — | 45, 46 | asst-035 (0.76, ✓) |
| asst-053 | paraphrase_of:asst-041 | new | 1.78 sn | — | 61 | asst-041 (0.88, ✓) |
| asst-054 | paraphrase_of:asst-044 | similar | 0.04 sn | — | 28 | asst-044 (0.98, ✓) |
