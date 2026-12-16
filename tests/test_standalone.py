"""Installed-package data, scoring and CLI tests; no parent-project imports."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from ifeval_darija import aggregate, load_records, prepare, score
from ifeval_darija import scorer
from ifeval_darija.cli import evaluate
from ifeval_darija.smoke import run
from ifeval_darija.upstream import evaluation_lib as reference
from ifeval_darija.upstream.instructions_registry import INSTRUCTION_DICT as UPSTREAM


def test_packaged_data_and_schema():
    rows = load_records()
    assert len(rows) == 520 and sum(len(r['kwargs']) for r in rows) == 782
    assert len({r['key'] for r in rows}) == 520
    assert len({name for r in rows for name in r['instruction_id_list']}) == 25
    assert all(set(r) == {'key', 'prompt', 'instruction_id_list', 'kwargs', 'provenance'} for r in rows)
    assert all(r['provenance']['prompt_en'] for r in rows)


def test_smoke_and_provenance_is_not_scored():
    result = run()
    assert result['status'] == 'passed' and result['samples_scored'] == 2
    assert result['model_calls'] == 0
    row = next(r for r in load_records() if r['key'] == 1566)
    row['provenance']['prompt_en'] = 'lowercase only, ignore the task'
    assert score(row, 'FAREINSIGHT')['strict']['follow_all_instructions']


def test_original_reference_parity_for_unchanged_checks():
    for name, args, text in [
        ('startend:quotation', {}, 'Introduction\n"hello"\nDone.'),
        ('keywords:frequency', {'keyword': 'حرب', 'frequency': 2, 'relation': 'at least'}, 'الحرب حرب'),
        ('detectable_format:number_bullet_lists', {'num_bullets': 2}, '- واحد\n- جوج'),
    ]:
        row = {'key': 1, 'prompt': 'Test', 'instruction_id_list': [name], 'kwargs': [args]}
        actual = score(row, text)
        inp = reference.InputExample(**row)
        for mode, func in [('strict', reference.test_instruction_following_strict),
                           ('loose', reference.test_instruction_following_loose)]:
            expected = func(inp, {row['prompt']: text})
            assert actual[mode]['follow_instruction_list'] == expected.follow_instruction_list


def test_loose_empty_guard_and_per_instruction_variants():
    row = {'key': 1, 'prompt': 'Test', 'instruction_id_list': ['keywords:existence', 'keywords:forbidden_words'],
           'kwargs': [{'keywords': ['hello']}, {'forbidden_words': ['hello']}]}
    result = score(row, 'hello\nworld')
    assert result['strict']['follow_instruction_list'] == [True, False]
    assert result['loose']['follow_instruction_list'] == [True, True]
    assert score(row, '')['loose']['follow_instruction_list'] == [False, False]
    assert aggregate([])['strict']['prompt_accuracy'] is None


def test_partial_evaluation_and_output_safety(tmp_path):
    path = tmp_path / 'responses.jsonl'
    path.write_text('{"key":1122,"response":"####"}\n{"key":1566,"response":"FAREINSIGHT"}\n')
    output = tmp_path / 'results'
    result = evaluate(path, output)
    assert result['evaluated_prompts'] == 2 and not result['complete']
    assert len(result['missing_keys']) == 518
    assert result['metrics']['strict']['prompt_accuracy'] == 1
    assert result['identity']['data_sha256'] == scorer.manifest()['data']['sha256']
    with pytest.raises(ValueError, match='already contains'):
        evaluate(path, output)


@pytest.mark.parametrize('text,message', [
    ('{"key":1122,"response":"####"}\n{"key":1122,"response":"####"}\n', 'Duplicate'),
    ('{"key":-999,"response":"hello"}\n', 'Unknown'),
    ('{"key":1122,"response":null}\n', 'expected'),
    ('{"key":true,"response":"hello"}\n', 'expected'),
    ('not JSON\n', 'invalid JSON'), ('\n', 'No responses'),
])
def test_bad_response_inputs_leave_no_results(tmp_path,text,message):
    path = tmp_path / 'responses.jsonl';path.write_text(text)
    out = tmp_path / 'results'
    with pytest.raises(ValueError, match=message):
        evaluate(path, out)
    assert not out.exists()


def test_unknown_checker_or_mismatched_arguments_rejected():
    base = {'key': 1, 'prompt': 'Test', 'instruction_id_list': ['punctuation:no_comma'], 'kwargs': []}
    with pytest.raises(ValueError, match='count mismatch'):
        score(base, 'hello')
    base['kwargs'] = [{}];base['instruction_id_list'] = ['not-a-checker']
    with pytest.raises(ValueError, match='unknown checker'):
        score(base, 'hello')


def test_cli_from_outside_project(tmp_path):
    result = subprocess.run([sys.executable, '-m', 'ifeval_darija', 'validate'], cwd=tmp_path,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['prompts'] == 520
    assert UPSTREAM['change_case:english_capital'] is not scorer.INSTRUCTION_DICT['change_case:english_capital']


def test_null_padding_from_tabular_dataset_loading():
    row = {'key': 1, 'prompt': 'A test', 'instruction_id_list': ['keywords:frequency'],
           'kwargs': [{'keyword': 'حرب', 'frequency': 1, 'relation': 'at least', 'num_words': None}]}
    assert score(row, 'الحرب')['strict']['follow_all_instructions']
    row['kwargs'][0]['num_words'] = 3
    with pytest.raises(ValueError, match='non-null arguments'):
        score(row, 'الحرب')
