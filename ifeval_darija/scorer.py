"""Self-contained strict/loose evaluation using the bundled Darija registry."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import threading

from langdetect import DetectorFactory

from .checkers import INSTRUCTION_DICT, count_sentences

ROOT = Path(__file__).resolve().parent
_LOCK = threading.RLock()


def manifest():
    return json.loads((ROOT / 'manifest.json').read_text())


def configured_arguments(checker, values):
    """Accept null padding introduced when tabular loaders unify argument schemas."""
    allowed = set(checker.get_instruction_args_keys() or [])
    clean = {k: v for k, v in values.items() if v is not None}
    if set(clean) != allowed:
        raise ValueError(f'requires exactly these non-null arguments: {sorted(allowed)}')
    return clean


def validate_record(row):
    if not isinstance(row, dict) or type(row.get('key')) is not int:
        raise ValueError('Each record needs an integer key')
    key = row['key']
    if not isinstance(row.get('prompt'), str) or not row['prompt'].strip():
        raise ValueError(f'{key}: prompt must be nonempty text')
    ids, args = row.get('instruction_id_list'), row.get('kwargs')
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise ValueError(f'{key}: instruction_id_list must be a nonempty list of IDs')
    if not isinstance(args, list) or len(ids) != len(args):
        raise ValueError(f'{key}: instruction/kwargs count mismatch')
    for name, values in zip(ids, args):
        if name not in INSTRUCTION_DICT or not isinstance(values, dict):
            raise ValueError(f'{key}: unknown checker or invalid arguments: {name}')
        checker = INSTRUCTION_DICT[name](name)
        try:
            checker.build_description(**configured_arguments(checker, values))
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f'{key}: invalid {name} configuration: {exc}') from exc


def load_records():
    """Load the packaged, hash-verified 520-row reviewed snapshot."""
    info = manifest()
    raw = (ROOT / info['data']['records']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != info['data']['sha256']:
        raise ValueError('Bundled dataset hash differs from the release manifest')
    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if len(records) != info['data']['count'] or len({r['key'] for r in records}) != len(records):
        raise ValueError('Invalid dataset count or duplicate keys')
    for row in records:
        if set(row) != {'key', 'prompt', 'instruction_id_list', 'kwargs', 'provenance'}:
            raise ValueError(f"Unexpected record fields: {row.get('key')}")
        provenance = row['provenance']
        if not isinstance(provenance, dict) or not isinstance(provenance.get('prompt_en'), str) or not provenance['prompt_en'].strip():
            raise ValueError(f"Missing English prompt provenance: {row['key']}")
        validate_record(row)
    if sum(len(r['instruction_id_list']) for r in records) != info['data']['instruction_instances']:
        raise ValueError('Instruction count differs from the release manifest')
    return records


def prepare():
    """Check bundled data and Punkt before evaluating any supplied responses."""
    try:
        count_sentences('First sentence. Second sentence.')
    except LookupError as exc:
        raise ValueError('NLTK Punkt is missing. Run: python -m nltk.downloader punkt') from exc
    return load_records()


def response_variants(response):
    """The eight original IFEval variants, independent of language/checker type."""
    lines = response.split('\n')
    trimmed = ['\n'.join(lines[1:]).strip(), '\n'.join(lines[:-1]).strip(),
               '\n'.join(lines[1:-1]).strip()]
    return [response, response.replace('*', ''), *trimmed,
            *(text.replace('*', '') for text in trimmed)]


def score(row, response):
    """Score a response. English provenance is never passed to a checker."""
    if not isinstance(response, str):
        raise ValueError('Model response must be text')
    validate_record(row)
    with _LOCK:
        random.seed(0)
        DetectorFactory.seed = 0
        variants = response_variants(response)
        strict, loose = [], []
        for name, kwargs in zip(row['instruction_id_list'], row['kwargs']):
            checker = INSTRUCTION_DICT[name](name)
            checker.build_description(**configured_arguments(checker, kwargs))
            args = checker.get_instruction_args()
            if args and 'prompt' in args:
                checker.build_description(prompt=row['prompt'])
            strict.append(bool(response.strip()) and checker.check_following(response))
            loose.append(any(text.strip() and checker.check_following(text) for text in variants))
        return {mode: {'instruction_id_list': row['instruction_id_list'], 'prompt': row['prompt'],
                       'response': response, 'follow_instruction_list': passed,
                       'follow_all_instructions': all(passed)}
                for mode, passed in [('strict', strict), ('loose', loose)]}


def release_identity():
    """Identify data, all scoring code and installed checker dependencies."""
    return {'release': manifest()['version'], 'data_sha256': manifest()['data']['sha256'],
            'code_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in sorted(ROOT.rglob('*.py'))},
            'dependencies': {name: importlib.metadata.version(name)
                             for name in ['nltk', 'langdetect', 'immutabledict', 'absl-py', 'httpx', 'python-dotenv']},
            'langdetect_seed': 0}


def aggregate(scored):
    result = {}
    for mode in ('strict', 'loose'):
        outputs = [item[mode] for item in scored]
        total = sum(len(item['follow_instruction_list']) for item in outputs)
        by_instruction = {}
        for item in outputs:
            for name, passed in zip(item['instruction_id_list'], item['follow_instruction_list']):
                counter = by_instruction.setdefault(name, {'correct': 0, 'total': 0})
                counter['correct'] += int(passed)
                counter['total'] += 1
        result[mode] = {
            'prompts': len(outputs), 'instructions': total,
            'prompt_accuracy': sum(item['follow_all_instructions'] for item in outputs) / len(outputs) if outputs else None,
            'instruction_accuracy': sum(sum(item['follow_instruction_list']) for item in outputs) / total if total else None,
            'by_instruction': {name: {**counts, 'accuracy': counts['correct'] / counts['total']}
                               for name, counts in sorted(by_instruction.items())},
        }
    return result
