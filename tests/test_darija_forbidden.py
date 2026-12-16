import pytest
from ifeval_darija.checkers import DarijaForbiddenWords
from ifeval_darija.checkers import INSTRUCTION_DICT

def check(text, words):
    c = DarijaForbiddenWords("x"); c.build_description(forbidden_words=words)
    return c.check_following(text)

@pytest.mark.parametrize("text", [
    "هادشي على اقتصاد", "هادشي على الاقتصاد", "هادشي على والاقتصاد",
    "هادشي فالاقتصاد", "هادشي بالاقتصاد", "هادشي للاقتصاد",
    "هادشي على اقتصادهم", "وباقتصادنا",
])
def test_prefixed_and_suffixed_forms_are_caught(text):
    assert check(text, ["اقتصاد"]) is False

def test_article_in_kwarg_value():  # a value stored with ال also catches the bare and ل-forms
    assert check("هادشي للحرب", ["الحرب"]) is False
    assert check("هادشي حرب", ["الحرب"]) is False

def test_suffix_ya_is_caught():  # accepted over-match: حربي is also "my war"
    assert check("السلاح الحربي", ["حرب"]) is False

def test_infix_not_caught():
    assert check("المحاربة صعيبة", ["حرب"]) is True

def test_clean_text_passes():
    assert check("هادشي على السياسة", ["اقتصاد"]) is True

def test_english_unchanged():
    assert check("The economy grew.", ["economy"]) is False
    assert check("Economies grew.", ["economy"]) is True   # upstream \b parity

def test_regex_characters_are_literal():
    assert check("axb", ["a.b"]) is True

def test_empty_response():
    assert check("", ["اقتصاد"]) is True

def test_registered():
    assert INSTRUCTION_DICT["keywords:forbidden_words"] is DarijaForbiddenWords


@pytest.mark.parametrize("text,word", [
    ("هادي قصتها", "قصة"), ("هادشي كتابو", "كتاب"),
    ("هادشي ديالكوم", "ديال"), ("هادشي عالقصة", "قصة"),
])
def test_extra_darija_affixes_not_matched(text, word):  # documented limit, by choice
    assert check(text, [word]) is True
