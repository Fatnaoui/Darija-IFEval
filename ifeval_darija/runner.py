"""Config-based OpenAI-compatible generation with durable, resumable responses."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
import time
from urllib.parse import urlsplit

import httpx

from .scorer import aggregate, manifest, prepare, release_identity, score


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _number(value, label, minimum, maximum=None, integer=False):
    if isinstance(value, bool) or not isinstance(value, int if integer else (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite ' + ('integer' if integer else 'number'))
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f'{label} is outside its supported range')


def _object(value, allowed, label):
    if not isinstance(value, dict):
        raise ValueError(f'{label} must be an object')
    if set(value) - set(allowed):
        raise ValueError(f'Unknown {label} settings: {sorted(set(value) - set(allowed))}')


def load_config(path):
    config = json.loads(Path(path).read_text())
    if not isinstance(config, dict):
        raise ValueError('Config must be an object')
    config = dict(config)
    has_run_name = 'run_name' in config
    run_name = config.pop('run_name', None)
    if has_run_name and (not isinstance(run_name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_name)):
        raise ValueError('run_name must contain only letters, digits, underscore or hyphen')
    result = load_models(config) if 'models' in config else normalize_model(config)
    if has_run_name:
        result['run_name'] = run_name
    return result


def normalize_model(config):
    _object(config, {'base_url', 'model', 'api_key_env', 'generation', 'execution', 'extra_body'}, 'model config')
    for key in ['base_url', 'model']:
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise ValueError(f'{key} must be nonempty text')
    url = urlsplit(config['base_url'])
    if url.scheme not in ['http', 'https'] or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('base_url must be an HTTP(S) API URL without embedded credentials, query or fragment')
    env = config.get('api_key_env')
    if env is not None and (not isinstance(env, str) or not env or not env.replace('_', 'a').isalnum()):
        raise ValueError('api_key_env must be an environment variable name')
    generation = {'temperature': 0, 'top_p': 1, 'max_tokens': 4096, 'seed': 42, **config.get('generation', {})} if isinstance(config.get('generation', {}), dict) else None
    _object(generation, {'temperature', 'top_p', 'max_tokens', 'seed'}, 'generation')
    _number(generation['temperature'], 'temperature', 0, 2)
    _number(generation['top_p'], 'top_p', 0, 1)
    if generation['top_p'] == 0:
        raise ValueError('top_p must be greater than zero')
    _number(generation['max_tokens'], 'max_tokens', 1, integer=True)
    if generation['seed'] is not None:
        _number(generation['seed'], 'seed', 0, integer=True)
    execution = {'concurrency': 1, 'timeout_seconds': 180, 'retries': 2, **config.get('execution', {})} if isinstance(config.get('execution', {}), dict) else None
    _object(execution, {'concurrency', 'timeout_seconds', 'retries'}, 'execution')
    _number(execution['concurrency'], 'concurrency', 1, 32, integer=True)
    _number(execution['timeout_seconds'], 'timeout_seconds', 0.001)
    _number(execution['retries'], 'retries', 0, 10, integer=True)
    extra = config.get('extra_body', {})
    if not isinstance(extra, dict) or set(extra) & {'model', 'messages', 'stream', 'n', *generation}:
        raise ValueError('extra_body must be an object without reserved request fields')
    return {'base_url': config['base_url'].rstrip('/'), 'model': config['model'],
            'api_key_env': env, 'generation': generation, 'execution': execution, 'extra_body': extra}


def load_models(config):
    _object(config, {'models', 'generation', 'execution', 'extra_body'}, 'multi-model config')
    if not isinstance(config['models'], dict) or not config['models']:
        raise ValueError('models must be a nonempty object of named models')
    for field in ['generation', 'execution', 'extra_body']:
        if field in config and not isinstance(config[field], dict):
            raise ValueError(f'{field} must be an object')
    selected = {}
    for name, model in config['models'].items():
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', name):
            raise ValueError('Model aliases must contain only letters, digits, underscore or hyphen')
        _object(model, {'enabled', 'base_url', 'model', 'api_key_env', 'generation', 'execution', 'extra_body'}, 'model')
        enabled = model.get('enabled', True)
        if type(enabled) is not bool:
            raise ValueError(f'{name}: enabled must be true or false')
        settings = {k: v for k, v in model.items() if k != 'enabled'}
        for field in ['generation', 'execution', 'extra_body']:
            if not isinstance(settings.get(field, {}), dict):
                raise ValueError(f'{name}: {field} must be an object')
            settings[field] = {**config.get(field, {}), **settings.get(field, {})}
        normalized = normalize_model(settings)
        if enabled:
            selected[name] = normalized
    if not selected:
        raise ValueError('Enable at least one model')
    return {'models': selected}


def execute_models(config, output, limit, *, score_responses):
    records = selected_records(limit)
    settings = {name: {k: v for k, v in model.items() if k != 'execution'}
                for name, model in config['models'].items()}
    identity = release_identity()
    metadata = {'models': settings, 'identity': identity, 'selected_keys': [r['key'] for r in records]}
    metadata['fingerprint'] = digest(metadata)
    # Validate every credential and existing child fingerprint before any API request.
    for name, model in config['models'].items():
        env = model['api_key_env']
        if env and not os.environ.get(env):
            raise ValueError(f'{name}: missing credential environment variable: {env}')
    with output_lock(output):
        suite = output / 'suite.json'
        if suite.exists():
            if json.loads(suite.read_text()) != metadata:
                raise ValueError('Resume refused: selected models, settings, data, selection or code changed. Choose a new output directory')
        elif any((output / name).exists() for name in ['run.json', 'responses.jsonl', 'summary.json', 'generation.json']):
            raise ValueError('Output belongs to a different run; choose a new output directory')
        for name in config['models']:
            child = output / name
            if child.exists() and not (child / 'run.json').exists() and any(child.iterdir()):
                raise ValueError(f'{name}: output contains files without run metadata')
            if (child / 'run.json').exists():
                old = json.loads((child / 'run.json').read_text())
                if old.get('settings') != settings[name] or old.get('identity') != identity or old.get('selected_keys') != metadata['selected_keys']:
                    raise ValueError(f'{name}: Resume refused for incompatible model run')
        atomic_json(suite, metadata)
        results = {}
        for name, model in config['models'].items():
            print(json.dumps({'model_alias': name, 'model': model['model']}), file=sys.stderr, flush=True)
            generation = _execute_model(model, output / name, limit, score_responses=score_responses)
            results[name] = json.loads((output / name / 'summary.json').read_text()) if score_responses else generation
        total = {'complete': all(r['complete'] for r in results.values()),
                 'prompts_per_model': len(records), 'selected_prompts': len(records) * len(results),
                 'completed_prompts': sum(r['completed_prompts'] for r in results.values()),
                 'models': results, 'identity': identity}
        atomic_json(output / ('summary.json' if score_responses else 'generation.json'), total)
        return total


def execute(config, output, limit=None, *, score_responses=True):
    if 'models' in config:
        return execute_models(config, output, limit, score_responses=score_responses)
    return _execute_model(config, output, limit, score_responses=score_responses)


def selected_records(limit):
    records = prepare()
    if limit is not None:
        _number(limit, 'limit', 1, len(records), integer=True)
    return records if limit is None else records[:limit]


@contextmanager
def output_lock(output):
    """Hold an OS lock; an interrupted process releases it automatically."""
    output.mkdir(parents=True, exist_ok=True)
    handle = (output / '.run.lock').open('a+b')
    windows = os.name == 'nt'
    try:
        if windows:
            import msvcrt
            handle.seek(0)
            if not handle.read(1):
                handle.write(b'0');handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise ValueError('Another generation run is using this output directory') from None
        else:
            import fcntl
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError('Another generation run is using this output directory') from None
        yield
    finally:
        handle.close()


def atomic_json(path, value):
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('w') as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write('\n');handle.flush();os.fsync(handle.fileno())
    tmp.replace(path)


def append(path, row):
    with path.open('a') as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + '\n')
        handle.flush();os.fsync(handle.fileno())


def read_journal(path, records):
    """Recover only an incomplete final write; reject corrupt or duplicate records."""
    if not path.exists():
        return {}
    raw = path.read_bytes();rows = {};offset = 0
    for i, line in enumerate(raw.splitlines(keepends=True)):
        try:
            row = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            if offset + len(line) == len(raw) and not line.endswith(b'\n'):
                with path.open('r+b') as handle:
                    handle.truncate(offset)
                break
            raise ValueError('Response journal is corrupt; no generation requests were made') from None
        if not isinstance(row, dict) or type(row.get('key')) is not int:
            raise ValueError('Malformed saved response')
        key = row['key']
        if key in rows or key not in records or row.get('input_sha256') != digest(records[key]):
            raise ValueError('Response journal has duplicate/unknown keys or changed input hashes')
        if not isinstance(row.get('response'), str) or row.get('finish_reason') not in ['stop', 'length']:
            raise ValueError('Malformed saved model response')
        rows[key] = row;offset += len(line)
    if rows and path.stat().st_size and not path.read_bytes().endswith(b'\n'):
        with path.open('ab') as handle:
            handle.write(b'\n');handle.flush();os.fsync(handle.fileno())
    return rows


class GenerationError(ValueError):
    """Sanitized local diagnostic, excluding response bodies and credentials."""


def request_response(client, config, row):
    body = {'model': config['model'], 'messages': [{'role': 'user', 'content': row['prompt']}],
            **{k: v for k, v in config['generation'].items() if v is not None}, **config['extra_body']}
    message = 'Generation failed'
    for attempt in range(config['execution']['retries'] + 1):
        retry = True
        try:
            response = client.post(config['base_url'] + '/chat/completions', json=body)
            if response.status_code != 200:
                message = f'Generation returned HTTP {response.status_code}'
                retry = response.status_code in [408, 429] or response.status_code >= 500
            else:
                try:
                    data = response.json();choice = data['choices'][0]
                    content = choice['message']['content'];finish = choice['finish_reason']
                    if not isinstance(content, str) or finish not in ['stop', 'length']:
                        raise ValueError('Non-text or incomplete response')
                    usage = data.get('usage', {})
                    return {'key': row['key'], 'input_sha256': digest(row), 'response': content,
                            'finish_reason': finish, 'usage': usage if isinstance(usage, dict) else {}}
                except (ValueError, KeyError, IndexError, TypeError):
                    message = 'Server returned an invalid chat completion';retry = False
        except httpx.TransportError:
            message = 'Generation connection or timeout failed'
        if not retry or attempt == config['execution']['retries']:
            break
        time.sleep(min(2 ** attempt, 4))
    raise GenerationError(message)


def _execute_model(config, output, limit=None, *, score_responses=True):
    """Generate missing answers and optionally score them under a single run lock."""
    records = selected_records(limit)
    token = os.environ.get(config['api_key_env'], '') if config['api_key_env'] else ''
    if config['api_key_env'] and not token:
        raise ValueError(f"Missing credential environment variable: {config['api_key_env']}")
    identity = release_identity()
    # API values and execution tuning are not secrets; only the variable name is saved.
    settings = {k: v for k, v in config.items() if k not in ['execution', 'run_name']}
    metadata = {'schema_version': 1, 'settings': settings, 'identity': identity,
                'selected_keys': [r['key'] for r in records], 'selected_inputs_sha256': digest(records)}
    metadata['fingerprint'] = digest(metadata)
    expected = {r['key']: r for r in records}
    with output_lock(output):
        run_path = output / 'run.json';journal = output / 'responses.jsonl'
        if run_path.exists():
            if json.loads(run_path.read_text()) != metadata:
                raise ValueError('Resume refused: model, generation, sample selection, dataset or scoring code changed. Choose a new output directory')
        else:
            if any((output / name).exists() for name in ['responses.jsonl', 'scores.jsonl', 'summary.json', 'generation.json']):
                raise ValueError('Output contains files without matching run metadata; choose a new output directory')
            atomic_json(run_path, metadata)
        completed = read_journal(journal, expected)
        pending = [r for r in records if r['key'] not in completed]
        errors = []
        if pending:
            headers = {'Authorization': 'Bearer ' + token} if token else {}
            with httpx.Client(headers=headers, timeout=config['execution']['timeout_seconds'],
                              follow_redirects=False, trust_env=False) as client:
                width = config['execution']['concurrency']
                with ThreadPoolExecutor(max_workers=width) as pool:
                    for start in range(0, len(pending), width):
                        futures = {pool.submit(request_response, client, config, row): row for row in pending[start:start + width]}
                        for future in as_completed(futures):
                            row = futures[future]
                            try:
                                answer = future.result()
                                append(journal, answer);completed[row['key']] = answer
                            except GenerationError as exc:
                                error = {'key': row['key'], 'message': str(exc)}
                                append(output / 'errors.jsonl', error);errors.append(error)
                            print(json.dumps({'key': row['key'], 'completed': len(completed), 'expected': len(records), 'failed_this_attempt': len(errors)}), file=sys.stderr, flush=True)
        generation = {'complete': len(completed) == len(records), 'dataset_prompts': manifest()['data']['count'],
                      'selected_prompts': len(records), 'completed_prompts': len(completed),
                      'missing_keys': [r['key'] for r in records if r['key'] not in completed],
                      'failed_this_attempt': errors, 'identity': identity,
                      'length_limited_responses': sum(r['finish_reason'] == 'length' for r in completed.values())}
        atomic_json(output / 'generation.json', generation)
        if score_responses:
            scored = [{'key': row['key'], **score(row, completed[row['key']]['response'])}
                      for row in records if row['key'] in completed]
            atomic_json(output / 'summary.json', {**generation, 'metrics': aggregate(scored),
                                                 'full_dataset_complete': len(completed) == generation['dataset_prompts']})
            temporary = output / 'scores.jsonl.tmp'
            with temporary.open('w') as handle:
                for row in scored:
                    handle.write(json.dumps(row, ensure_ascii=False) + '\n')
                handle.flush();os.fsync(handle.fileno())
            temporary.replace(output / 'scores.jsonl')
        return generation

