"""Soru komutları (#358): `[slayt N]`, `[basit]`, `[ai]`, `[yeni]`.

Komutlar sorunun herhangi bir yerinde olabilir; sıra önemsizdir. Ad, Türkçe küçük harfe
çevrilip `ı`→`i` katlanarak karşılaştırılır (`[SLAYT 3]`, `[Basit]`, `[AI]`). Yalnızca bu
adlar tanınır; bilinmeyen ya da yanlış yazılmış `[...]` sorunun parçası kalır, yazım hatası
düzeltilmez. Aynı komut iki kez yazılırsa bir kez sayılır.

Komutlar aramadan önce soru metninden çıkarılır. İmza (`signature`) önbellek anahtarına girer
(ADR-0006 eki, #358): `slayt` önce, biçimler alfabetik (`slayt=3;biçim=ai,basit`); komutsuz
soruda boştur. `[yeni]` imzaya girmez, çünkü onunla üretilen cevap hiç saklanmaz.
"""

import re
from dataclasses import dataclass

from app.core.errors import AppError

from .normalize import turkish_lower

# Köşeli parantez içinde başka parantez yok: `[[x]]` gibi metinler komut sayılmaz.
_BRACKET = re.compile(r"\[([^\[\]]*)\]")
# Ad harflerden oluşur; argüman (yalnızca `slayt` alır) ardından gelir: `slayt 3`, `slayt3`.
_NAME_AND_ARG = re.compile(r"\s*([^\W\d_]+)\s*(.*?)\s*", re.DOTALL)
_SLIDE_NUMBER = re.compile(r"[0-9]+")

SLIDE = "slayt"
SIMPLE = "basit"
AI = "ai"
FRESH = "yeni"

MSG_ONE_SLIDE = "Tek slayt seçin."
MSG_SLIDE_NUMBER = "Slayt numarası yazın, örneğin [slayt 3]."
MSG_NOTHING = "Ne açıklanacağını yazın: bir soru yazın ya da [slayt N] ekleyin."


class InvalidQuestionCommandError(AppError):
    """Komut geçersiz ya da soru komutlardan ibaret (422). AI ve arama çağrılmaz."""

    status_code = 422
    default_code = "INVALID_QUESTION_COMMAND"
    default_message = MSG_NOTHING


@dataclass(frozen=True)
class Commands:
    """Ayrıştırılmış soru. Komut yoksa `question` gönderilen metnin aynısıdır."""

    question: str
    slide: int | None = None
    simple: bool = False
    ai: bool = False
    fresh: bool = False

    @property
    def has_commands(self) -> bool:
        return self.slide is not None or self.simple or self.ai or self.fresh

    @property
    def is_slide_task(self) -> bool:
        """Yalnızca `[slayt N]`: soru yok, slayt sırayla açıklanır (`<gorev>`)."""
        return self.slide is not None and self.question == ""

    @property
    def signature(self) -> str:
        parts: list[str] = []
        if self.slide is not None:
            parts.append(f"{SLIDE}={self.slide}")
        # Biçimler imzada alfabetik sırada.
        formats = [name for name, on in ((AI, self.ai), (SIMPLE, self.simple)) if on]
        if formats:
            parts.append("biçim=" + ",".join(formats))
        return ";".join(parts)


def _fold(text: str) -> str:
    return turkish_lower(text).replace("ı", "i")


def parse_commands(text: str) -> Commands:
    """Komutları çıkarır; geçersizse `InvalidQuestionCommandError` (422)."""
    slides: set[int] = set()
    flags: set[str] = set()
    bad_slide = False
    found = False

    def replace(match: re.Match[str]) -> str:
        nonlocal bad_slide, found
        parsed = _NAME_AND_ARG.fullmatch(_fold(match.group(1)))
        if parsed is None:
            return match.group(0)
        name, arg = parsed.groups()
        if name == SLIDE:
            if _SLIDE_NUMBER.fullmatch(arg):
                slides.add(int(arg))
            else:
                bad_slide = True
        elif name in (SIMPLE, AI, FRESH) and arg == "":
            flags.add(name)
        else:
            return match.group(0)  # bilinmeyen ad ya da argümanlı biçim komutu: soruda kalır
        found = True
        return " "

    cleaned = _BRACKET.sub(replace, text)
    if not found:
        return Commands(question=text)
    if bad_slide:
        raise InvalidQuestionCommandError(message=MSG_SLIDE_NUMBER)
    if len(slides) > 1:
        raise InvalidQuestionCommandError(message=MSG_ONE_SLIDE)
    question = " ".join(cleaned.split())
    slide = next(iter(slides), None)
    if question == "" and slide is None:
        raise InvalidQuestionCommandError(message=MSG_NOTHING)
    return Commands(
        question=question,
        slide=slide,
        simple=SIMPLE in flags,
        ai=AI in flags,
        fresh=FRESH in flags,
    )
