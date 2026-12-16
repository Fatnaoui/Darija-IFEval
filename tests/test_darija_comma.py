import pytest
from ifeval_darija.checkers import DarijaCommaChecker
from ifeval_darija.checkers import INSTRUCTION_DICT

def check(text):
    c = DarijaCommaChecker("x"); c.build_description()
    return c.check_following(text)

@pytest.mark.parametrize("text,expected", [
    ("مشيت للسوق، شريت الخبز", False),
    ("مشيت للسوق ورجعت", True),
    ("مشيت للسوق؛ شريت الخبز", True),   # a semicolon is not a comma
    ("one, two", False),                  # English unchanged
    ("one two", True),
])
def test_commas(text, expected):
    assert check(text) is expected

def test_mixed_commas():
    assert check("واحد, جوج، تلاتة") is False

def test_empty_response():
    assert check("") is True

def test_registered():
    assert INSTRUCTION_DICT["punctuation:no_comma"] is DarijaCommaChecker
