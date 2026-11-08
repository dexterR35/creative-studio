import pytest
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from PIL import Image
from app import prompts


def test_canvas_and_cleanup():
    assert prompts.canvas(1536, 1024) == 'TARGET CANVAS: 3:2\n'
    assert prompts.canvas(None, 1024) == ''
    assert prompts.clean('<think>plan</think>\n"A fox in snow."') == 'A fox in snow.'


def test_expand_uses_official_model_and_canvas(client, monkeypatch, tmp_path):
    sent = {}
    caption = 'Full-color photograph of a red fox standing in fresh snow at sunrise, warm low light, shallow depth of field.'
    monkeypatch.setattr(prompts, 'official_info', lambda: (
        {'installed': True, 'runtime_available': True, 'engine': 'transformers'},
        tmp_path/'model.safetensors', tmp_path/'system.json'))
    def expand(prompt, model, system, engine):
        sent.update(prompt=prompt, engine=engine)
        return {'prompt': caption}
    monkeypatch.setattr(prompts, '_official_expand', expand)
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a fox in snow', 'width': 1344, 'height': 768})
    assert response.status_code == 200
    assert response.json()['prompt'] == caption and response.json()['model'] == prompts.OFFICIAL_REPO
    assert response.json()['provider'] == 'flux3'
    assert sent == {'prompt': 'TARGET CANVAS: 7:4\na fox in snow', 'engine': 'transformers'}


def test_missing_official_model_is_reported_without_ollama(client, monkeypatch):
    monkeypatch.setattr(prompts, 'official_info', lambda: (
        {'installed': False, 'runtime_available': True}, None, None))
    status = client.get('/api/v1/prompts/status').json()
    assert not status['available'] and status['official_only'] and status['provider'] is None
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a fox'})
    assert response.status_code == 422 and 'official FLUX 3' in response.json()['detail']
    assert 'Ollama' not in response.json()['detail']


def test_ollama_cannot_be_requested_as_a_provider(client, monkeypatch):
    monkeypatch.setattr(prompts, 'expand', lambda *args: pytest.fail('Rejected provider must not run inference'))
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a fox', 'expected_provider': 'ollama'})
    assert response.status_code == 422


@pytest.mark.parametrize('first', ['generation', 'expansion'])
def test_prompt_expansion_and_worker_do_not_overlap(client, monkeypatch, first):
    from app import main
    from app import runtime as runtime_module

    class MemoryStore:
        def __init__(self):
            self.jobs = {}

        def all(self, kind):
            return list(self.jobs.values())

        def get(self, kind, id):
            return self.jobs[id]

        def put(self, kind, record):
            self.jobs[record['id']] = record

        def update(self, kind, id, **values):
            self.jobs[id].update(values)
            return self.jobs[id]

    worker = runtime_module.Runtime(MemoryStore())
    worker.pipe = object()  # A resident pipeline must be evicted for the official prompt model.
    entered = {name: threading.Event() for name in ('generation', 'expansion')}
    release = {name: threading.Event() for name in entered}
    active = set()
    overlaps = []
    unloaded = []

    def block(name):
        if active:
            overlaps.append((name, set(active)))
        active.add(name)
        entered[name].set()
        try:
            if not release[name].wait(5):
                raise TimeoutError(f'{name} test was not released')
        finally:
            active.remove(name)

    def generate(id, payload):
        block('generation')
        worker.pipe = object()
        return Image.new('RGB', (16, 16))

    def unload():
        if active:
            overlaps.append(('unload', set(active)))
        worker.pipe = None
        unloaded.append(True)

    def expand(*args):
        assert worker.pipe is None
        block('expansion')
        return {'prompt': 'A fully expanded stormy lighthouse scene.', 'model': 'fake', 'seconds': 0}

    monkeypatch.setattr(main, 'runtime', worker)
    monkeypatch.setattr(worker, 'generate', generate)
    monkeypatch.setattr(worker, 'unload', unload)
    monkeypatch.setattr(prompts, 'expand', expand)
    monkeypatch.setattr(runtime_module, 'save_image', lambda *args, **kwargs: {'id': 'fake', 'url': '/fake.png'})
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False)))

    def request_expansion():
        return client.post('/api/v1/prompts/expand', json={'prompt': 'a lighthouse'})

    worker.start()
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            try:
                if first == 'generation':
                    job = worker.submit({'model': 'sdxl', 'prompt': 'a lighthouse', 'seed': 42})
                    assert entered['generation'].wait(2)
                    response = executor.submit(request_expansion)
                    assert not entered['expansion'].wait(.15)
                    release['generation'].set()
                    assert entered['expansion'].wait(2)
                    release['expansion'].set()
                else:
                    response = executor.submit(request_expansion)
                    assert entered['expansion'].wait(2)
                    job = worker.submit({'model': 'sdxl', 'prompt': 'a lighthouse', 'seed': 42})
                    assert not entered['generation'].wait(.15)
                    release['expansion'].set()
                    assert entered['generation'].wait(2)
                    release['generation'].set()
                assert response.result(timeout=2).status_code == 200
                worker.queue.join()
            finally:
                for event in release.values():
                    event.set()
    finally:
        worker.close()
    assert worker.store.get('jobs', job['id'])['status'] == 'completed'
    assert unloaded and not overlaps


def test_expansion_failure_releases_gpu_lock(client, monkeypatch):
    from app import main

    monkeypatch.setattr(main.runtime, 'unload', lambda: None)
    def fail(*args):
        raise ValueError('Prompt expansion failed')
    monkeypatch.setattr(prompts, 'expand', fail)
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a lighthouse'})
    assert response.status_code == 422
    assert response.json()['detail'] == 'Prompt expansion failed'
    assert main.runtime.gpu_lock.acquire(blocking=False)
    main.runtime.gpu_lock.release()


def test_successful_official_expansion_records_model_validation(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main.runtime, 'unload', lambda: None)
    monkeypatch.setattr(prompts, 'expand', lambda *args: {
        'provider': 'flux3', 'engine': 'transformers', 'model': prompts.OFFICIAL_REPO,
        'prompt': 'A detailed photograph of a lighthouse under storm clouds above a rough sea.',
        'seconds': 1, 'peak_vram_mb': 7800})
    response = client.post('/api/v1/prompts/expand', json={'prompt': 'a lighthouse', 'expected_provider': 'flux3'})
    assert response.status_code == 200
    validation = main.store.get('model_validation', prompts.OFFICIAL_ID)
    assert validation['runtime'] == 'transformers' and validation['peak_vram_mb'] == 7800
    assert validation['validated_at']
