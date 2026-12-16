"""Yeni başlık, yorum ve ilanların AI kontrolü (FR-41; ADR-0013 §2–§4).

İçerik önce yayımlanır: sahibi modül aynı transaction'da `register_check`'i, commit'ten sonra da
arka planda `check_and_flag_content`'i çağırır. Kontrol başarısız olursa içerik yayında kalır ve
`unchecked` olur (NFR-09); `retry_checks_once` onu ve görevi kaybolan `pending` öğeyi sonra
yeniden dener.

Kilitler (ADR-0014 §3): AI çağrısı sırasında kilit ya da bağlantı tutulmaz. İşaretleme,
içeriğinkinden ayrı bir transaction'dadır ve başlık/yorum satırını kilitlemez; kaldırma önce öğe
satırını, sonra içeriği kilitlediği için ters sıra deadlock olurdu.

Düzenlenen içerik (#23, ilanlar) yeniden kontrol edilir: sahibi modül önce `lock_check` ile kontrol
satırını, sonra içeriği kilitler ve metin değiştiyse `recheck_content`'i çağırır. Sıra her yerde
kontrol satırı → kuyruk satırı → içeriktir.
"""

import logging
import re
import traceback
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy import insert, or_, select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.core.config import get_settings
from app.core.llm import LLMResult, LLMSlots, LLMUnavailableError, get_llm_service
from app.db.session import get_sessionmaker
from app.modules.ai_usage.public import budget_exhausted, record_usage

from .models import (
    NO_VERSION,
    REASON_MAX,
    CheckCategory,
    CheckStatus,
    ItemState,
    ItemType,
    ModerationCheck,
    ModerationItem,
)

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent / "prompts" / "v1_check.md"
# Kullanıcı metni prompt'taki sınır etiketini kapatıp açamasın; `>` olmadan yazılanı da kapsar.
_DELIMITER_TAG = re.compile(r"<\s*/?\s*icerik\b[^<>]*>?", re.IGNORECASE)

# Yanıtın tamamını saran tek kod bloğu (```json … ``` ya da ``` … ```).
_CODE_FENCE = re.compile(r"\s*```(?:json)?[ \t]*\r?\n(.*)\n[ \t]*```\s*", re.DOTALL)

# Aynı anda çalışan kontrol sayısı. Senkron arka plan görevleri senkron uçlarla aynı anyio havuzunu
# (40 iş parçacığı) paylaşır ve bir kontrol en kötü durumda ~60 sn sürer: sınır olmasa yavaş bir AI
# bütün API'yi bekletirdi (NFR-09). Fazlası `pending` kalır; `retry_checks_once` onu sonra alır.
MAX_CONCURRENT_CHECKS = 4
_check_slots = LLMSlots("moderation.check", MAX_CONCURRENT_CHECKS)

# Bu kadar geçersiz yanıttan sonra öğe yeniden denenmez: aynı metin büyük olasılıkla hep aynı
# sonucu verir ve her deneme ücretlidir. Öğe `unchecked` kalır; moderatör listede görür.
MAX_INVALID_ANSWERS = 5
# Öğe başına ücreti ödenen yanıt sınırı: yanıt geçerli olsa da sonucu her seferinde yazılamayan öğe
# bütçe dolana kadar denenirdi (#227).
MAX_PAID_ANSWERS = MAX_INVALID_ANSWERS

_APP_DIR = Path(__file__).resolve().parents[2]


def _now() -> datetime:
    """Naive UTC, saniyeye kesilmiş (MySQL DATETIME kesirli saniyeyi yuvarlar). Testler
    bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


# ---------------------------------------------------------------------------
# Prompt ve yanıt
# ---------------------------------------------------------------------------
class Verdict(BaseModel):
    """AI'ın yanıtı. Fazla ya da eksik alan ve yanlış tip kontrolü başarısız sayar (§2.8)."""

    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    score: float = Field(ge=0, le=1, allow_inf_nan=False)
    category: CheckCategory
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=REASON_MAX)
    ]


def parse_verdict(reply: str) -> Verdict:
    """Geçersiz yanıtta `ValidationError` (bir `ValueError`) fırlatır.

    Prompt yasaklasa da model JSON'u kod bloğuna sarabilir. Yanıtın tamamını saran tek blok soyulur;
    içi aynı sıkılıkla doğrulanır. Bloğun dışında metin varsa yanıt geçersizdir.
    """
    fenced = _CODE_FENCE.fullmatch(reply)
    return Verdict.model_validate_json(fenced.group(1) if fenced else reply)


@lru_cache
def _prompt_sections() -> dict[str, str]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    parts = re.split(r"^# (system|user)\s*$", text, flags=re.MULTILINE)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2], strict=True)}


def _without_delimiters(text: str) -> str:
    # Etiketin yerine boşluk: silinseydi iki yanındaki parçalar birleşip yeni etiket olabilirdi.
    # Boşluk da `< /icerik>` bırakabilir (`<</icerik>/icerik>`): değişmeyene kadar sürer. Her
    # geçişte bir etiket adı gider, döngü biter.
    while (cleaned := _DELIMITER_TAG.sub(" ", text)) != text:
        text = cleaned
    return text.strip()


def build_prompt(text: str) -> tuple[str, str]:
    """`(system, user)` mesajları. Kullanıcı metni yalnızca `<icerik>` etiketleri arasındadır."""
    sections = _prompt_sections()
    return sections["system"], sections["user"].replace("{{text}}", _without_delimiters(text))


def _ask(item_type: str, item_id: int, text: str) -> tuple[LLMResult | None, Verdict | None]:
    """AI'ın yanıtı (servis kapalıysa `None`) ve kararı (yanıt yoksa ya da geçersizse `None`)."""
    system, user = build_prompt(text)
    result = None
    try:
        result = get_llm_service().complete(user, system=system)
        return result, parse_verdict(result.text)
    except (LLMUnavailableError, ValidationError) as exc:
        # Yalnızca hata türü: doğrulama hatasının mesajı yanıtı, o da kullanıcı metnini taşıyabilir.
        logger.warning(
            "İçerik kontrolü yapılamadı: item_type=%s item_id=%d error=%s",
            item_type,
            item_id,
            type(exc).__name__,
        )
        return result, None


# ---------------------------------------------------------------------------
# Kayıt ve kontrol
# ---------------------------------------------------------------------------
def register_check(
    db: Session, item_type: ItemType, item_id: int, community_id: int | None
) -> None:
    """Yeni içeriği `pending` olarak kaydeder (§3.1). Commit etmez: içerikle aynı transaction'dadır.

    Kuyruk satırına dokunmaz; bu transaction içeriği zaten kilitliyor (kilit sırası).
    """
    db.execute(
        insert(ModerationCheck).values(
            item_type=item_type,
            item_id=item_id,
            community_id=community_id,
            check_status=CheckStatus.PENDING,
            check_started_at=_now(),
            content_version=1,
        )
    )


def lock_check(db: Session, item_type: ItemType, item_id: int) -> None:
    """Öğenin kontrol satırını `FOR UPDATE` ile kilitler (satır yoksa yerini). Commit etmez.

    Düzenleme bunu içeriği kilitlemeden ÖNCE çağırır (kilit sırası, modül açıklaması): AI sonucunun
    kaydı kontrol satırını tutarken içeriği beklemez, kaldırma da içeriği beklerken kontrol
    satırını tutmaz.
    """
    db.execute(
        select(ModerationCheck.id)
        .where(ModerationCheck.item_type == item_type, ModerationCheck.item_id == item_id)
        .with_for_update()
    ).all()


def recheck_content(
    db: Session, item_type: ItemType, item_id: int, community_id: int | None
) -> None:
    """Düzenlenen içeriği yeniden `pending` yapar (§2.6). Commit etmez: düzenlemeyle aynı
    transaction'dadır; commit'ten sonra `check_and_flag_content` çağrılır.

    Sürüm artar: eski metnin sürmekte olan kontrolünün sonucu yazılmaz (§2.7). Yeni metin yeni
    geçersiz yanıt hakkı alır; ödenen yanıt sınırı (#227) sıfırlanmaz. Kontrol satırı yoksa
    (ör. bu sürümden önce açılmış ilan) oluşturulur.
    """
    now = _now()
    db.execute(
        mysql_insert(ModerationCheck)
        .values(
            item_type=item_type,
            item_id=item_id,
            community_id=community_id,
            check_status=CheckStatus.PENDING,
            check_started_at=now,
            content_version=1,
        )
        .on_duplicate_key_update(
            content_version=ModerationCheck.content_version + 1,
            check_status=CheckStatus.PENDING,
            check_started_at=now,
            invalid_answers=0,
        )
    )


def check_and_flag_content(item_type: ItemType, item_id: int) -> None:
    """İçeriği AI'a kontrol ettirir, sonucu yazar ve şüpheliyse kuyruğa ekler.

    İçerik commit edildikten sonra `BackgroundTasks` ile çağrılır; kendi oturumunu açar. Senkrondur
    ve en kötü durumda ~60 sn sürer. Hata fırlatmaz. `MAX_CONCURRENT_CHECKS` kontrol zaten
    çalışıyorsa AI'ı çağırmadan döner ve öğe `pending` kalır.
    """
    with _check_slots.try_slot() as free:
        if not free:
            logger.warning(
                "İçerik kontrolü ertelendi, eşzamanlı kontrol sınırı dolu: item_type=%s item_id=%d",
                item_type,
                item_id,
            )
            return
        try:
            _check(item_type, item_id)
        except Exception as exc:
            _log_unexpected(item_type, item_id, exc)


def _error_location(exc: BaseException) -> str:
    """Hatanın geçtiği son `app/` satırı (`app/…/x.py:12`); DB hatasında en son satır sürücünündür.

    `app/` satırı yoksa en son satır, yalnızca dosya adıyla. Aynısı `app/jobs.py`'de var: moderasyon
    onu import ederse döngü olur.
    """
    frames = traceback.extract_tb(exc.__traceback__)
    for frame in reversed(frames):
        path = Path(frame.filename)
        if path.is_relative_to(_APP_DIR):
            return f"{path.relative_to(_APP_DIR.parent).as_posix()}:{frame.lineno}"
    return f"{Path(frames[-1].filename).name}:{frames[-1].lineno}"


def _log_unexpected(item_type: str, item_id: int, exc: Exception) -> None:
    """Öğe `pending` kalır. Yalnızca hata türü ve yeri yazılır: DB hatasının mesajı kullanıcı
    metnini taşır."""
    logger.error(
        "İçerik kontrolünde beklenmeyen hata: item_type=%s item_id=%d error=%s at=%s",
        item_type,
        item_id,
        type(exc).__name__,
        _error_location(exc),
    )


def _check(item_type: ItemType, item_id: int) -> bool:
    """`pending` öğeyi kontrol eder. Yalnızca AI servisi yanıt vermediyse `False` döner."""
    # Bu import dosyanın başına TAŞINMAZ, yoksa uygulama açılmaz: `communities.service` →
    # `moderation.public` → bu dosya → `moderation.service` → `communities.public` → henüz
    # yüklenmekte olan `communities.service`. `test_moderation_imports.py` bunu korur.
    from .service import _contents

    with get_sessionmaker()() as db:
        pending = db.execute(
            select(ModerationCheck.content_version, ModerationCheck.community_id).where(
                ModerationCheck.item_type == item_type,
                ModerationCheck.item_id == item_id,
                ModerationCheck.check_status == CheckStatus.PENDING,
            )
        ).one_or_none()
        if pending is None:
            return True
        version = pending.content_version
        content = _contents(db, item_type, [item_id]).get(item_id)
        if content is None or content.is_removed:
            _finish(db, item_type, item_id, version, check_status=CheckStatus.SKIPPED)
            db.commit()
            return True
        if budget_exhausted(db):
            _finish(db, item_type, item_id, version, check_status=CheckStatus.UNCHECKED)
            db.commit()
            return True

    result, verdict = _ask(item_type, item_id, content.text)

    with get_sessionmaker()() as db:
        if result is None:
            _finish(db, item_type, item_id, version, check_status=CheckStatus.UNCHECKED)
            db.commit()
            return False
        # Hemen ve ayrı commit: sonuç aşağıda yazılamasa da çağrı yapıldı ve ödendi (NFR-12).
        record_usage(
            db,
            result,
            module="moderation",
            operation="check",
            subject_type=item_type,
            subject_id=item_id,
        )
        _count_paid_answer(db, item_type, item_id, content_version=version)
        db.commit()

    with get_sessionmaker()() as db:
        _save(
            db,
            item_type,
            item_id,
            content_version=version,
            community_id=pending.community_id,
            text=content.text,
            verdict=verdict,
        )
    return True


def _count_paid_answer(
    db: Session, item_type: ItemType, item_id: int, *, content_version: int
) -> None:
    """Öğenin ücreti ödenen yanıt sayısını artırır. Commit etmez: kullanım kaydıyla aynı
    transaction'dadır. Eski metnin yanıtı yeni metnin hakkından düşmez."""
    db.execute(
        update(ModerationCheck)
        .where(
            ModerationCheck.item_type == item_type,
            ModerationCheck.item_id == item_id,
            ModerationCheck.content_version == content_version,
        )
        .values(paid_answers=ModerationCheck.paid_answers + 1)
        .execution_options(synchronize_session=False)
    )


def _finish(
    db: Session, item_type: ItemType, item_id: int, content_version: int, **values: object
) -> bool:
    """`pending` satırı, yalnızca kontrol edilen sürümse kapatır (§2.7). Commit etmez.

    `False`: başka bir kontrol bitirdi ya da metin değişti; bu sonuç yazılmaz.
    """
    return bool(
        db.execute(
            update(ModerationCheck)
            .where(
                ModerationCheck.item_type == item_type,
                ModerationCheck.item_id == item_id,
                ModerationCheck.check_status == CheckStatus.PENDING,
                ModerationCheck.content_version == content_version,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        ).rowcount
    )


def _save(
    db: Session,
    item_type: ItemType,
    item_id: int,
    *,
    content_version: int,
    community_id: int | None,
    text: str,
    verdict: Verdict | None,
) -> None:
    """AI yanıtının sonucunu yazar ve gerekiyorsa öğeyi işaretler. `verdict` yoksa yanıt
    geçersizdir."""
    from .service import _lock_or_create_item  # döngü: `_check`'teki açıklama

    now = _now()
    values: dict[str, object] = {
        "check_status": CheckStatus.UNCHECKED,
        "invalid_answers": ModerationCheck.invalid_answers + 1,
    }
    if verdict is not None:
        values = {
            "check_status": CheckStatus.CHECKED,
            "score": verdict.score,
            "category": verdict.category,
            "reason": verdict.reason,
            "checked_text": text,
            "checked_at": now,
        }
    if not _finish(db, item_type, item_id, content_version, **values):
        return
    if verdict is not None and verdict.score >= get_settings().moderation_flag_threshold:
        # Satır varsa hiçbir değeri değişmez: kaldırılmış öğe yeniden açılmaz, bildirim sayısı
        # aynı kalır. Yoksa açık ve bildirimsiz oluşur.
        _lock_or_create_item(
            db,
            item_type=item_type,
            item_id=item_id,
            answer_version=NO_VERSION,
            community_id=community_id,
            now=now,
        )
        if content_version > 1:
            _reopen_if_dismissed(db, item_type, item_id, now=now)
    db.commit()


def _reopen_if_dismissed(db: Session, item_type: ItemType, item_id: int, *, now: datetime) -> None:
    """§6.6: reddedilen öğe, düzenlenip yeniden işaretlenirse kuyruğa döner. Satır bu transaction'da
    kilitli. Yalnızca düzenlenmiş sürüm için çağrılır: her sürüm bir kez kontrol edilir, ilk
    sürümün geç gelen sonucu verilmiş kararı açmaz."""
    db.execute(
        update(ModerationItem)
        .where(
            ModerationItem.item_type == item_type,
            ModerationItem.item_id == item_id,
            ModerationItem.answer_version == NO_VERSION,
            ModerationItem.state == ItemState.DISMISSED,
        )
        .values(state=ItemState.OPEN, last_reported_at=now)
        .execution_options(synchronize_session=False)
    )


# ---------------------------------------------------------------------------
# Yeniden deneme (§3.3–3.5)
# ---------------------------------------------------------------------------
def _stuck(stuck_before: datetime) -> ColumnElement[bool]:
    return (ModerationCheck.check_status == CheckStatus.PENDING) & (
        ModerationCheck.check_started_at < stuck_before
    )


def _retryable(stuck_before: datetime) -> ColumnElement[bool]:
    return (ModerationCheck.paid_answers < MAX_PAID_ANSWERS) & or_(
        (ModerationCheck.check_status == CheckStatus.UNCHECKED)
        & (ModerationCheck.invalid_answers < MAX_INVALID_ANSWERS),
        _stuck(stuck_before),
    )


def _given_up(stuck_before: datetime) -> ColumnElement[bool]:
    """Takılı ve hakkı bitmiş: son yanıtın sonucu da yazılamadı."""
    return _stuck(stuck_before) & (ModerationCheck.paid_answers >= MAX_PAID_ANSWERS)


def _give_up(db: Session, check_id: int, *, stuck_before: datetime) -> None:
    """Öğeyi `unchecked` yapar ve commit eder: yeniden denenmez, moderatör listede görür."""
    db.execute(
        update(ModerationCheck)
        .where(ModerationCheck.id == check_id, _given_up(stuck_before))
        .values(check_status=CheckStatus.UNCHECKED)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _claim(db: Session, check_id: int, *, stuck_before: datetime) -> bool:
    """Öğeyi bu tur için sahiplenir ve commit eder (§3.5). `False`: başka bir süreç aldı."""
    claimed = db.execute(
        update(ModerationCheck)
        .where(ModerationCheck.id == check_id, _retryable(stuck_before))
        .values(check_status=CheckStatus.PENDING, check_started_at=_now())
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    return bool(claimed)


def retry_checks_once(
    *, now: datetime | None = None, should_stop: Callable[[], bool] = lambda: False
) -> int:
    """Kontrol edilemeyen ve takılı öğeleri bir tur yeniden dener; denenen öğe sayısını döner.

    En eski deneme önce, en fazla `MODERATION_RETRY_BATCH_SIZE` öğe, sırayla. Tur; bütçe ya da
    eşzamanlı kontrol yerleri doluysa, AI servisi yanıt vermiyorsa (her öğe ~60 sn bekletirdi) ya da
    `should_stop` istiyorsa biter. Kalan öğelere dokunulmaz; sonraki tur alır.

    Önce, hakkı biten takılı öğeler AI'a sorulmadan `unchecked` yapılır (`_give_up`).
    """
    settings = get_settings()
    stuck_before = (now or _now()) - timedelta(seconds=settings.moderation_pending_timeout_seconds)
    with get_sessionmaker()() as db:
        given_up = db.scalars(select(ModerationCheck.id).where(_given_up(stuck_before))).all()
        for check_id in given_up:
            _give_up(db, check_id, stuck_before=stuck_before)
        candidates = db.execute(
            select(ModerationCheck.id, ModerationCheck.item_type, ModerationCheck.item_id)
            .where(_retryable(stuck_before))
            .order_by(ModerationCheck.check_started_at, ModerationCheck.id)
            .limit(settings.moderation_retry_batch_size)
        ).all()

    retried = 0
    for check_id, item_type, item_id in candidates:
        if should_stop():
            break
        # Yer sahiplenmeden önce alınır: yoksa sahiplenilen öğe boşuna `pending` beklerdi.
        with _check_slots.try_slot() as free:
            if not free:
                break
            try:
                with get_sessionmaker()() as db:
                    if budget_exhausted(db):
                        break
                    if not _claim(db, check_id, stuck_before=stuck_before):
                        continue
                retried += 1
                if not _check(ItemType(item_type), item_id):
                    break
            except Exception as exc:
                _log_unexpected(item_type, item_id, exc)
    return retried
