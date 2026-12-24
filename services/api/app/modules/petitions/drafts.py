"""AI destekli dilekçe taslağı (WBS-4.2, #154; FR-15, UC-05 A1).

Taslak saklanmaz: istemci metni düzenler ve `POST /petitions` ile yayımlar. AI çalışmazsa ya da
yanıtı geçersizse 503 döner; dilekçe elle yazılabilir (UC-05 E1, NFR-09). Kullanıcının yazdığı
metin ve AI'ın yanıtı loglanmaz. Bu ayın AI bütçesi dolduysa AI çağrılmaz, yine 503 döner (#216).
AI yanıtı tamamlanmadıysa (`stop_reason` END değil) kullanım kaydı yazılır, taslak dönmez, 503
döner (#247).
"""

import logging
import re
from collections.abc import Collection
from functools import lru_cache
from pathlib import Path

from pydantic import ConfigDict, ValidationError
from sqlalchemy.orm import Session

from app.core.llm import LLMResult, LLMSlots, LLMUnavailableError, StopReason, get_llm_service
from app.modules.ai_usage.public import budget_exhausted, ensure_within_user_limit, record_usage
from app.modules.users.public import Role

from . import service
from .models import PetitionType
from .schemas import PetitionDraftIn, PetitionDraftOut

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent / "prompts" / "v1_draft.md"

# Taslak isteminde talebin adı.
TYPE_LABELS = {
    "quota_increase": "Kontenjan artırma",
    "new_section": "Yeni şube",
    "unoffered_course": "Açılmayan ders",
}

# 5000 karakterlik (`BODY_MAX`) Türkçe metin ile başlık ve JSON'a yeter. Yarım kalan yanıt geçersiz
# JSON'dur ve 503 olur.
MAX_TOKENS = 3000

# Aynı anda AI'ı bekleyen taslak sayısı. Senkron uçlar aynı anyio havuzunu (40 iş parçacığı)
# paylaşır ve bir AI çağrısı en kötü durumda ~60 sn sürer: sınır olmasa yavaş bir AI bütün API'yi
# bekletirdi (NFR-09). Fazlası beklemez, 503 alır. Sınır süreç başınadır.
MAX_CONCURRENT_DRAFTS = 4
_draft_slots = LLMSlots("petitions.draft", MAX_CONCURRENT_DRAFTS)

# Kullanıcı metni prompt'taki sınır etiketlerini kapatıp açamasın; `>` olmadan yazılanı da kapsar.
_DELIMITER_TAG = re.compile(r"<\s*/?\s*(?:gerekce|ders_adi)\b(?:[^<>]*>)?", re.IGNORECASE)
# Yanıtın tamamını saran tek kod bloğu (```json … ``` ya da ``` … ```).
_CODE_FENCE = re.compile(r"\s*```(?:json)?[ \t]*\r?\n(.*)\n[ \t]*```\s*", re.DOTALL)
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


class _Reply(PetitionDraftOut):
    """AI'ın yanıtı: sınırlar `PetitionDraftOut`'unkiler; fazla alan ve yanlış tip geçersizdir."""

    model_config = ConfigDict(strict=True, extra="forbid")


def draft_petition(
    db: Session, payload: PetitionDraftIn, *, user_id: int, roles: Collection[Role]
) -> PetitionDraftOut:
    """Dilekçe taslağı üretir; hiçbir şey saklamaz (kullanım kaydı hariç, NFR-12).

    Bütçe kalmışsa isteyenin günlük AI hakkına bakılır (#364): doluysa 429
    `AI_USER_LIMIT_REACHED`; yöneticiler sınırsız.
    """
    if payload.type == PetitionType.UNOFFERED_COURSE:
        # Yayımlanamayacak bir taslak için AI çağrılmaz.
        service.ensure_not_in_catalog(db, payload.course_code)
        service.ensure_code_is_free(db, payload.course_code)
        course_id, code, name = None, payload.course_code, payload.course_name
    else:
        course = service.require_active_course(db, payload.course_id)
        course_id, code, name = course.id, course.code, course.name
    # Geçersiz istek bütçe ya da kullanıcı hakkı dolu olsa da 404/409 alır; ikisi de ancak AI
    # çağrılacaksa sorulur. Önce aylık bütçe (503), sonra kullanıcı hakkı (429).
    try:
        if budget_exhausted(db):
            logger.warning("Dilekçe taslağı reddedildi: aylık AI bütçesi doldu")
            raise LLMUnavailableError()
        ensure_within_user_limit(db, user_id, roles)
    finally:
        # Okuma transaction'ı biter: AI çağrısı sırasında veritabanı bağlantısı tutulmaz.
        db.rollback()

    result = _ask(*_build_prompt(payload.type, code, name, payload.reason))

    # Hemen commit: yanıt aşağıda geçersiz çıksa da çağrı yapıldı ve ödendi (NFR-12).
    record_usage(
        db,
        result,
        module="petitions",
        operation="draft",
        subject_type=None if course_id is None else "course",
        subject_id=course_id,
        user_id=user_id,
    )
    db.commit()

    _require_complete(result)
    if result.provider == "fake":
        # `fake` JSON değil, prompt'un başını döner. Şablon olmasa uç, `fake` ile çalışan yerel ve
        # demo ortamlarında hep 503 verirdi.
        return _template_draft(payload.type, code, name, payload.reason)
    return _parse_reply(result.text)


def _require_complete(result: LLMResult) -> None:
    """Yarım ya da reddedilmiş yanıt taslak olmaz, 503 olur (#247). Ölçüm aracı da kullanır.

    Geçerli JSON olsa bile kullanılmaz. Kullanıcı metni ve AI'ın yanıtı loglanmaz.
    """
    if result.stop_reason != StopReason.END:
        logger.warning(
            "Dilekçe taslağı yapılamadı: AI yanıtı tamamlanmadı stop_reason=%s", result.stop_reason
        )
        raise LLMUnavailableError()


def _ask(system: str, user: str) -> LLMResult:
    with _draft_slots.slot():
        return get_llm_service().complete(user, system=system, max_tokens=MAX_TOKENS)


# ---------------------------------------------------------------------------
# Prompt ve yanıt
# ---------------------------------------------------------------------------
@lru_cache
def _prompt_sections() -> dict[str, str]:
    text = PROMPT_PATH.read_text(encoding="utf-8")
    parts = re.split(r"^# (system|user)\s*$", text, flags=re.MULTILINE)
    return {name: body.strip() for name, body in zip(parts[1::2], parts[2::2], strict=True)}


def _without_delimiters(text: str) -> str:
    # Etiketin yerine boşluk: silinseydi iki yanındaki parçalar birleşip yeni etiket olabilirdi.
    # Boşluk da `< /gerekce>` bırakabilir (`<</gerekce>/gerekce>`): değişmeyene kadar sürer. Her
    # geçişte bir etiket adı gider, döngü biter.
    while (cleaned := _DELIMITER_TAG.sub(" ", text)) != text:
        text = cleaned
    return text.strip()


def _build_prompt(kind: str, code: str, name: str, reason: str) -> tuple[str, str]:
    """`(system, user)`. Kullanıcı metni yalnızca kendi etiketleri arasındadır."""
    sections = _prompt_sections()
    values = {
        "request": TYPE_LABELS[kind],
        "course_code": code,
        "course_name": _without_delimiters(name),
        "reason": _without_delimiters(reason),
    }
    # Tek geçiş: kullanıcı metnindeki `{{reason}}` doldurulmaz.
    return sections["system"], _PLACEHOLDER.sub(lambda m: values[m.group(1)], sections["user"])


def _parse_reply(reply: str) -> PetitionDraftOut:
    """Yanıtın tamamını saran tek kod bloğu soyulur; geçersiz yanıt 503 olur."""
    fenced = _CODE_FENCE.fullmatch(reply)
    try:
        draft = _Reply.model_validate_json(fenced.group(1) if fenced else reply)
    except ValidationError as exc:
        # Yalnızca hata türleri: alan adı ve mesaj AI'ın yanıtını taşıyabilir.
        reasons = ",".join(sorted({error["type"] for error in exc.errors()}))
        logger.warning("Dilekçe taslağı yapılamadı: AI yanıtı geçersiz (%s)", reasons)
        raise LLMUnavailableError() from None
    return PetitionDraftOut(title=draft.title, body=draft.body)


def _template_draft(kind: str, code: str, name: str, reason: str) -> PetitionDraftOut:
    label = TYPE_LABELS[kind]
    return PetitionDraftOut(
        title=f"{code} – {label}",
        body=f"[fake] İlgili Bölüm Başkanlığına,\n\n{code} {name} dersi için talebimiz: {label}."
        f"\n\n{reason}\n\nGereğini saygılarımızla arz ederiz.",
    )
