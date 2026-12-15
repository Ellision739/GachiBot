import random
import datetime


def dynamic_response(trigger, *, allowed=lambda value: True):
    """Sample without replacement until a value is outside the recent window."""
    if trigger in ("когда", "во сколько"):
        now = datetime.datetime.now()
        values = range(90 * 24 * 60)

        def render(minutes):
            return (now + datetime.timedelta(minutes=minutes)).strftime("%d.%m.%Y в %H:%M")
    elif trigger == "насколько":
        values = range(101)

        def render(percent):
            return f"На {percent}%"
    elif trigger == "сколько":
        values = range(-10, 1501)
        render = str
    else:
        raise ValueError(trigger)

    # Six distinct candidates guarantee a match against the five recent results.
    return next(value for n in random.sample(values, 6) if allowed(value := render(n)))


def display_name(name: str) -> str:
    """Reserve room for two names and the reply in a Telegram message."""
    if len(name.encode("utf-16-le")) <= 3600:
        return name
    return name.encode("utf-16-le")[:3598].decode("utf-16-le", errors="ignore") + "…"


def chunks(text: str):
    """Split plain text without cutting surrogate pairs."""
    start = units = 0
    for i, char in enumerate(text):
        width = 2 if ord(char) > 0xFFFF else 1
        if units + width > 4096:
            yield text[start:i]
            start, units = i, 0
        units += width
    if start < len(text):
        yield text[start:]
