"""Generate model responses, run the benchmark, or score existing answers."""
import argparse
import json
import re
from pathlib import Path
import sys

from .scorer import aggregate, prepare, release_identity, score


def read_responses(path, records):
    rows, seen = [], set()
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f'Response line {line_no}: invalid JSON') from exc
        if not isinstance(row, dict) or type(row.get('key')) is not int or not isinstance(row.get('response'), str):
            raise ValueError(f'Response line {line_no}: expected integer key and text response')
        key = row['key']
        if key in seen:
            raise ValueError(f'Duplicate response key: {key}')
        if key not in records:
            raise ValueError(f'Unknown response key: {key}')
        seen.add(key)
        rows.append(row)
    if not rows:
        raise ValueError('No responses supplied')
    return rows


def evaluate(responses_path, output):
    records = {row['key']: row for row in prepare()}
    responses = read_responses(responses_path, records)
    if any((output / name).exists() for name in ['scores.jsonl', 'summary.json']):
        raise ValueError('Output already contains results; choose a new --output directory')
    results = [{'key': r['key'], **score(records[r['key']], r['response'])} for r in responses]
    summary = {'complete': len(results) == len(records), 'dataset_prompts': len(records),
               'evaluated_prompts': len(results),
               'missing_keys': sorted(set(records) - {r['key'] for r in responses}),
               'metrics': aggregate(results), 'identity': release_identity()}
    output.mkdir(parents=True, exist_ok=True)
    (output / 'scores.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in results))
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return summary


def run_paths(config_arg, run_name, output_arg):
    config_path = (config_arg or Path('config/config.json')).resolve()
    if config_arg is None and not config_path.exists():
        source_default = Path(__file__).resolve().parents[1] / 'config/config.json'
        if source_default.exists():
            config_path = source_default
    project_root = config_path.parent.parent if config_path.parent.name == 'config' else config_path.parent
    if run_name is None and output_arg is None:
        from .runner import load_config
        run_name = load_config(config_path).get('run_name')
        if run_name is None:
            raise ValueError('Set run_name in config/config.json or provide --run-name / --output')
    if run_name is not None:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_name):
            raise ValueError('run-name must contain only letters, digits, underscore or hyphen')
        output = project_root / 'results' / run_name
    else:
        output = output_arg.resolve()
    return config_path, project_root, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('validate', help='Validate the bundled dataset and tokenizer')
    smoke = sub.add_parser('smoke-test', help='Test two real samples with passing/failing fixtures')
    smoke.add_argument('--output', type=Path)
    evaluate_parser = sub.add_parser('evaluate', help='Score a response JSONL containing key and response')
    evaluate_parser.add_argument('--responses', type=Path, required=True)
    evaluate_parser.add_argument('--output', type=Path, required=True)
    for command in ['generate', 'run']:
        generator = sub.add_parser(command, help='Generate responses' if command == 'generate' else 'Generate responses and score them')
        generator.add_argument('--config', type=Path, help='Defaults to config/config.json in this project')
        destination = generator.add_mutually_exclusive_group()
        destination.add_argument('--run-name', help='Override run_name from config; save under project results/RUN_NAME')
        destination.add_argument('--output', type=Path, help='Explicit output directory override')
        generator.add_argument('--limit', type=int, help='Generate only the first N dataset prompts')
        generator.add_argument('--validate-only', action='store_true', help='Check config/data without API requests or result files')
    args = parser.parse_args()
    try:
        if args.command in ['generate', 'run']:
            from .runner import execute, load_config, selected_records
            from dotenv import load_dotenv
            config_path, project_root, output = run_paths(args.config, args.run_name, args.output)
            load_dotenv(project_root / '.env', override=False, interpolate=False)
            config = load_config(config_path)
            if args.validate_only:
                rows = selected_records(args.limit)
                result = {'status': 'valid', 'selected_prompts': len(rows), 'model_requests_made': 0,
                          'model_access_tested': False, 'output': str(output),
                          'models': list(config['models']) if 'models' in config else [config['model']]}
            else:
                generation = execute(config, output, args.limit, score_responses=args.command == 'run')
                result = {k: generation[k] for k in ['complete', 'selected_prompts', 'completed_prompts']}
                result['output'] = str(output)
                if 'models' in generation:
                    result['models'] = list(generation['models'])
                    result['prompts_per_model'] = generation['prompts_per_model']
                print(json.dumps(result, ensure_ascii=False))
                return 0 if generation['complete'] else 1
        elif args.command == 'validate':
            rows = prepare()
            result = {'status': 'valid', 'prompts': len(rows),
                      'instructions': sum(len(r['kwargs']) for r in rows), 'model_calls': 0}
        elif args.command == 'smoke-test':
            from .smoke import run
            result = run()
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
            result = {k: result[k] for k in ['status', 'samples_scored', 'model_calls']}
        else:
            summary = evaluate(args.responses, args.output)
            result = {'complete': summary['complete'], 'evaluated_prompts': summary['evaluated_prompts'],
                      'output': str(args.output)}
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except KeyboardInterrupt:
        print('Interrupted. Saved responses are preserved; rerun the same command to resume.', file=sys.stderr)
        return 130
    except (ValueError, KeyError, OSError) as exc:
        print(f'IfevalDarija: {exc}', file=sys.stderr)
        return 1
