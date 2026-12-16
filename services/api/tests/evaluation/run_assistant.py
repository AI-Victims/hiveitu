"""Doküman asistanını uygulamanın gerçek yolundan ölçer (NFR-04, NFR-05, NFR-13; ADR-0006).

    cd services/api
    python -m tests.evaluation.run_assistant measure --documents <PDF klasörü> --out <klasör>
    python -m tests.evaluation.assistant_grades final --out <klasör>   # iki kişi puanladıktan sonra
    python -m tests.evaluation.run_assistant report --out <klasör>     # AI yeniden çağrılmaz

- Doküman `documents.add_document` ile yüklenir, soru `documents.ask` ile sorulur; ikisi de HTTP
  uçlarının çağırdığı fonksiyonlardır. Süreye HTTP katmanı ve oturum kontrolü girmez.
- Veritabanı `DATABASE_URL`'dir ve adı `_eval_test` ile bitmelidir: baştan kurulur, sonunda silinir.
- Slaytlar telifli gerçek ders materyalidir, bu yüzden Gemini'ye hiçbir yoldan gönderilmez.
"""

import argparse
import hashlib
import logging
import re
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.llm import (
    DEFAULT_MAX_TOKENS,
    LLMProvider,
    LLMResult,
    LLMService,
    get_llm_service,
)
from app.core.logging import _HANDLER_NAME, APP_LOGGER
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.slides import documents, qcache, service
from app.modules.slides.documents import Index, UploadedPdf
from app.modules.slides.embedding import SentenceTransformerEmbedder
from app.modules.slides.models import DocumentQA
from app.modules.slides.pdf import pages
from app.modules.slides.service import AnswerResult
from app.modules.slides.vector_store import ChromaStore
from app.modules.users.public import Role, create_user, set_user_roles
from tests.evaluation import assistant_grades, assistant_report, dataset
from tests.evaluation.run_moderation import code_version

API_DIR = Path(__file__).resolve().parents[2]
Sessions = Callable[[], AbstractContextManager[Session]]

NEW, SIMILAR = "new", "similar"  # üçüncü kaynak: "exact"

_DATABASE_NAME = re.compile(r"[A-Za-z0-9]\w*_eval_test", re.ASCII)
_TERM = "2026-2027-guz"


# ---------------------------------------------------------------------------
# Sağlayıcı
# ---------------------------------------------------------------------------
class MeteredLLM:
    """Tek sağlayıcı, yedeksiz. Çağrıları sayar: `ask` saklanan cevabı dönerken kullanımı vermez."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider
        self.calls = 0
        self.models: Counter[str] = Counter()
        self.input_tokens = self.output_tokens = 0

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS
    ) -> LLMResult:
        self.calls += 1
        # Uygulamanın sınırı (`slides.service.MAX_ANSWER_TOKENS`) sağlayıcıya aynen gider (#247).
        result = LLMService(self.provider).complete(prompt, system=system, max_tokens=max_tokens)
        self.models[f"{result.provider}/{result.model}"] += 1
        self.input_tokens += result.input_tokens
        self.output_tokens += result.output_tokens
        return result


def build_llm(settings: Settings) -> MeteredLLM:
    """Uygulamanın birincil sağlayıcısı. Yedek (Claude → Gemini) bilerek bırakılır."""
    if settings.llm_primary_provider not in ("anthropic", "fake"):
        raise SystemExit(
            f"LLM_PRIMARY_PROVIDER={settings.llm_primary_provider} ile çalışmaz. Set gerçek ders "
            "slaytları içerir; ücretsiz Gemini katmanına gönderilen veri sağlayıcı tarafından "
            "kullanılabilir. `anthropic` ya da `fake` verin."
        )
    if settings.llm_primary_provider == "anthropic" and not settings.anthropic_api_key:
        raise SystemExit("ANTHROPIC_API_KEY boş.")
    return MeteredLLM(get_llm_service(settings).primary)


# ---------------------------------------------------------------------------
# Veritabanı ve indeks
# ---------------------------------------------------------------------------
def _upgrade_schema() -> None:
    from alembic import command
    from alembic.config import Config

    # `alembic.ini` yüklenmez: içindeki `fileConfig` uygulamanın logger'larını kapatır.
    config = Config()
    config.set_main_option("script_location", str(API_DIR / "alembic"))
    command.upgrade(config, "head")  # `alembic/env.py` de aynı `DATABASE_URL`'i okur


@contextmanager
def eval_database() -> Iterator[Sessions]:
    """Yalnızca bu ölçümün DB'si: sıfırdan kurulur, `ask` gerçekten commit eder, sonunda silinir."""
    url = make_url(get_settings().database_url)
    name = url.database or ""
    if not _DATABASE_NAME.fullmatch(name):
        raise SystemExit(
            f"Ölçüm, veritabanını silip yeniden kurar; adı '_eval_test' ile bitmeli (şu an: "
            f"'{name}'). DATABASE_URL'i örneğin hiveitu_eval_test yapın. Hiçbir şeye dokunulmadı."
        )
    server = create_engine(url.set(database=""), isolation_level="AUTOCOMMIT")

    def execute(*statements: str) -> None:
        with server.connect() as connection:
            for statement in statements:
                connection.execute(text(f"{statement} `{name}`"))

    execute("DROP DATABASE IF EXISTS", "CREATE DATABASE")
    try:
        _upgrade_schema()
        engine = create_engine(url, pool_pre_ping=True, pool_recycle=280)  # `app.db.session` gibi
        try:
            yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        finally:
            engine.dispose()
    finally:
        execute("DROP DATABASE IF EXISTS")
        server.dispose()


@contextmanager
def open_index() -> Iterator[Index]:
    """Gerçek gömme modeli ve geçici klasörde Chroma."""
    # Silme hatası ölçümü düşürmez, ama klasörde slayt metni olduğu için bildirilir.
    with tempfile.TemporaryDirectory(prefix="hiveitu-eval-", ignore_cleanup_errors=True) as path:
        store = ChromaStore(path)
        try:
            yield Index(embedder=SentenceTransformerEmbedder(), store=store)
        finally:
            store.client().close()  # kapanmazsa Windows açık dosyaları sildirmez
    if Path(path).exists():
        print(f"UYARI: slayt metni içeren geçici klasör silinemedi, elle silin: {path}")


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
class _CacheHits(logging.Handler):
    """Uygulamanın `qcache hit` kayıtları: cevabın önbellekten geldiğinin doğrudan kanıtı.

    `qa_id` yetmez: önbellek çalışmasa da yeniden üretilen cevap aynı satırın kimliğiyle döner.
    """

    _PATTERN = re.compile(r"qcache hit kind=(exact|similar) qa_id=(\d+)")

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.found: list[tuple[str, int]] = []

    def emit(self, record: logging.LogRecord) -> None:
        match = self._PATTERN.match(record.getMessage())
        if match:
            self.found.append((match[1], int(match[2])))

    @contextmanager
    def listening(self) -> Iterator[None]:
        logger = documents.logger
        level, disabled = logger.level, logger.disabled
        logger.setLevel(logging.INFO)
        logger.disabled = False
        logger.addHandler(self)
        try:
            yield
        finally:
            logger.removeHandler(self)
            logger.setLevel(level)
            logger.disabled = disabled


@contextmanager
def showing_app_problems() -> Iterator[None]:
    """Uygulamanın WARNING ve ERROR kayıtları traceback ile stderr'e yazılır (#261).

    `_CacheHits` bir handler taktığı için Python'un `lastResort` handler'ı devreye girmez ve bu
    satırlar kaybolurdu. `create_app`'in handler'ı varsa ölçüm süresince çıkarılır: aynı satır iki
    kez, INFO satırları da hiç yazılmasın.
    """
    logger = logging.getLogger(APP_LOGGER)
    handlers = logger.handlers[:]
    for own in [h for h in handlers if h.name == _HANDLER_NAME]:
        logger.removeHandler(own)
    handler = logging.StreamHandler()  # stderr
    handler.setLevel(logging.WARNING)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    try:
        yield
    finally:
        logger.handlers[:] = handlers


def _record(
    source: str | None,
    seconds: float,
    calls: int,
    *,
    answer: AnswerResult | None = None,
    error: str | None = None,
) -> dict:
    return {
        "source": source,
        "seconds": round(seconds, 4),
        "answer": answer.answer_text if answer else None,
        "pages": answer.page_refs if answer else [],
        "not_covered": answer.is_not_covered if answer else False,
        "llm_calls": calls,
        "error": error,
    }


class Runner:
    """Soruları sorar. `asked`: saklanan cevabın `qa_id`'si → o cevabı ürettiren sorunun id'si."""

    def __init__(self, sessions: Sessions, index: Index, llm: MeteredLLM, user_id: int) -> None:
        self.sessions, self.index, self.llm, self.user_id = sessions, index, llm, user_id
        self.asked: dict[int, str] = {}
        self.inconsistent: set[str] = set()

    def ask(self, item: dict, document_id: int) -> tuple[dict, int | None]:
        hits, calls = _CacheHits(), self.llm.calls
        answer, error = None, None
        with hits.listening(), self.sessions() as db:
            start = time.perf_counter()
            try:
                answer = documents.ask(
                    db,
                    self.user_id,
                    document_id,
                    item["question"],
                    embedder=self.index.embedder,
                    store=self.index.store,
                    llm=self.llm,
                )
            except AppError as exc:
                error = exc.code
            seconds = time.perf_counter() - start
        calls = self.llm.calls - calls
        if answer is None:
            return _record(None, seconds, calls, error=error), None
        source = hits.found[0][0] if hits.found else NEW
        if source != NEW and (calls or hits.found[0][1] != answer.qa_id):
            self.inconsistent.add(item["id"])
        if source == NEW and answer.qa_id is not None:
            self.asked.setdefault(answer.qa_id, item["id"])
        return _record(source, seconds, calls, answer=answer), answer.qa_id

    def candidate(
        self, item: dict, course_id: int, document_id: int, first: dict, qa_id: int
    ) -> dict | None:
        """Sayfa kontrolünü geçen en benzer kayıtlı soru, önbellek eşiğinden bağımsız.

        `ask` eşiğin altındaki benzerliği bildirmez; eşik taraması için sorudan sonra ve süre
        dışında yeniden aranır. Yeni cevap da artık depodadır, o yüzden atlanır. Hiçbiri geçmezse
        en benzeri `page_check=False` ile döner. Sayfa kuralı `qcache`'in kendi fonksiyonudur.
        """
        settings = get_settings()
        store, where = self.index.store, {"document_id": document_id, "document_version": 1}
        (vector,) = self.index.embedder.embed([item["question"]])
        own = qa_id if first["source"] == NEW else None
        found = store.question_vectors().query(
            course_id, vector, k=settings.qcache_top_k + 1, **where
        )
        found = sorted((c for c in found if c[0] != own), key=lambda c: c[1], reverse=True)
        found = found[: settings.qcache_top_k]
        if not found:
            return None
        retrieval = service.retrieve(
            item["question"], course_id=course_id, store=store, vector=vector, **where
        )
        options = []
        with self.sessions() as db:
            for found_id, similarity in found:
                row = db.get(DocumentQA, found_id)
                options.append(
                    {
                        "id": self.asked[found_id],
                        "qa_id": found_id,
                        "similarity": similarity,
                        "page_check": qcache._pages_match(
                            page_refs=list(row.page_refs),
                            is_not_covered=row.is_not_covered,
                            slide_numbers=retrieval.slide_numbers,
                            min_overlap=settings.qcache_min_page_overlap,
                        ),
                        "question": row.question_text,
                        "answer": row.answer_text,
                        "pages": list(row.page_refs),
                        "not_covered": row.is_not_covered,
                    }
                )
        best = next((option for option in options if option["page_check"]), options[0])
        # Bu arama uygulamanın kararını açıklamalı; yoksa eşik taramasına güvenilmez.
        reusable = best["page_check"] and (
            best["similarity"] >= settings.qcache_similarity_threshold
        )
        expected = best["qa_id"] if reusable else None
        if expected != (qa_id if first["source"] == SIMILAR else None):
            self.inconsistent.add(item["id"])
        return best


def _pair(item: dict, candidate: dict, *, paraphrase: bool) -> dict:
    return {
        "id": f"{item['id']}~{candidate['id']}",
        "question": item["question"],
        "stored_question": candidate["question"],
        "answer": candidate["answer"],
        "pages": candidate["pages"],
        "similarity": candidate["similarity"],
        "paraphrase": paraphrase,
    }


def _worth_grading(candidate: dict | None, *, paraphrase: bool) -> bool:
    """Her benzer soru; asıl sorularda yalnızca yakın ve dokümandan cevaplanmış adaylar.

    "Dokümanda yok" adayını yeniden kullanmak yeni cevapla aynı metni verir; asıl sorularda
    sayılsaydı yanlış oranını olduğundan düşük gösterirdi.
    """
    if candidate is None or not candidate["page_check"]:
        return False
    near = candidate["similarity"] >= assistant_report.MIN_PAIR_SIMILARITY
    return paraphrase or (near and not candidate["not_covered"])


def _upload(
    sessions: Sessions, items: list[dict], pdfs: dict[str, bytes], index: Index
) -> tuple[int, dict[str, tuple[int, int]], dict[str, dict]]:
    """Yönetici hesabı, uydurma ders kodları ve dokümanlar.

    Döner: kullanıcı id'si, `{doküman: (course_id, document_id)}` ve rapora giden bilgiler.
    """
    titles = {item["document"]: item["course"] for item in items}
    codes = {name: f"EVL {number}" for number, name in enumerate(titles, start=101)}
    rows = [f"{code},Değerlendirme,{code[-3:]},Yok" for code in codes.values()]
    csv_text = "\r\n".join(["course_code,course_name,crn,instructor", *rows]) + "\r\n"
    ids, info = {}, {}
    with sessions() as db:
        import_course_csv(db, term_code=_TERM, term_name="Değerlendirme", data=csv_text.encode())
        set_current_term(db, _TERM)
        user_id = create_user(
            db, email="eval@hiveitu.example", full_name="Değerlendirme", password_hash="x"
        ).id
        set_user_roles(db, user_id, [Role.ADMIN])
        for name, code in codes.items():
            course_id = db.scalars(select(Course.id).where(Course.code == code)).one()
            document = documents.add_document(
                db,
                user_id,
                course_id,
                title=titles[name],
                upload=UploadedPdf(filename=name, data=pdfs[name]),
                share_consent=True,
                index=index,
            )
            ids[name] = course_id, document.id
            info[name] = {
                "sha256": hashlib.sha256(pdfs[name]).hexdigest(),
                "pages": document.page_count,
                "chunks": document.chunk_count,
            }
    return user_id, ids, info


def measure(
    items: list[dict], pdfs: dict[str, bytes], sessions: Sessions, index: Index, llm: MeteredLLM
) -> dict:
    user_id, ids, info = _upload(sessions, items, pdfs, index)
    runner = Runner(sessions, index, llm, user_id)
    originals = [item for item in items if dataset.original_id(item) is None]
    paraphrases = [item for item in items if dataset.original_id(item) is not None]
    results: dict[str, dict] = {}
    pairs: list[dict] = []

    def ask_first(item: dict, *, paraphrase: bool) -> None:
        course_id, document_id = ids[item["document"]]
        record, qa_id = runner.ask(item, document_id)
        candidate = (
            None if qa_id is None else runner.candidate(item, course_id, document_id, record, qa_id)
        )
        if _worth_grading(candidate, paraphrase=paraphrase):
            pairs.append(_pair(item, candidate, paraphrase=paraphrase))
        shown = candidate and {key: candidate[key] for key in ("id", "similarity", "page_check")}
        kept = ("id", "kind", "document", "question", "expected_answer", "expected_pages")
        results[item["id"]] = {key: item[key] for key in kept} | {
            "lost_spaces": dataset.has_lost_spaces(item),
            "first": record,
            "second": None,
            "candidate": shown,
        }
        print(f"{len(results)}/{len(items)} {item['id']} {record['source'] or record['error']}")

    for item in originals:
        ask_first(item, paraphrase=False)
    for item in originals:
        result = results[item["id"]]
        if result["first"]["error"] is None:
            result["second"], _ = runner.ask(item, ids[item["document"]][1])
    for item in paraphrases:
        ask_first(item, paraphrase=True)

    settings = get_settings()
    real = isinstance(index.embedder, SentenceTransformerEmbedder)
    return {
        "models": dict(llm.models),
        "embedding": {
            "model": index.embedder.model_name if real else type(index.embedder).__name__,
            "real": real,
        },
        "settings": {
            "top_k": service.TOP_K,
            "similarity_threshold": service.SIMILARITY_THRESHOLD,
            "qcache_similarity_threshold": settings.qcache_similarity_threshold,
            "qcache_top_k": settings.qcache_top_k,
            "qcache_min_page_overlap": settings.qcache_min_page_overlap,
        },
        "set_sha256": assistant_report.set_fingerprint(items),
        "documents": info,
        "input_tokens": llm.input_tokens,
        "output_tokens": llm.output_tokens,
        "inconsistent": sorted(runner.inconsistent),
        "results": [results[item["id"]] for item in items],
        "pairs": pairs,
    }


def _read_pdfs(items: list[dict], folder: Path) -> dict[str, bytes]:
    """Eksik ya da başka sürüm PDF, DB kurulmadan ve AI çağrılmadan anlaşılsın."""
    last_page: dict[str, int] = {}
    for item in items:
        name = item["document"]
        last_page[name] = max(last_page.get(name, 0), *item["expected_pages"], 0)
    missing = [name for name in last_page if not (folder / name).is_file()]
    if missing:
        raise SystemExit(f"{folder} içinde bulunamadı: {', '.join(missing)} (bkz. README).")
    found = {name: (folder / name).read_bytes() for name in last_page}
    for name, last in last_page.items():
        count = len(pages(found[name]))
        if count < last:
            raise SystemExit(f"{name}: {count} sayfa var, sette {last}. sayfa geçiyor.")
    return found


def _measure_command(args: argparse.Namespace) -> int:
    llm = build_llm(get_settings())
    # Ücretli bir ölçümün ya da dolu puanların üzerine yazılmasın.
    if any(args.out.glob("assistant_*")):
        raise SystemExit(f"{args.out} içinde ölçüm var; başka bir klasör verin.")
    items = dataset.load_jsonl(args.set)
    errors = dataset.assistant_item_errors(items) if items else ["boş"]
    if errors:
        raise SystemExit("Set geçersiz:\n" + "\n".join(errors))
    pdfs = _read_pdfs(items, args.documents)
    code = code_version()  # çağrılardan önce: ölçüm sürerken yapılan commit'i göstermesin

    with showing_app_problems(), eval_database() as sessions, open_index() as index:
        measured = {"code": asdict(code)} | measure(items, pdfs, sessions, index, llm)
        # Burada yazılır: DB temizliği başarısız olsa da ücretli cevaplar kaybolmasın.
        args.out.mkdir(parents=True, exist_ok=True)
        assistant_report.write_json(args.out / assistant_grades.ANSWERS_FILE, measured)
    assistant_grades.write_sheets(measured, args.out)
    assistant_report.write_report(measured, args.out)
    return 1 if any(assistant_report.failed(r) for r in measured["results"]) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Doküman asistanı ölçümü (NFR-04, NFR-05, NFR-13)")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("measure", help="soruları sorar, puanlama dosyalarını yazar")
    run.add_argument("--documents", type=Path, required=True, help="ders PDF'lerinin klasörü")
    run.add_argument("--set", type=Path, default=dataset.ASSISTANT_SET)
    report = commands.add_parser("report", help="puanlarla raporu yeniden yazar, AI çağırmaz")
    for command in (run, report):
        command.add_argument("--out", type=Path, required=True, help="ölçümün klasörü")
    args = parser.parse_args(argv)
    if args.command == "measure":
        return _measure_command(args)
    assistant_report.write_report(assistant_grades.load_answers(args.out), args.out)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
