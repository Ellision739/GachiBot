import asyncio
from unittest.mock import patch

import pytest

from database.legacy import initialize
from database.repository import Repository
from services.ball import WEIGHTS, answer, choose, fingerprint, parse, select_line, tiers
from strings.ball import POOLS


@pytest.mark.parametrize(
    "text,category",
    [
        ("когда?", "когда"),
        ("во сколько?", "во сколько"),
        ("какой?", "какой"),
        ("откуда?", "откуда"),
        ("ты хочешь?", "хочешь"),
        ("ты кто?", "кто"),
        ("стоит ли идти?", "стоит ли"),
        ("МОЖНО ЛИ?", "можно ли"),
        ("Что будет, если я уеду?", "что будет если"),
        ("что будет если", "что будет если"),
        ("Кто ИЗ НАС сильнее?", "кто из нас"),
        ("оцени жим", "оцени"),
        ("дай совет", "дай совет"),
        ("предскажи будущее", "предскажи"),
        ("никогда не поздно", ""),
        ("чай или кофе?", "или"),
        ("чьи кроссовки?", "чей"),
    ],
)
def test_questions(text, category):
    assert parse(text)[0] == category


def test_special_answers():
    def ask(text):
        return choose(*parse(text), [], [])[1]

    assert " в " in ask("когда?")
    assert " в " in ask("во сколько?")
    assert ask("да?") in POOLS[""]
    assert "Чай" in ask("Чай или Чай?")
    assert "беседе" in ask("кто из нас?")


def test_tiers():
    assert WEIGHTS == (700, 200, 80, 19, 1)
    for rank, bucket in enumerate(tiers(POOLS["куда"])):
        with patch("services.ball.random.choices", return_value=[rank]) as roll:
            _, text = select_line(POOLS["куда"], [])
            assert tuple(roll.call_args.kwargs["weights"]) == WEIGHTS
            assert text in bucket
    secret = POOLS["куда"][-1]
    with patch("services.ball.random.choices", return_value=[0]) as roll:
        select_line(POOLS["куда"], [fingerprint(secret)])
        assert roll.call_args.kwargs["weights"][-1] == 0


def test_every_category_avoids_recent_answers():
    for key in POOLS:
        recent = []
        for _ in range(50):
            token, text = choose(key, (), recent, ["Витёк"])
            assert token not in recent and text
            recent = [token, *recent[:4]]


async def test_concurrent_draws_survive_restart(tmp_path):
    engine, sessions = await initialize(tmp_path)
    try:
        repo = Repository(sessions)
        replies = await asyncio.gather(*(answer(repo, 1, "куда") for _ in range(5)))
        assert len(set(replies)) == 5
        await engine.dispose()
        engine, sessions = await initialize(tmp_path)
        assert await answer(Repository(sessions), 1, "куда") not in replies
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "question", ["когда", "во сколько", "насколько", "сколько", "чай или кофе", "да?"]
)
def test_special_categories_rotate(question):
    recent = []
    for _ in range(20):
        token, _ = choose(*parse(question), recent, [])
        assert token not in recent
        recent = [token, *recent[:4]]


def test_personalized_answers_and_solo_fallback():
    for key, lines in POOLS.items():
        if key == "кто из нас":
            continue
        assert sum("{name}" not in line for line in lines) > 5
        recent = []
        for _ in range(12):
            token, text = choose(key, (), recent, [])
            assert "{name}" not in text and token not in recent
            recent = [token, *recent[:4]]
    with patch("services.ball.select_line", return_value=("id", "Это {name}")):
        assert choose("кто", (), [], ["@Buddy"]) == ("id", "Это @Buddy")
