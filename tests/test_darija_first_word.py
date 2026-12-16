import pytest
from ifeval_darija.checkers import DarijaParagraphFirstWordCheck
from ifeval_darija.checkers import INSTRUCTION_DICT

def check(text, first_word):
    c = DarijaParagraphFirstWordCheck("x")
    c.build_description(num_paragraphs=2, nth_paragraph=1, first_word=first_word)
    return c.check_following(text)

@pytest.mark.parametrize("text", [
    "معمار، هو فن البناء.\n\nفقرة تانية.",
    "«معمار» كلمة مزيانة.\n\nفقرة تانية.",
    "معمار؟ آه، المعمار.\n\nفقرة تانية.",
    "معمار؛ فن قديم.\n\nفقرة تانية.",
])
def test_arabic_punctuation_ignored(text):
    assert check(text, "معمار") is True

def test_wrong_word_still_fails():
    assert check("بناء، هو فن.\n\nفقرة تانية.", "معمار") is False

def test_colon_still_fails():  # parity with English: upstream keeps ':'
    assert check("معمار: فن البناء.\n\nفقرة تانية.", "معمار") is False

def test_english_unchanged():
    assert check("Elm, a tree.\n\nSecond paragraph.", "elm") is True

def test_empty_response():
    assert check("", "معمار") is False

def test_registered():
    assert INSTRUCTION_DICT["length_constraints:nth_paragraph_first_word"] is DarijaParagraphFirstWordCheck
