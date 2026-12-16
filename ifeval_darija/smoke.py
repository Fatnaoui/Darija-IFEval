"""Two real records, supplied responses, no model calls."""
from .scorer import aggregate, prepare, release_identity, score


def run():
    records = {r['key']: r for r in prepare()}
    results = []
    for key, passing, failing in [(1122, '####', '###'), (1566, 'FAREINSIGHT', 'FareInsight')]:
        good = score(records[key], passing)
        bad = score(records[key], failing)
        for mode in ['strict', 'loose']:
            if not good[mode]['follow_all_instructions'] or bad[mode]['follow_all_instructions']:
                raise ValueError(f'Smoke test failed for sample {key}: {mode}')
        results.append({'key': key, 'passing_response': passing, 'failing_response': failing,
                        'passing_result': good, 'failing_result': bad})
    return {'status': 'passed', 'test_type': 'fixture scorer test; not model quality evaluation',
            'samples_scored': 2, 'model_calls': 0, 'identity': release_identity(), 'samples': results,
            'passing_metrics': aggregate([r['passing_result'] for r in results]),
            'failing_metrics': aggregate([r['failing_result'] for r in results])}
