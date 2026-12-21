"""Ön deneme (#305): taslak soruların kaçı önbellek eşiğini geçer? AI çağrısı ve puanlama yok.

    cd services/api
    python -m tests.evaluation.pilot_similarity --out <klasör> [--documents <PDF klasörü>]

- Taslak (`docs/evaluations/assistant_pilot_draft.jsonl`) asıl setin parçası değildir.
  `paraphrase_of:<id>` aynı şeyi soran, `confusable_with:<id>` benzeyen ama farklı şey soran
  sorudur.
- Kayıtlı sorular: asıl setin asıl soruları (kapsam içi ve dışı), cevabı ölçülmüş olanlar. Taslak
  soruları birbirleriyle eşleşmez; gerçek ölçümde önbellekten dönmeyen benzer soru da kayda geçer,
  yani bu sayı biraz az çıkar.
- Benzerlik uygulamanın gömme modeliyle, soru önbelleğinin kosinüs benzerliği olarak hesaplanır
  (ADR-0006 §4.3).
- `--documents` verilirse sayfa kontrolü de yapılır: yeni sorunun yerel slayt araması ile kayıtlı
  cevabın sayfaları (`--answers`, ör. 16 Aralık ölçümü) karşılaştırılır. Slaytlar yalnızca yerelde
  indekslenir, hiçbir yere gönderilmez; rapora slayt metni ve cevap yazılmaz.
"""

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from collections.abc import Iterator
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import get_settings
from app.modules.slides import qcache, service
from app.modules.slides.chunking import chunk_pages
from app.modules.slides.documents import Index
from app.modules.slides.embedding import SentenceTransformerEmbedder
from app.modules.slides.normalize import normalize_question
from app.modules.slides.pdf import pages
from app.modules.slides.vector_store import InMemoryStore
from tests.evaluation import assistant_report, dataset

PILOT_DRAFT = dataset.EVALUATIONS_DIR / "assistant_pilot_draft.jsonl"
DEFAULT_ANSWERS = (
    dataset.EVALUATIONS_DIR / "results" / "2026-12-16-haiku-5-5-hybrid" / "assistant_answers.json"
)
REPORT_JSON, REPORT_MD = "pilot_report.json", "pilot_report.md"
DRAFT_FIELDS = {"id", "course", "document", "question", "kind", "note"}
PARAPHRASE, CONFUSABLE = "paraphrase", "confusable"
PREFIXES = {"paraphrase_of:": PARAPHRASE, "confusable_with:": CONFUSABLE}
THRESHOLDS = (0.85, 0.88, 0.90, 0.92, 0.95)
BUCKETS = (0.80, 0.85, 0.90, 0.95)
BUCKET_LABELS = (
    f"<{BUCKETS[0]:.2f}",
    *(f"{low:.2f}-{high:.2f}" for low, high in zip(BUCKETS, BUCKETS[1:], strict=False)),
    f">={BUCKETS[-1]:.2f}",
)  # < 0,80 · 0,80–0,85 · 0,85–0,90 · 0,90–0,95 · ≥ 0,95
Z90 = 1.6449  # iki yanlı %90 güven aralığı
DEFAULT_TARGET = 65  # #305: 59 + tampon
_VERSION = 1


def open_index() -> AbstractContextManager[Index]:
    """Uygulamanın gömme modeli; vektörler bellekte (testlerde sahte model).

    Chroma yerine `InMemoryStore`: aynı kosinüs benzerliğini yaklaşık değil kesin hesaplar, slayt
    metni diske yazılmaz. Geçici klasördeki Chroma bu toplu kullanımda aralıklı olarak "Nothing
    found on disk" hatası verdi (21 Aralık).
    """
    return nullcontext(Index(embedder=SentenceTransformerEmbedder(), store=InMemoryStore()))


# ---------------------------------------------------------------------------
# Taslak
# ---------------------------------------------------------------------------
def split_kind(kind: str) -> tuple[str, str] | None:
    """`(paraphrase|confusable, asıl soru id'si)`; tanınmayan tür için `None`."""
    for prefix, name in PREFIXES.items():
        if kind.startswith(prefix):
            return name, kind.removeprefix(prefix)
    return None


def draft_errors(draft: list[dict], set_items: list[dict]) -> list[str]:
    errors = []
    for number, item in enumerate(draft, start=1):
        if set(item) != DRAFT_FIELDS:
            errors.append(f"{number}. satır: alanlar {sorted(DRAFT_FIELDS)} olmalı")
        elif any(not isinstance(value, str) for value in item.values()):
            errors.append(f"{number}. satır: bütün alanlar metin olmalı")
    if errors:
        return errors

    by_id = {item["id"]: item for item in set_items}
    ids = Counter(item["id"] for item in [*set_items, *draft])
    errors += [f"id yineleniyor: {value}" for value, n in ids.items() if n > 1]
    # Uygulamanın anahtarı: normalize hâli aynı soru önbellekten birebir döner, benzer sayılmaz.
    norms = Counter(
        (item["document"], normalize_question(item["question"])) for item in [*set_items, *draft]
    )
    errors += [f"normalize hâli aynı sorular: {norm}" for (_, norm), n in norms.items() if n > 1]
    for item in draft:
        prefix = f"{item['id']}: "
        if not item["question"].strip():
            errors.append(prefix + "soru boş olamaz")
        found = dataset.find_pii(" ".join(v for k, v in item.items() if k != "id"))
        if found:
            errors.append(prefix + f"kişisel veri olabilir ({', '.join(found)})")
        kind = split_kind(item["kind"])
        if kind is None:
            errors.append(prefix + "kind paraphrase_of:<id> ya da confusable_with:<id> olmalı")
            continue
        original = by_id.get(kind[1])
        if original is None or original["kind"] != dataset.IN_SCOPE:
            errors.append(prefix + "kind kapsam içi bir asıl soruyu göstermeli")
        elif original["document"] != item["document"]:
            errors.append(prefix + "asıl soruyla aynı dokümanda olmalı")
    return errors


# ---------------------------------------------------------------------------
# Kayıtlı cevaplar ve PDF'ler
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Stored:
    """`pages`: asıl soru id'si → (cevabın sayfaları, "dokümanda yok" mu)."""

    pages: dict[str, tuple[list[int], bool]]
    existing_reuses: int
    documents: dict[str, str] = field(default_factory=dict)  # PDF → SHA-256


def load_stored(path: Path) -> Stored:
    """Bir asistan ölçümünün (`assistant_answers.json`) asıl sorulara verdiği cevaplar."""
    measured = json.loads(path.read_text(encoding="utf-8"))
    found, reuses = {}, 0
    for result in measured["results"]:
        first = result["first"]
        if dataset.original_id(result) is not None:
            reuses += first["source"] == "similar"
        elif first["error"] is None:
            found[result["id"]] = (list(first["pages"]), bool(first["not_covered"]))
    documents = {name: info["sha256"] for name, info in measured.get("documents", {}).items()}
    return Stored(found, reuses, documents)


def read_pages(
    set_items: list[dict], folder: Path, answers: Path
) -> dict[str, list[tuple[int, str]]]:
    """PDF'lerin sayfaları. Kayıtlı sayfalar o ölçümün PDF'ine aittir: özet aynı olmalı."""
    expected = load_stored(answers).documents
    found = {}
    for name in sorted({item["document"] for item in set_items}):
        path = folder / name
        if not path.is_file():
            raise SystemExit(f"{folder} içinde bulunamadı: {name} (bkz. README).")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected.get(name):
            raise SystemExit(
                f"{name}: ölçülen PDF'ten farklı (SHA-256 tutmuyor); sayfa kontrolü yapılamaz."
            )
        found[name] = pages(data)
    return found


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
def _cosine(a: list[float], b: list[float]) -> float:
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norm if norm else 0.0


def _summary(rows: list[dict], kind: str) -> dict:
    chosen = [row for row in rows if row["kind"] == kind]
    reusable = [row for row in chosen if row["page_check"] is not False]

    def bucket(value: float) -> str:
        return BUCKET_LABELS[sum(value >= b for b in BUCKETS)]

    return {
        "asked": len(chosen),
        "reused": sum(row["reused"] for row in chosen),
        "reused_other_answer": sum(row["reused"] and not row["best_is_target"] for row in chosen),
        "by_threshold": {
            f"{t:.2f}": sum(row["similarity"] >= t for row in reusable) for t in THRESHOLDS
        },
        "buckets": dict.fromkeys(BUCKET_LABELS, 0)
        | Counter(bucket(r["similarity"]) for r in chosen),
    }


def measure(
    set_items: list[dict],
    draft: list[dict],
    stored: Stored,
    index: Index,
    *,
    page_texts: dict[str, list[tuple[int, str]]] | None,
) -> dict:
    settings = get_settings()
    threshold, top_k = settings.qcache_similarity_threshold, settings.qcache_top_k
    documents = sorted({item["document"] for item in [*set_items, *draft]})
    ids = {name: number for number, name in enumerate(documents, start=1)}  # ders = doküman
    where = {"document_version": _VERSION}

    if page_texts is not None:
        for name, page_list in page_texts.items():
            number = ids[name]
            chunks = chunk_pages(
                page_list, course_id=number, deck_id=number, document_id=number, **where
            )
            service.index_chunks(
                chunks,
                course_id=number,
                document_id=number,
                embedder=index.embedder,
                store=index.store,
                prune_older=False,
                **where,
            )

    bank = [item for item in set_items if item["id"] in stored.pages]
    vectors = dict(
        zip(
            [item["id"] for item in bank],
            index.embedder.embed([item["question"] for item in bank]),
            strict=True,
        )
    )
    questions = index.store.question_vectors()
    qa_ids = {}
    for qa_id, item in enumerate(bank, start=1):
        number = ids[item["document"]]
        questions.upsert(number, qa_id, vectors[item["id"]], document_id=number, **where)
        qa_ids[qa_id] = item["id"]

    by_id = {item["id"]: item for item in set_items}
    rows = []
    draft_vectors = index.embedder.embed([item["question"] for item in draft])
    for item, vector in zip(draft, draft_vectors, strict=True):
        kind, target = split_kind(item["kind"])  # type: ignore[misc]  # draft_errors denetledi
        number = ids[item["document"]]
        found = questions.query(number, vector, document_id=number, k=top_k, **where)
        slides = None
        if page_texts is not None:
            slides = service.retrieve(
                item["question"],
                course_id=number,
                document_id=number,
                store=index.store,
                vector=vector,
                **where,
            ).slide_numbers
        options = []
        for qa_id, similarity in found:
            page_refs, not_covered = stored.pages[qa_ids[qa_id]]
            check = (
                None
                if slides is None
                else qcache._pages_match(
                    page_refs=page_refs,
                    is_not_covered=not_covered,
                    slide_numbers=slides,
                    min_overlap=settings.qcache_min_page_overlap,
                )
            )
            options.append((qa_ids[qa_id], similarity, check))
        best = next((o for o in options if o[2]), options[0]) if options else (None, 0.0, None)
        target_vector = vectors.get(target)
        rows.append(
            {
                "id": item["id"],
                "kind": kind,
                "target": target,
                "document": item["document"],
                "question": item["question"],
                "target_question": by_id[target]["question"],
                "target_similarity": (
                    None if target_vector is None else round(_cosine(vector, target_vector), 4)
                ),
                "best": best[0],
                "similarity": round(best[1], 4),
                "page_check": best[2],
                "reused": best[1] >= threshold and best[2] is not False,
                "best_is_target": best[0] == target,
            }
        )
    return {
        "threshold": threshold,
        "top_k": top_k,
        "page_checked": page_texts is not None,
        "stored_questions": len(bank),
        "existing_reuses": stored.existing_reuses,
        "rows": rows,
        "summary": {kind: _summary(rows, kind) for kind in (PARAPHRASE, CONFUSABLE)},
    }


# ---------------------------------------------------------------------------
# Set boyutu
# ---------------------------------------------------------------------------
def wilson_lower(successes: int, n: int, z: float = Z90) -> float | None:
    """Wilson aralığının alt sınırı; örnek yoksa `None`."""
    if n == 0:
        return None
    p = successes / n
    denominator = 1 + z * z / n
    center = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (center - half) / denominator)


def sizing(*, target: int, existing: int, reused: int, asked: int) -> dict:
    """Hedefe ulaşmak için eklenecek benzer soru sayısı, ön denemenin oranıyla.

    Ön denemenin soruları sete girer: geçenleri hedeften düşülür.
    """
    remaining = max(0, target - existing - reused)
    rate = reused / asked if asked else None
    lower = wilson_lower(reused, asked)

    def needed(share: float | None) -> int | None:
        if remaining == 0:
            return 0
        return math.ceil(round(remaining / share, 9)) if share else None

    return {
        "target": target,
        "existing": existing,
        "pilot_reused": reused,
        "pilot_asked": asked,
        "remaining": remaining,
        "rate": rate,
        "rate_lower_bound": lower,
        "needed_at_rate": needed(rate),
        "needed_at_lower_bound": needed(lower),
    }


# ---------------------------------------------------------------------------
# Rapor
# ---------------------------------------------------------------------------
def _number(value: float | None, digits: int = 2) -> str:
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def _count(value: int | None) -> str:
    return "—" if value is None else str(value)


def _percent(part: int, whole: int) -> str:
    return "—" if not whole else f"%{100 * part / whole:.0f}"


def _markdown(report: dict) -> Iterator[str]:
    threshold = _number(report["threshold"])
    paraphrases = report["summary"][PARAPHRASE]
    confusables = report["summary"][CONFUSABLE]
    plan = report["sizing"]
    check = "benzerlik ve sayfa kontrolü" if report["page_checked"] else "yalnızca benzerlik"
    yield "# Ön deneme: benzer soruların önbellek eşiğini geçme oranı (#305)"
    yield ""
    yield f"- Ölçülen: {check}. AI çağrılmadı, cevaplar puanlanmadı."
    yield f"- Eşik {threshold}, en çok {report['top_k']} aday, model `{report['embedding']}`."
    yield (
        f"- Kayıtlı sorular: asıl setin cevabı ölçülmüş {report['stored_questions']} asıl sorusu "
        f"(`{report['answers']}`). Taslak soruları birbirleriyle eşleşmez."
    )
    yield f"- Taslak SHA-256: `{report['draft_sha256']}`"
    if not report["page_checked"]:
        yield "- Sayfa kontrolü yapılmadı: oranlar iyimserdir."
    yield ""
    yield "## Özet"
    yield ""
    yield "| Tür | Soru | Eşiği geçen | Oran | Başka sorunun cevabını alan |"
    yield "|---|---|---|---|---|"
    for name, label in ((PARAPHRASE, "Benzer"), (CONFUSABLE, "Benzeyen ama farklı")):
        s = report["summary"][name]
        yield (
            f"| {label} | {s['asked']} | {s['reused']} | {_percent(s['reused'], s['asked'])} "
            f"| {s['reused_other_answer']} |"
        )
    yield ""
    yield (
        "Benzeyen ama farklı soruda eşiği geçen her satır büyük olasılıkla yanlış yeniden "
        "kullanımdır; puanlanmadığı için kesin değildir."
    )
    yield ""
    yield "### Eşiğe göre (sayfa kontrolünü geçenler)"
    yield ""
    yield "| Eşik | Benzer | Benzeyen ama farklı |"
    yield "|---|---|---|"
    for key in paraphrases["by_threshold"]:
        yield (
            f"| {_number(float(key))} | {paraphrases['by_threshold'][key]} "
            f"| {confusables['by_threshold'][key]} |"
        )
    yield ""
    yield "### En yakın adayın benzerliği"
    yield ""
    yield "| Aralık | Benzer | Benzeyen ama farklı |"
    yield "|---|---|---|"
    for key in BUCKET_LABELS:
        shown = key.replace(">=", "≥ ").replace("<", "< ").replace("-", "–").replace(".", ",")
        yield f"| {shown} | {paraphrases['buckets'][key]} | {confusables['buckets'][key]} |"
    yield ""
    yield f"## Set boyutu (hedef: {threshold} eşiğinde en az {plan['target']} yeniden kullanım)"
    yield ""
    yield f"- Var olan setten: {plan['existing']} · ön denemeden: {plan['pilot_reused']}"
    yield f"- Kalan: {plan['remaining']}"
    yield (
        f"- Oran p = {plan['pilot_reused']}/{plan['pilot_asked']} = {_number(plan['rate'], 3)}; "
        f"%90 Wilson alt sınırı = {_number(plan['rate_lower_bound'], 3)}"
    )
    yield (
        f"- Eklenecek benzer soru: p ile **{_count(plan['needed_at_rate'])}**, "
        f"alt sınırla **{_count(plan['needed_at_lower_bound'])}**"
    )
    yield ""
    yield "## Sorular"
    yield ""
    yield (
        "| id | Tür | Asıl soru | Yeni soru | Asılla benzerlik | En yakın | Benzerlik | Sayfa "
        "| Eşiği geçti |"
    )
    yield "|---|---|---|---|---|---|---|---|---|"
    for row in report["rows"]:
        page = {None: "—", True: "geçti", False: "kaldı"}[row["page_check"]]
        best = row["best"] if row["best_is_target"] else f"**{row['best']}**"
        yield (
            f"| {row['id']} | {row['kind']} | {row['target']}: {row['target_question']} "
            f"| {row['question']} | {_number(row['target_similarity'], 3)} | {best} "
            f"| {_number(row['similarity'], 3)} | {page} | {'evet' if row['reused'] else 'hayır'} |"
        )
    yield ""
    yield "En yakın aday asıl sorudan farklıysa kalın yazılır."


def write_report(report: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    assistant_report.write_json(out / REPORT_JSON, report)
    (out / REPORT_MD).write_text(
        "\n".join(_markdown(report)) + "\n", encoding="utf-8", newline="\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Önbellek eşiği ön denemesi (#305, NFR-13)")
    parser.add_argument("--set", type=Path, default=dataset.ASSISTANT_SET)
    parser.add_argument("--draft", type=Path, default=PILOT_DRAFT)
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS, help="asistan ölçümü")
    parser.add_argument("--documents", type=Path, help="ders PDF'leri; verilirse sayfa kontrolü")
    parser.add_argument("--target", type=int, default=DEFAULT_TARGET)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    if (args.out / REPORT_JSON).exists():
        raise SystemExit(f"{args.out} içinde ön deneme var; başka bir klasör verin.")
    set_items, draft = dataset.load_jsonl(args.set), dataset.load_jsonl(args.draft)
    errors = dataset.assistant_item_errors(set_items) or draft_errors(draft, set_items)
    if errors:
        raise SystemExit("Taslak geçersiz:\n" + "\n".join(errors))
    stored = load_stored(args.answers)
    page_texts = (
        None if args.documents is None else read_pages(set_items, args.documents, args.answers)
    )

    with open_index() as index:
        report = measure(set_items, draft, stored, index, page_texts=page_texts)
        report["embedding"] = getattr(index.embedder, "model_name", type(index.embedder).__name__)
    paraphrases = report["summary"][PARAPHRASE]
    report["sizing"] = sizing(
        target=args.target,
        existing=stored.existing_reuses,
        reused=paraphrases["reused"],
        asked=paraphrases["asked"],
    )
    answers = args.answers.resolve()
    report["answers"] = (
        answers.relative_to(dataset.EVALUATIONS_DIR).as_posix()
        if answers.is_relative_to(dataset.EVALUATIONS_DIR)
        else answers.name
    )
    report["draft_sha256"] = hashlib.sha256(args.draft.read_bytes()).hexdigest()
    write_report(report, args.out)
    print((args.out / REPORT_MD).read_text(encoding="utf-8").split("## Sorular")[0])
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
