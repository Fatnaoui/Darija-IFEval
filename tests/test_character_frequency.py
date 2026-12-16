"""Darija character frequency: literal matching and deterministic configuration."""
import pytest
from ifeval_darija.checkers import INSTRUCTION_DICT, DarijaCharacterFrequencyChecker
from ifeval_darija.upstream.instructions_registry import INSTRUCTION_DICT as ENGLISH

@pytest.mark.parametrize('character,text,count', [
    ('#','a#b##c#',4), ('ح','حنا فرحانين',2), ('9','9ach9ach 9',3),
    ('a','aA b',2), ('A','aA b',2), ('*','**x*',3), ('.','a.b.',2),
    ('ا','ا أ إ آ',1), ('ه','ه ة',1), ('ح','حَح',2), ('é','éÉ',1),
])
def test_literal_count_and_boundaries(character,text,count):
    checker=DarijaCharacterFrequencyChecker('keywords:letter_frequency')
    for relation,threshold,expected in [('at least',count,True),('at least',count+1,False),('less than',count,False),('less than',count+1,True)]:
        checker.build_description(letter=character,let_frequency=threshold,let_relation=relation)
        assert checker.check_following(text) is expected
    assert checker.get_instruction_args()['let_frequency']==count+1

@pytest.mark.parametrize('character',[None,'','ab',' ','\n','\t','\u200b','ا\u0654'])
def test_invalid_character_has_no_random_fallback(character):
    checker=DarijaCharacterFrequencyChecker('x')
    with pytest.raises(ValueError):
        checker.build_description(letter=character,let_frequency=4,let_relation='at least')

@pytest.mark.parametrize('frequency,relation',[(None,'at least'),(-1,'at least'),(True,'at least'),(1.5,'at least'),(4,None),(4,'at most')])
def test_invalid_arguments(frequency,relation):
    with pytest.raises(ValueError):
        DarijaCharacterFrequencyChecker('x').build_description(letter='#',let_frequency=frequency,let_relation=relation)

def test_zero_empty_response_and_registry_isolation():
    assert INSTRUCTION_DICT['keywords:letter_frequency'] is DarijaCharacterFrequencyChecker
    assert ENGLISH['keywords:letter_frequency'] is not DarijaCharacterFrequencyChecker
    c=DarijaCharacterFrequencyChecker('x')
    c.build_description(letter='#',let_frequency=0,let_relation='at least')
    assert c.check_following('')
    c.build_description(letter='a',let_frequency=1,let_relation='at least')
    assert not c.check_following('')
