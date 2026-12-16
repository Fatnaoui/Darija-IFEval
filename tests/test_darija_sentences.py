import pytest
from ifeval_darija.checkers import count_sentences, DarijaNumberOfSentences
from ifeval_darija.checkers import INSTRUCTION_DICT

@pytest.mark.parametrize("text,expected", [
    ("فين مشيتي؟ علاش ما جيتيش؟ شكون كان معاك؟", 3),
    ("واش نتا مزيان؟ أنا مزيان. شكرا بزاف.", 3),
    ("واش نتا مزيان؟أنا مزيان.", 2),          # no space after ؟
    ("واش كتعرف Python؟ Python زوينة.", 2),
    ("شنو سميتك؟", 1),
    ("How are you? I am fine. Thanks a lot!", 3),  # English unchanged
])
def test_count_sentences(text, expected):
    assert count_sentences(text) == expected

def test_mixed_question_marks():
    assert count_sentences("واش جيتي? فين كنتي؟ مرحبا.") == 3

def test_checker_less_than():
    c = DarijaNumberOfSentences("x"); c.build_description(num_sentences=3, relation="less than")
    assert c.check_following("فين مشيتي؟ علاش ما جيتيش؟ شكون كان معاك؟") is False

def test_empty_response():
    c = DarijaNumberOfSentences("x"); c.build_description(num_sentences=1, relation="at least")
    assert c.check_following("") is False

def test_registered():
    assert INSTRUCTION_DICT["length_constraints:number_sentences"] is DarijaNumberOfSentences


from ifeval_darija.upstream.instructions_util import count_sentences as upstream_count


def test_double_question_mark_not_over_counted():
    assert count_sentences("فين؟؟ شنو") == upstream_count("فين?? شنو")


def test_question_mark_forms_alike_without_space():
    assert count_sentences("واش جيتي?أنا مزيان") == 2
    assert count_sentences("واش جيتي؟أنا مزيان") == 2


def test_english_no_space_question_unchanged():
    assert count_sentences("How are you?I am fine.") == upstream_count("How are you?I am fine.")


def test_empty_and_blank():
    assert count_sentences("") == 0
    assert count_sentences("   ") == 0


@pytest.mark.parametrize("text", [
    "فين مشيتي؟» رجع.",
    "«فين مشيتي؟» «رجع.»",
])
def test_guillemets_after_sentence_end(text):
    assert count_sentences(text) == 2


def test_arabic_comma_after_question_mark_gets_no_space():
    from ifeval_darija.checkers import normalize_question_marks
    from ifeval_darija.upstream import instructions_util
    assert normalize_question_marks("فين؟، شنو") == "فين?، شنو"
    assert count_sentences("فين؟، شنو") == instructions_util.count_sentences("فين?، شنو")


def test_overrides_are_exactly_the_changed_classes():
    from ifeval_darija.checkers import DARIJA_OVERRIDES
    from ifeval_darija.upstream.instructions_registry import INSTRUCTION_DICT as UP
    changed = {k for k in INSTRUCTION_DICT if INSTRUCTION_DICT[k] is not UP[k]}
    assert set(DARIJA_OVERRIDES) == changed and len(DARIJA_OVERRIDES) == 7


def test_always_punkt_never_langdetect(monkeypatch):
    # Multi-IF's own NumberOfSentences picks a counter by langdetect (hi/th/zh/ja).
    # The Darija checker must always count with Punkt, whatever language is detected.
    import langdetect
    def boom(*a, **k):
        raise AssertionError("langdetect must not be called")
    monkeypatch.setattr(langdetect, "detect", boom)
    hindi = "मैं ठीक हूँ। तुम कैसे हो। सब ठीक है।"   # Multi-IF's hi split on । gives 3
    assert count_sentences(hindi) == upstream_count(hindi)
    c = DarijaNumberOfSentences("x"); c.build_description(num_sentences=2, relation="less than")
    assert c.check_following(hindi) is (upstream_count(hindi) < 2)
