import hashlib
import random
import re
from functools import partial

from database.ball import draw
from strings.ball import POOLS
from strings.phrases import CHOICE_PHRASES
from utils.text_utils import dynamic_response

DYNAMIC = ("во сколько", "когда", "насколько", "сколько")
ALIASES = {
    "что будет, если": "что будет если",
    "посоветуй": "дай совет",
    "предскажи будущее": "предскажи",
    "какая": "какой",
    "какое": "какой",
    "какие": "какой",
    "чья": "чей",
    "чьё": "чей",
    "чье": "чей",
    "чьи": "чей",
}
KEYS = sorted((set(DYNAMIC) | POOLS.keys() | ALIASES.keys()) - {"", "ты"}, key=len, reverse=True)
QUESTION = re.compile(r"\b(?:" + "|".join(map(re.escape, KEYS)) + r")\b")
WEIGHTS = (700, 200, 80, 19, 1)


def parse(question: str):
    question = " ".join(question.split()).strip(" ,.!:")
    options = tuple(
        opt.strip(" ?") for opt in re.split(" или ", question, flags=re.I) if opt.strip(" ?")
    )
    if len(options) >= 2:
        return "или", options
    text = re.sub(r"\s*,\s*", ", ", question.lower())
    if re.search(r"\bда\??$", text):
        return "да", ("пизда!" if text.endswith("?") else "пизда",)
    match = QUESTION.search(text)
    if match:
        key = match.group()
        return ALIASES.get(key, key), ()
    return ("ты" if re.search(r"\bты\b", text) else ""), ()


def fingerprint(line):
    return hashlib.sha256(line.encode()).hexdigest()


def tiers(lines):
    # The last ten lines are hand-ordered by increasing rarity.
    return (lines[:-10], lines[-10:-6], lines[-6:-3], lines[-3:-1], lines[-1:])


def select_line(lines, recent, *, allow_name=True):
    buckets = [
        [
            line for line in tier
            if (allow_name or "{name}" not in line) and fingerprint(line) not in recent
        ]
        for tier in tiers(lines)
    ]
    weights = [weight if bucket else 0 for bucket, weight in zip(buckets, WEIGHTS)]
    rank = random.choices(range(len(buckets)), weights=weights, k=1)[0]
    line = random.choice(buckets[rank])
    return fingerprint(line), line


def choose(category, options, recent, participants):
    if category == "или":
        templates = [line for line in CHOICE_PHRASES if fingerprint(line) not in recent]
        line = random.choice(templates)
        return fingerprint(line), line.format(random.choice(options))
    if category in DYNAMIC:
        result = dynamic_response(category, allowed=lambda text: fingerprint(text) not in recent)
        return fingerprint(result), result
    if category == "да" and fingerprint("да") not in recent:
        return fingerprint("да"), options[0]
    if category == "кто из нас" and not participants:
        return fingerprint("private"), "В беседе пока не вижу других мужиков, buddy. Кого мне выбирать?"
    key, text = select_line(POOLS.get(category, POOLS[""]), recent, allow_name=bool(participants))
    if "{name}" in text:
        text = text.format(name=random.choice(participants))
    return key, text


PERSONALIZED = {
    key for key, lines in POOLS.items()
    if key != "кто из нас" and any("{name}" in line for line in lines)
}


async def answer(repo, chat_id: int, question: str, *, asker=None):
    category, options = parse(question)
    return await draw(
        repo, chat_id, category, partial(choose, category, options),
        asker=asker, handles_only=category in PERSONALIZED,
    )
