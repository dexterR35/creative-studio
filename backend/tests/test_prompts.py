import pytest
from app import prompts

def test_canvas_and_cleanup():
    assert prompts.canvas(1536, 1024) == 'TARGET CANVAS: 3:2\n'
    assert prompts.canvas(None, 1024) == ''
    assert prompts.clean('<think>plan</think>\n"A fox in snow."') == 'A fox in snow.'

def test_missing_official_model_is_reported(client, monkeypatch):
    monkeypatch.setattr(prompts, 'official_info', lambda: ({'installed': False, 'runtime_available': True}, None, None))
    status = client.get('/api/v1/prompts/status').json()
    assert not status['available'] and status['official_only'] and status['provider'] is None
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a fox'})
    assert response.status_code == 422 and 'official FLUX' in response.json()['detail']

def test_invalid_provider_cannot_run_inference(client, monkeypatch):
    monkeypatch.setattr(prompts, 'expand', lambda *args, **kwargs: pytest.fail('Invalid provider must not run'))
    assert client.post('/api/v1/prompts/expand', json={'prompt': 'a fox', 'expected_provider': 'ollama'}).status_code == 422

def test_expansion_records_shared_runtime_validation(client, monkeypatch):
    from app import main
    monkeypatch.setattr(prompts, 'expand', lambda *args, **kwargs: {'provider': 'flux3', 'engine': 'comfy', 'model': prompts.OFFICIAL_REPO, 'prompt': 'A detailed photograph of a lighthouse beneath storm clouds beside a rough blue sea.', 'seconds': 1, 'input_tokens': None, 'output_tokens': None})
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a lighthouse', 'expected_provider': 'flux3'})
    assert response.status_code == 200, response.text
    assert main.store.get('model_validation', prompts.OFFICIAL_ID)['runtime'] == 'comfy-server'

def test_studio_does_not_free_shared_model_memory(client):
    assert client.post('/api/v1/models/sdxl/unload').status_code == 409
