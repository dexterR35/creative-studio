import httpx
import pytest
from app import comfy_client as transport


@pytest.fixture
def engine(monkeypatch):
    client = transport.ComfyClient()
    monkeypatch.setattr(client, 'information', lambda **kw: {'SaveImage': {}})
    monkeypatch.setattr(transport, 'connect', lambda *a, **kw: None)
    return client


@pytest.mark.parametrize('spec', [[['weights.safetensors']], ['COMBO', {'options': ['weights.safetensors']}]])
def test_models_are_read_from_legacy_and_v3_combos(engine, monkeypatch, spec):
    monkeypatch.setattr(engine, 'information', lambda: {'VAELoader': {'input': {'required': {'vae_name': spec}}}})
    assert engine.choices('vae') == ['weights.safetensors']


@pytest.mark.parametrize('resume,lost_reply', [(False, False), (True, False), (False, True)])
def test_completion_and_lost_reply_never_duplicate_submission(engine, monkeypatch, resume, lost_reply):
    calls, persisted = [], []
    history = {'outputs': {}, 'status': {'completed': True, 'status_str': 'success'}}
    def request(method, path, **kw):
        calls.append((method, path, kw))
        if path == '/prompt':
            assert persisted == ['id']
            if lost_reply: raise transport.ComfyUnavailable('Lost response')
            return httpx.Response(200, json={'prompt_id': 'id'})
        assert path == '/history/id'
        return httpx.Response(200, json={'id': history})
    monkeypatch.setattr(engine, 'request', request)
    assert engine.execute({'1': {'class_type': 'SaveImage'}}, 'id', resume=resume, submitted=lambda: persisted.append('id')) == history
    assert sum(path == '/prompt' for _, path, _ in calls) == (0 if resume else 1)


@pytest.mark.parametrize('running', ['mine', 'another-interface'])
def test_cancellation_is_scoped_to_owned_prompt(engine, monkeypatch, running):
    calls = []
    def request(method, path, **kw):
        calls.append((path, kw.get('json')))
        return httpx.Response(200, json={'queue_running': [[0, running]]})
    monkeypatch.setattr(engine, 'request', request)
    engine.cancel('mine')
    assert calls[0] == ('/queue', {'delete': ['mine']})
    assert ('/interrupt', {'prompt_id': 'mine'}) in calls if running == 'mine' else not any(path == '/interrupt' for path, _ in calls)


def test_missing_nodes_fail_before_submission(engine, monkeypatch):
    monkeypatch.setattr(engine, 'request', lambda *a, **kw: pytest.fail('Do not submit an invalid graph'))
    with pytest.raises(ValueError, match='missing nodes'):
        engine.execute({'1': {'class_type': 'AbsentNode'}}, 'id')


def test_execution_failure_reports_server_detail(engine, monkeypatch):
    monkeypatch.setattr(engine, 'request', lambda *a, **kw: httpx.Response(200, json={'id': {'status': {'status_str': 'error', 'messages': [['execution_error', {'exception_message': 'Model format mismatch'}]]}}}))
    with pytest.raises(ValueError, match='Model format mismatch'):
        engine.execute({}, 'id', resume=True)
