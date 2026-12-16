"""Case-only Darija overrides must never call language detection."""
import pytest
from ifeval_darija.checkers import INSTRUCTION_DICT
from ifeval_darija.upstream.instructions_registry import INSTRUCTION_DICT as ENGLISH

@pytest.mark.parametrize('text,upper,lower',[
 ('FAREINSIGHT',True,False),
 ('HERE IS THE NAMES\n1. NEXORA SYSTEMS\n2. QUANTIX SOLUTIONS\n3. COREBRIDGE TECHNOLOGIES',True,False),
 ('fareinsight',False,True),('Hello',False,False),
 ('مرحبا كيف داير',False,False),('مرحبا HELLO',True,False),('مرحبا hello',False,True),
 ('',False,False),('   ',False,False),('123 !؟',False,False),
 ('HELLO 123!\nWORLD',True,False),('hello 123!\nworld',False,True),
])
def test_case_without_language_detection(monkeypatch,text,upper,lower):
 import langdetect
 def forbidden(*args,**kwargs):
  raise AssertionError('Case-only overrides must not detect language')
 monkeypatch.setattr(langdetect,'detect',forbidden)
 for name,expected in [('english_capital',upper),('english_lowercase',lower)]:
  key='change_case:'+name;c=INSTRUCTION_DICT[key](key)
  assert 'English' not in c.build_description()
  assert c.check_following(text) is expected
  assert ENGLISH[key] is not INSTRUCTION_DICT[key]

def test_english_checker_keeps_language_requirement(monkeypatch):
 import langdetect
 monkeypatch.setattr(langdetect,'detect',lambda text:'de')
 for name,text in [('english_capital','FAREINSIGHT'),('english_lowercase','fareinsight')]:
  key='change_case:'+name;c=ENGLISH[key](key);c.build_description()
  assert c.check_following(text) is False
  assert INSTRUCTION_DICT[key](key).check_following(text) is True
