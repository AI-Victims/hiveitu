"""Soru komutlarının ayrıştırılması (#358): `[slayt N]`, `[basit]`, `[ai]`, `[yeni]`.

Komutlar sorunun her yerinde olabilir, sıra önemsizdir; büyük/küçük harf ve Türkçe karakter
farkı önemsizdir. Yalnızca bilinen adlar tanınır, yazım hatası düzeltilmez. Tekrar eden komut
bir kez sayılır. Komutların imzası önbellek anahtarına girer; `[yeni]` imzaya girmez.
"""

import pytest

from app.modules.slides.commands import (
    InvalidQuestionCommandError,
    parse_commands,
)

MSG_ONE_SLIDE = "Tek slayt seçin."
MSG_SLIDE_NUMBER = "Slayt numarası yazın, örneğin [slayt 3]."
MSG_NOTHING = "Ne açıklanacağını yazın: bir soru yazın ya da [slayt N] ekleyin."


def test_question_without_commands_is_left_exactly_as_is() -> None:
    text = "  TCP  nedir?\nUzun anlat  "

    commands = parse_commands(text)

    assert commands.question == text
    assert commands.slide is None
    assert not (commands.simple or commands.ai or commands.fresh)
    assert commands.signature == ""
    assert not commands.has_commands


@pytest.mark.parametrize(
    "text",
    [
        "[slayt 3] Garantör nedir?",
        "Garantör nedir? [slayt 3]",
        "Garantör [slayt 3] nedir?",
        "[SLAYT 3] Garantör nedir?",
        "[Slayt 3] Garantör nedir?",
        "[ slayt  3 ] Garantör nedir?",
        "[slayt3] Garantör nedir?",
        "[slayt 03] Garantör nedir?",
        "[slayt ３] Garantör nedir?",  # tam genişlikte rakam (NFKC)
    ],
)
def test_slide_command_anywhere_and_in_any_case(text: str) -> None:
    commands = parse_commands(text)

    assert commands.slide == 3
    assert commands.question == "Garantör nedir?"
    assert commands.signature == "slayt=3"


@pytest.mark.parametrize(
    "text",
    ["[basit] TCP nedir?", "TCP nedir? [Basit]", "[BASIT] TCP nedir?", "[basıt] TCP nedir?"],
)
def test_simple_command_ignores_case_and_turkish_letters(text: str) -> None:
    commands = parse_commands(text)

    assert commands.simple
    assert commands.question == "TCP nedir?"
    assert commands.signature == "biçim=basit"


@pytest.mark.parametrize("text", ["[ai] TCP nedir?", "[AI] TCP nedir?", "[Aİ] TCP nedir?"])
def test_ai_command_ignores_case(text: str) -> None:
    commands = parse_commands(text)

    assert commands.ai
    assert commands.question == "TCP nedir?"
    assert commands.signature == "biçim=ai"


def test_order_of_commands_does_not_change_the_signature() -> None:
    a = parse_commands("[ai] [basit] [slayt 4] TCP nedir?")
    b = parse_commands("TCP [slayt 4] nedir? [basit][ai]")

    assert a.signature == b.signature == "slayt=4;biçim=ai,basit"
    assert a.question == b.question == "TCP nedir?"


def test_repeated_command_counts_once() -> None:
    commands = parse_commands("[basit] [basit] [slayt 2] [slayt 2] TCP nedir?")

    assert commands.signature == "slayt=2;biçim=basit"
    assert commands.question == "TCP nedir?"


@pytest.mark.parametrize(
    "text",
    ["[1] TCP nedir?", "[basti] TCP nedir?", "[slaytlar] TCP nedir?", "[basit olarak] TCP?"],
)
def test_unknown_or_misspelled_brackets_stay_in_the_question(text: str) -> None:
    commands = parse_commands(text)

    assert commands.question == text
    assert commands.signature == ""
    assert not commands.has_commands


def test_unknown_bracket_stays_while_known_ones_are_removed() -> None:
    commands = parse_commands("[basit] [1] numaralı madde nedir?")

    assert commands.simple
    assert commands.question == "[1] numaralı madde nedir?"


def test_slide_alone_is_a_task_without_question() -> None:
    commands = parse_commands("[slayt 3]")

    assert commands.slide == 3
    assert commands.question == ""
    assert commands.signature == "slayt=3"


def test_fresh_is_a_command_but_not_part_of_the_signature() -> None:
    commands = parse_commands("[yeni] [basit] TCP nedir?")

    assert commands.fresh
    assert commands.has_commands
    assert commands.question == "TCP nedir?"
    assert commands.signature == "biçim=basit"
    assert parse_commands("[YENİ] TCP nedir?").fresh


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[slayt 3] [slayt 5] TCP?", MSG_ONE_SLIDE),
        ("[slayt] TCP nedir?", MSG_SLIDE_NUMBER),
        ("[slayt abc] TCP nedir?", MSG_SLIDE_NUMBER),
        ("[slayt 3,5] TCP nedir?", MSG_SLIDE_NUMBER),
        ("[slayt -1] TCP nedir?", MSG_SLIDE_NUMBER),
        ("[basit]", MSG_NOTHING),
        ("[ai] [basit]", MSG_NOTHING),
        ("[yeni]", MSG_NOTHING),
        ("  [ai]   ", MSG_NOTHING),
    ],
)
def test_invalid_commands_are_validation_errors(text: str, message: str) -> None:
    with pytest.raises(InvalidQuestionCommandError) as info:
        parse_commands(text)

    assert info.value.status_code == 422
    assert info.value.code == "INVALID_QUESTION_COMMAND"
    assert info.value.message == message
