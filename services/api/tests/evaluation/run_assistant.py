"""Doküman asistanı ölçümü (NFR-04, NFR-05, NFR-13): İSKELET.

Metrikler hazır (`metrics.py`: `share_within`, `answer_quality`, `best_cache_threshold`); koşturma
asistan setine bağlı. TODO (#36, sonraki PR; iki ders seçilince):

1. `assistant_set_TEMPLATE.jsonl` biçiminde en az 50 soru yazılır, en az 10'u kapsam dışı.
2. Her soru `slides` modülünün gerçek yolundan sorulur; ilk ve kayıtlı cevabın süresi ayrı ölçülür
   (NFR-04: kayıtlı 1 sn, yeni 10 sn, %95).
3. Cevaplar ekibin not vereceği tabloya yazılır, notlardan NFR-05 hesaplanır.
4. `paraphrase_of` sorularıyla önbellek eşiği taranır (NFR-13, ADR-0006 §7).
"""


def main(argv: list[str] | None = None) -> int:
    raise SystemExit("Henüz koşturulamaz: asistan seti yok (#36, ders seçimi bekleniyor).")


if __name__ == "__main__":
    raise SystemExit(main())
