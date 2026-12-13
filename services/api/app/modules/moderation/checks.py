"""Yeni başlık ve yorumların AI kontrolü (FR-41; ADR-0013 §2, §3.1–3.2, §4).

İçerik önce yayımlanır: sahibi modül aynı transaction'da `register_check`'i, commit'ten sonra da
arka planda `check_and_flag_content`'i çağırır. Kontrol başarısız olursa içerik yayında kalır ve
`unchecked` olur (NFR-09).

Kilitler (ADR-0014 §3): AI çağrısı sırasında kilit ya da bağlantı tutulmaz. İşaretleme,
içeriğinkinden ayrı bir transaction'dadır ve başlık/yorum satırını kilitlemez; kaldırma önce öğe
satırını, sonra içeriği kilitlediği için ters sıra deadlock olurdu.
"""

import logging
import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult, LLMUnavailableError, get_llm_service
from app.db.session import get_sessionmaker
from app.modules.ai_usage.public import record_usage

from .models import NO_VERSION, REASON_MAX, CheckCategory, CheckStatus, ItemType, ModerationCheck

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent / "prompts" / "v1_check.md"
# Kullanıcı metni prompt'taki sınır etiketini kapatıp açamasın; `>` olmadan yazılanı da kapsar.
_DELIMITER_TAG = re.compile(r"<\s*/?\s*icerik\b[^<>]*>?", re.IGNORECASE)

# Yanıtın tamamını saran tek kod bloğu (```json … ``` ya da ``` … ```).
_CODE_FENCE = re.compile(r"\s*```(?:json)?[ \t]*\r?\n(.*)\n[ \t]*```\s*", re.DOTALL)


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


def build_prompt(text: str) -> tuple[str, str]:
    """`(system, user)` mesajları. Kullanıcı metni yalnızca `<icerik>` etiketleri arasındadır."""
    sections = _prompt_sections()
    # Etiketin yerine boşluk: silinseydi iki yanındaki parçalar birleşip yeni etiket olabilirdi.
    data = _DELIMITER_TAG.sub(" ", text).strip()
    return sections["system"], sections["user"].replace("{{text}}", data)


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


def check_and_flag_content(item_type: ItemType, item_id: int) -> None:
    """İçeriği AI'a kontrol ettirir, sonucu yazar ve şüpheliyse kuyruğa ekler.

    İçerik commit edildikten sonra `BackgroundTasks` ile çağrılır; kendi oturumunu açar. Senkrondur
    ve en kötü durumda ~60 sn sürer. Hata fırlatmaz.
    """
    try:
        _check(item_type, item_id)
    except Exception as exc:
        # Traceback yazılmaz: DB hatasının mesajı parametreleri, yani kullanıcı metnini taşır.
        # Öğe `pending` kalır.
        logger.error(
            "İçerik kontrolünde beklenmeyen hata: item_type=%s item_id=%d error=%s",
            item_type,
            item_id,
            type(exc).__name__,
        )


def _check(item_type: ItemType, item_id: int) -> None:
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
        content = _contents(db, item_type, [item_id]).get(item_id) if pending else None
    if pending is None or content is None:
        return

    result, verdict = _ask(item_type, item_id, content.text)

    with get_sessionmaker()() as db:
        _save(
            db,
            item_type,
            item_id,
            content_version=pending.content_version,
            community_id=pending.community_id,
            text=content.text,
            verdict=verdict,
            result=result,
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
    result: LLMResult | None = None,
) -> None:
    """Sonucu yalnızca kontrol edilen sürüme yazar (§2.7) ve gerekiyorsa öğeyi işaretler.

    `result` verilirse çağrının kullanımını da kaydeder (NFR-12).
    """
    from .service import _lock_or_create_item  # döngü: `_check`'teki açıklama

    if result is not None:
        record_usage(
            db,
            result,
            module="moderation",
            operation="check",
            subject_type=item_type,
            subject_id=item_id,
        )
    now = _now()
    values: dict[str, object] = {"check_status": CheckStatus.UNCHECKED}
    if verdict is not None:
        values = {
            "check_status": CheckStatus.CHECKED,
            "score": verdict.score,
            "category": verdict.category,
            "reason": verdict.reason,
            "checked_text": text,
            "checked_at": now,
        }
    written = db.execute(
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
    if not written:
        # Başka bir kontrol bitirdi ya da metin değişti: bu sonuç yazılmaz.
        # Çağrının kullanım kaydı yine kalır.
        db.commit()
        return
    if verdict is not None and verdict.score >= get_settings().moderation_flag_threshold:
        # Satır varsa hiçbir değeri değişmez: kaldırılmış ya da reddedilmiş öğe yeniden açılmaz,
        # bildirim sayısı ve zamanı aynı kalır. Yoksa açık ve bildirimsiz oluşur.
        _lock_or_create_item(
            db,
            item_type=item_type,
            item_id=item_id,
            answer_version=NO_VERSION,
            community_id=community_id,
            now=now,
        )
    db.commit()
