import random
import re

from strings import phrases
from utils.text_utils import dynamic_response

DYNAMIC = ("во сколько", "когда", "насколько", "сколько")
KEYS = sorted(set(DYNAMIC) | (set(phrases.SHAR_PHRASES) - {""}), key=len, reverse=True)
QUESTION = re.compile(r"\b(?:" + "|".join(map(re.escape, KEYS)) + r")\b")


def answer(question: str) -> str:
    question = " ".join(question.lower().split()).lstrip(",.!: ")
    options = [opt.strip(" ?") for opt in question.split(" или ") if opt.strip(" ?")]
    if len(options) >= 2:
        return random.choice(phrases.CHOICE_PHRASES).format(random.choice(options))
    if re.search(r"\bда\??$", question):
        return "пизда!" if question.endswith("?") else "пизда"
    match = QUESTION.search(question)
    key = match.group() if match else ""
    if key in DYNAMIC:
        return dynamic_response(key)
    if key == "чей" and random.random() < 0.5:
        person = random.choice(phrases.SHAR_PHRASES["кто"])
        return random.choice(
            [
                f"Обладатель — {person}",
                f"Это принадлежит {person}",
                f"Хозяин этого — {person}",
                f"Собственность {person}",
            ]
        )
    return random.choice(phrases.SHAR_PHRASES[key])
