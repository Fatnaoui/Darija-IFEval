"""Local fake HTTP server verifies generation, resume and scoring without model calls."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

import pytest

from ifeval_darija.cli import main
from ifeval_darija.runner import execute, load_config, output_lock
from ifeval_darija.scorer import load_records


@contextmanager
def server():
    state = {'requests': [], 'fail': set(), 'error_status': 503}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            state['requests'].append({'path': self.path, 'payload': payload,
                                      'authorization': self.headers.get('Authorization')})
            number = len(state['requests'])
            status = state['error_status'] if number in state['fail'] else 200
            data = {'error': 'provider body must not be copied into output'} if status != 200 else {
                'model': payload['model'], 'choices': [{'message': {'content': 'جواب تجريبي'},
                                                       'finish_reason': 'stop'}],
                'usage': {'completion_tokens': 4}}
            raw = json.dumps(data).encode()
            self.send_response(status);self.send_header('Content-Length', str(len(raw)))
            self.end_headers();self.wfile.write(raw)
    http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True);thread.start()
    try:
        yield f'http://127.0.0.1:{http.server_port}/v1', state
    finally:
        http.shutdown();http.server_close();thread.join()


def config_file(tmp_path, url):
    path = tmp_path / 'model.json'
    path.write_text(json.dumps({'base_url': url, 'model': 'fixture-model',
                               'execution': {'concurrency': 1, 'retries': 0}}))
    return path


def test_two_sample_run_and_resume_without_new_requests(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));output = tmp_path / 'run'
        result = execute(config, output, limit=2)
        assert result['complete'] and result['completed_prompts'] == 2
        assert len(state['requests']) == 2
        rows = load_records()[:2]
        for request, row in zip(state['requests'], rows):
            assert request['path'] == '/v1/chat/completions'
            assert request['payload']['messages'] == [{'role': 'user', 'content': row['prompt']}]
            assert request['payload']['temperature'] == 0 and request['payload']['max_tokens'] == 4096
            assert 'kwargs' not in request['payload'] and 'provenance' not in request['payload']
        summary = json.loads((output / 'summary.json').read_text())
        assert summary['metrics']['strict']['prompts'] == 2
        assert summary['complete'] and not summary['full_dataset_complete']
        execute(config, output, limit=2)
        assert len(state['requests']) == 2


def test_generate_then_run_scores_without_regeneration(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));output = tmp_path / 'run'
        execute(config, output, limit=2, score_responses=False)
        assert (output / 'responses.jsonl').exists() and not (output / 'scores.jsonl').exists()
        execute(config, output, limit=2)
        assert len(state['requests']) == 2 and (output / 'scores.jsonl').exists()


def test_failed_response_remains_missing_and_is_retried_on_resume(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));output = tmp_path / 'run'
        state['fail'] = {2}
        first = execute(config, output, limit=2)
        assert not first['complete'] and len(first['missing_keys']) == 1
        assert 'provider body' not in (output / 'errors.jsonl').read_text()
        second = execute(config, output, limit=2)
        assert second['complete'] and len(state['requests']) == 3
        assert len((output / 'responses.jsonl').read_text().splitlines()) == 2


@pytest.mark.parametrize('field,value', [('model','changed'),('limit',1),('generation',{'temperature':1})])
def test_resume_refuses_incompatible_settings_without_requests(tmp_path,field,value):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));output = tmp_path / 'run'
        execute(config, output, limit=2)
        limit = value if field == 'limit' else 2
        if field == 'generation':config[field].update(value)
        elif field != 'limit':config[field] = value
        with pytest.raises(ValueError, match='Resume refused'):
            execute(config, output, limit=limit)
        assert len(state['requests']) == 2


def test_torn_last_write_and_duplicate_journal(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));output = tmp_path / 'run'
        execute(config, output, limit=2)
        journal = output / 'responses.jsonl'
        with journal.open('ab') as handle:handle.write(b'{"key":')
        execute(config, output, limit=2)
        assert len(state['requests']) == 2
        journal.write_bytes(journal.read_bytes() * 2)
        with pytest.raises(ValueError, match='duplicate'):
            execute(config, output, limit=2)
        assert len(state['requests']) == 2


def test_credentials_only_in_header_and_no_key_in_files(tmp_path, monkeypatch):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url));config['api_key_env'] = 'IFEVAL_TEST_API_KEY'
        with pytest.raises(ValueError, match='Missing credential'):
            execute(config, tmp_path / 'missing', limit=1)
        assert not (tmp_path / 'missing').exists() and not state['requests']
        monkeypatch.setenv('IFEVAL_TEST_API_KEY', 'test-token-never-save')
        execute(config, tmp_path / 'run', limit=1)
        assert state['requests'][0]['authorization'] == 'Bearer test-token-never-save'
        assert all('test-token-never-save' not in p.read_text() for p in (tmp_path / 'run').iterdir() if p.is_file())


def test_cli_validate_only_and_incomplete_run_exit(tmp_path, monkeypatch, capsys):
    with server() as (url, state):
        path = config_file(tmp_path, url);out = tmp_path / 'run'
        args = ['ifeval-darija','run','--config',str(path),'--output',str(out),'--limit','2']
        monkeypatch.setattr('sys.argv',args + ['--validate-only'])
        assert main() == 0 and not out.exists() and not state['requests']
        capsys.readouterr();state['fail'] = {1,2}
        monkeypatch.setattr('sys.argv',args)
        assert main() == 1
        assert not json.loads(capsys.readouterr().out)['complete']


def test_output_lock_and_orphan_results_guard(tmp_path):
    with server() as (url,state):
        config = load_config(config_file(tmp_path,url));out=tmp_path/'run'
        with output_lock(out):
            with pytest.raises(ValueError, match='Another generation'):
                execute(config,out,limit=1)
        (out/'responses.jsonl').write_text('{}\n')
        with pytest.raises(ValueError,match='without matching run metadata'):
            execute(config,out,limit=1)
        assert not state['requests']


@pytest.mark.parametrize('update',[
 {'api_key':'not-allowed'}, {'base_url':'https://secret:token@example.com/v1'},
 {'generation':{'typo':1}}, {'generation':{'max_tokens':0}},
 {'execution':{'concurrency':0}}, {'execution':{'retries':-1}},
 {'extra_body':{'messages':[]}}, {'execution':None}, {'generation':None},
])
def test_invalid_config_rejected(tmp_path,update):
    path=config_file(tmp_path,'http://localhost:1/v1')
    data=json.loads(path.read_text());data.update(update);path.write_text(json.dumps(data))
    with pytest.raises(ValueError):load_config(path)


def test_concurrency_extra_parameters_and_optional_seed(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url))
        config['execution']['concurrency'] = 2
        config['generation']['seed'] = None
        config['extra_body'] = {'chat_template_kwargs': {'enable_thinking': False}}
        result = execute(config, tmp_path/'run', limit=2)
        assert result['complete'] and len(state['requests']) == 2
        for request in state['requests']:
            assert 'seed' not in request['payload']
            assert request['payload']['chat_template_kwargs'] == {'enable_thinking': False}


def test_transient_retry_and_length_metadata(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path, url))
        config['execution']['retries'] = 1;state['fail'] = {1}
        result = execute(config, tmp_path/'run', limit=1)
        assert result['complete'] and len(state['requests']) == 2
        assert len((tmp_path/'run/responses.jsonl').read_text().splitlines()) == 1


def test_permanent_error_is_not_retried(tmp_path):
    with server() as (url, state):
        config = load_config(config_file(tmp_path,url))
        config['execution']['retries'] = 2;state['fail'] = {1};state['error_status'] = 401
        result = execute(config,tmp_path/'run',limit=1)
        assert not result['complete'] and len(state['requests']) == 1


def multiple_config(tmp_path,url):
    path=tmp_path/'config.json'
    path.write_text(json.dumps({'models':{
        'first':{'enabled':True,'base_url':url,'model':'fixture-a'},
        'second':{'enabled':True,'base_url':url,'model':'fixture-b','generation':{'max_tokens':99}},
        'disabled':{'enabled':False,'base_url':url,'model':'do-not-request'}},
        'generation':{'max_tokens':32},'execution':{'retries':0,'concurrency':1}}))
    return path


def test_multiple_models_outputs_defaults_and_independent_resume(tmp_path):
    with server() as (url,state):
        config=load_config(multiple_config(tmp_path,url));out=tmp_path/'comparison'
        result=execute(config,out,limit=2)
        assert result['complete'] and result['selected_prompts']==4 and result['completed_prompts']==4
        assert result['prompts_per_model']==2 and set(result['models'])=={'first','second'}
        assert [r['payload']['model'] for r in state['requests']]==['fixture-a','fixture-a','fixture-b','fixture-b']
        assert [r['payload']['max_tokens'] for r in state['requests']]==[32,32,99,99]
        for name in ['first','second']:
            assert len((out/name/'responses.jsonl').read_text().splitlines())==2
            assert json.loads((out/name/'summary.json').read_text())['metrics']['strict']['prompts']==2
        assert not (out/'disabled').exists()
        assert set(json.loads((out/'summary.json').read_text())['models'])=={'first','second'}
        execute(config,out,limit=2)
        assert len(state['requests'])==4


def test_multiple_models_generate_then_score(tmp_path):
    with server() as (url,state):
        config=load_config(multiple_config(tmp_path,url));out=tmp_path/'comparison'
        execute(config,out,limit=1,score_responses=False)
        assert (out/'generation.json').exists() and not (out/'summary.json').exists()
        execute(config,out,limit=1)
        assert len(state['requests'])==2 and (out/'summary.json').exists()


def test_multi_model_credentials_and_changed_selection_preflight(tmp_path):
    with server() as (url,state):
        config=load_config(multiple_config(tmp_path,url));out=tmp_path/'comparison'
        config['models']['second']['api_key_env']='IFEVAL_TEST_NONEXISTENT_MULTI_TOKEN'
        with pytest.raises(ValueError,match='missing credential'):
            execute(config,out,limit=1)
        assert not state['requests'] and not out.exists()
        config['models']['second']['api_key_env']=None
        execute(config,out,limit=1)
        changed={'models':{'first':config['models']['first']}}
        with pytest.raises(ValueError,match='Resume refused'):
            execute(changed,out,limit=1)
        assert len(state['requests'])==2


@pytest.mark.parametrize('models',[
 {}, {'../bad':{'base_url':'http://localhost:1/v1','model':'x'}},
 {'a':{'enabled':False,'base_url':'http://localhost:1/v1','model':'x'}},
 {'a':{'enabled':'yes','base_url':'http://localhost:1/v1','model':'x'}},
])
def test_invalid_multiple_model_configs(tmp_path,models):
    path=tmp_path/'config.json';path.write_text(json.dumps({'models':models}))
    with pytest.raises(ValueError):load_config(path)


def test_multiple_model_validate_only_cli(tmp_path,monkeypatch,capsys):
    with server() as (url,state):
        path=multiple_config(tmp_path,url);out=tmp_path/'comparison'
        monkeypatch.setattr('sys.argv',['ifeval-darija','run','--config',str(path),'--output',str(out),'--limit','2','--validate-only'])
        assert main()==0
        value=json.loads(capsys.readouterr().out)
        assert value['models']==['first','second'] and value['selected_prompts']==2
        assert not state['requests'] and not out.exists()


def test_default_config_project_env_and_named_results(tmp_path,monkeypatch,capsys):
    with server() as (url,state):
        project=tmp_path/'standalone';(project/'config').mkdir(parents=True)
        config={'base_url':url,'model':'fixture','api_key_env':'IFD_TEST_PROJECT_KEY','execution':{'retries':0}}
        (project/'config/config.json').write_text(json.dumps(config))
        (project/'.env').write_text('IFD_TEST_PROJECT_KEY=project-local-test-token\n')
        (tmp_path/'.env').write_text('IFD_TEST_PARENT_ONLY=do-not-load\n')
        monkeypatch.delenv('IFD_TEST_PROJECT_KEY',raising=False)
        monkeypatch.delenv('IFD_TEST_PARENT_ONLY',raising=False)
        monkeypatch.chdir(project)
        monkeypatch.setattr('sys.argv',['ifeval-darija','run','--run-name','my-pilot','--limit','1'])
        assert main()==0
        output=project/'results/my-pilot'
        assert (output/'responses.jsonl').exists() and (output/'summary.json').exists()
        assert state['requests'][0]['authorization']=='Bearer project-local-test-token'
        import os
        assert 'IFD_TEST_PARENT_ONLY' not in os.environ
        assert json.loads(capsys.readouterr().out)['output']==str(output)
        assert all('project-local-test-token' not in p.read_text() for p in output.iterdir() if p.is_file())


def test_exported_credentials_take_precedence(tmp_path,monkeypatch):
    with server() as (url,state):
        project=tmp_path/'standalone';(project/'config').mkdir(parents=True)
        (project/'config/config.json').write_text(json.dumps({'base_url':url,'model':'fixture',
            'api_key_env':'IFD_TEST_EXPORTED_KEY','execution':{'retries':0}}))
        (project/'.env').write_text('IFD_TEST_EXPORTED_KEY=local-value\n')
        monkeypatch.setenv('IFD_TEST_EXPORTED_KEY','exported-value')
        monkeypatch.chdir(project)
        monkeypatch.setattr('sys.argv',['ifeval-darija','generate','--run-name','answers','--limit','1'])
        assert main()==0
        assert state['requests'][0]['authorization']=='Bearer exported-value'
        assert not (project/'results/answers/scores.jsonl').exists()


@pytest.mark.parametrize('name',['../escape','bad/name','.hidden','has spaces',''])
def test_unsafe_run_name_does_not_create_output(tmp_path,monkeypatch,name):
    path=config_file(tmp_path,'http://localhost:1/v1')
    monkeypatch.setattr('sys.argv',['ifeval-darija','run','--config',str(path),'--run-name',name,'--limit','1','--validate-only'])
    assert main()==1 and not (tmp_path/'results').exists()


def test_config_folder_root_is_used_for_dotenv_and_run_output(tmp_path,monkeypatch):
    project=tmp_path/'standalone';(project/'config').mkdir(parents=True)
    path=project/'config/config.json';path.write_text(json.dumps({'base_url':'http://localhost:1/v1','model':'fixture'}))
    from ifeval_darija.cli import run_paths
    selected,root,out=run_paths(path,'pilot',None)
    assert selected==path and root==project and out==project/'results/pilot'
    monkeypatch.setattr('sys.argv',['ifeval-darija','run','--config',str(path),'--run-name','pilot','--limit','2','--validate-only'])
    assert main()==0 and not out.exists()


def test_cli_uses_run_name_from_config_without_arguments(tmp_path,monkeypatch,capsys):
    with server() as (url,state):
        project=tmp_path/'standalone';(project/'config').mkdir(parents=True)
        path=multiple_config(tmp_path,url)
        data=json.loads(path.read_text());data['run_name']='configured-comparison'
        (project/'config/config.json').write_text(json.dumps(data))
        monkeypatch.chdir(project)
        monkeypatch.setattr('sys.argv',['ifeval-darija','run','--limit','1'])
        assert main()==0
        out=project/'results/configured-comparison'
        assert (out/'first/responses.jsonl').exists() and (out/'second/scores.jsonl').exists()
        assert json.loads(capsys.readouterr().out)['output']==str(out)
        assert len(state['requests'])==2


def test_run_name_override_and_explicit_output_take_precedence(tmp_path):
    from ifeval_darija.cli import run_paths
    path=config_file(tmp_path,'http://localhost:1/v1')
    data=json.loads(path.read_text());data['run_name']='configured';path.write_text(json.dumps(data))
    assert run_paths(path,None,None)[2]==tmp_path/'results/configured'
    assert run_paths(path,'override',None)[2]==tmp_path/'results/override'
    assert run_paths(path,None,tmp_path/'explicit')[2]==tmp_path/'explicit'


@pytest.mark.parametrize('name',[None,'','../escape',True])
def test_invalid_config_run_name_is_rejected(tmp_path,name):
    path=config_file(tmp_path,'http://localhost:1/v1')
    data=json.loads(path.read_text());data['run_name']=name;path.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='run_name'):load_config(path)


def test_missing_run_name_requires_explicit_destination(tmp_path,monkeypatch,capsys):
    path=config_file(tmp_path,'http://localhost:1/v1')
    monkeypatch.setattr('sys.argv',['ifeval-darija','run','--config',str(path),'--validate-only'])
    assert main()==1
    assert 'Set run_name' in capsys.readouterr().err
    assert not (tmp_path/'results').exists()
