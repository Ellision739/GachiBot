from utils.text_utils import dynamic_response


def test_dynamic_answers():
    assert dynamic_response("насколько").endswith("%")
    assert -10 <= int(dynamic_response("сколько")) <= 1500
    assert " в " in dynamic_response("когда")
