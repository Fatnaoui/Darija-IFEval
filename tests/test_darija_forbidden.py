import pytest
from ifeval_darija.checkers import DarijaForbiddenWords, INSTRUCTION_DICT
from ifeval_darija.upstream.instructions import ForbiddenWords as EnglishForbiddenWords


def check(text, words):
    checker = DarijaForbiddenWords('keywords:forbidden_words')
    checker.build_description(forbidden_words=words)
    return checker.check_following(text)


@pytest.mark.parametrize('text', ['حرب', 'هادي حرب.', 'حرب،', '،حرب', '(حرب)', 'حرب-سلام'])
def test_exact_arabic_word_with_punctuation_is_forbidden(text):
    assert check(text, ['حرب']) is False


@pytest.mark.parametrize('text', ['الحرب', 'بالحرب', 'للحرب', 'والحرب', 'حربهم', 'حربي', 'المحاربة'])
def test_unlisted_attached_or_derived_forms_are_allowed(text):
    assert check(text, ['حرب']) is True


@pytest.mark.parametrize('text', ['كتابة كلمات تعزية', 'نكتب كلمات مزيانة', 'ومات', 'ماتت'])
def test_forbidden_mat_does_not_match_unrelated_or_unlisted_forms(text):
    assert check(text, ['مات']) is True


@pytest.mark.parametrize('text', ['ورد', 'برد'])
def test_other_prefix_like_collisions_are_allowed(text):
    assert check(text, ['رد']) is True


def test_original_false_positive_and_actual_word_are_distinguished():
    assert check('نكتب كلمات تعزية.', ['مات', 'غرق']) is True
    assert check('قال بلي مات.', ['مات', 'غرق']) is False
    assert check('قال بلي غرق.', ['مات', 'غرق']) is False


def test_article_is_part_of_listed_form():
    assert check('الحرب', ['الحرب']) is False
    assert check('حرب', ['الحرب']) is True


def test_additional_forms_must_be_explicitly_listed():
    assert check('بالحرب', ['حرب']) is True
    assert check('بالحرب', ['حرب', 'الحرب', 'بالحرب']) is False
    assert check('ومات', ['مات', 'ومات']) is False


@pytest.mark.parametrize('text,expected', [('war', False), ('WAR', False), ('war,', False),
    ('war-like', False), ('wars', True), ('warfare', True), ('war_time', True)])
def test_english_boundary_and_case_policy(text, expected):
    assert check(text, ['war']) is expected


@pytest.mark.parametrize('text,word', [('حرب،', 'حرب'), ('الحرب', 'حرب'),
    ('بالحرب', 'حرب'), ('كلمات', 'مات'), ('مات', 'مات'), ('wars', 'war'), ('WAR', 'war')])
def test_matches_upstream_for_plain_words(text, word):
    reference = EnglishForbiddenWords('keywords:forbidden_words')
    reference.build_description(forbidden_words=[word])
    assert check(text, [word]) == reference.check_following(text)


def test_regex_metacharacters_remain_literal():
    assert check('axb', ['a.b']) is True
    assert check('a.b', ['a.b']) is False


def test_phrases_are_literal_and_boundary_delimited():
    assert check('ما تقولش بدل الموعد.', ['بدل الموعد']) is False
    assert check('نبدل الموعد.', ['بدل الموعد']) is True


def test_empty_response_and_registry():
    assert check('', ['حرب']) is True  # the scoring wrapper rejects empty responses
    assert INSTRUCTION_DICT['keywords:forbidden_words'] is DarijaForbiddenWords
