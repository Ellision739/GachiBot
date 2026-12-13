from services.ball import answer
from strings.phrases import SHAR_PHRASES


def test_questions():
    assert " в " in answer("когда?")
    assert " в " in answer("во сколько?")
    assert answer("какой?") in SHAR_PHRASES["какой"]
    assert answer("да?") == "пизда!"
    assert answer("откуда?") in SHAR_PHRASES["откуда"]
    assert "чай" in answer("чай или чай?")
