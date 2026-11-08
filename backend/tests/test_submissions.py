from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from app.submissions import SubmissionGuard
from test_studio import upload, image_bytes


@pytest.fixture
def protected_client(client, monkeypatch):
    from app import main
    from app.runtime import Runtime
    # Enqueue into an unstarted worker: these tests never invoke a GPU/model.
    worker = Runtime(main.store)
    monkeypatch.setattr(main, 'runtime', worker)
    clock = [100.0]
    guard = SubmissionGuard(main.store, clock=lambda: clock[0])
    monkeypatch.setattr(main, 'submissions', guard)
    return client, worker, guard, clock


def test_parallel_triple_click_and_retry_create_one_job(protected_client):
    client, worker, guard, clock = protected_client
    payload = {'prompt': 'Parallel request', 'model': 'diagnostic', 'seed': -1}
    key = uuid4().hex
    def send(_):
        return client.post('/api/v1/generations', json=payload, headers={'Idempotency-Key': key})
    with ThreadPoolExecutor(max_workers=3) as pool:
        responses = list(pool.map(send, range(3)))
    assert all(r.status_code == 202 for r in responses)
    assert len({r.json()['id'] for r in responses}) == 1
    assert worker.queue.qsize() == 1
    assert len({r.json()['payload']['seed'] for r in responses}) == 1
    # A new guard (process restart) still replays the persisted reservation.
    from app import main
    restarted = SubmissionGuard(main.store)
    # Replay through the same client scope without depending on its IP spelling.
    from unittest.mock import patch
    with patch.object(main, 'submissions', restarted):
        assert send(0).json()['id'] == responses[0].json()['id']
    clock[0] += 2
    assert send(0).json()['id'] == responses[0].json()['id']
    assert worker.queue.qsize() == 1


def test_distinct_keys_or_no_key_still_deduplicate_burst(protected_client):
    client, worker, _, clock = protected_client
    payload = {'prompt': 'Same action', 'seed': -1}
    a = client.post('/api/v1/generations', json=payload)
    b = client.post('/api/v1/generations', json=payload, headers={'Idempotency-Key': uuid4().hex})
    assert a.json()['id'] == b.json()['id']
    clock[0] += 2
    c = client.post('/api/v1/generations', json=payload, headers={'Idempotency-Key': uuid4().hex})
    assert c.json()['id'] != a.json()['id']
    assert worker.queue.qsize() == 2


def test_editor_defaults_to_one_result(protected_client):
    client, worker, _, _ = protected_client
    asset = upload(client)
    response = client.post('/api/v1/editing/variations', json={'prompt': 'One result', 'asset_id': asset['id'], 'operation': 'image-to-image'})
    assert response.status_code == 202
    assert len(response.json()['jobs']) == worker.queue.qsize() == 1


def test_key_mismatch_and_malformed_key_never_enqueue(protected_client):
    client, worker, _, _ = protected_client
    headers = {'Idempotency-Key': uuid4().hex}
    assert client.post('/api/v1/generations', json={'prompt': 'First'}, headers=headers).status_code == 202
    assert client.post('/api/v1/generations', json={'prompt': 'Different'}, headers=headers).status_code == 409
    assert client.post('/api/v1/generations', json={'prompt': 'Bad key'}, headers={'Idempotency-Key': '../invalid'}).status_code == 422
    assert worker.queue.qsize() == 1


def test_throttle_then_recover_and_retry_existing(protected_client):
    client, worker, _, clock = protected_client
    first_key = uuid4().hex
    for index in range(10):
        headers = {'Idempotency-Key': first_key if index == 0 else uuid4().hex}
        assert client.post('/api/v1/generations', json={'prompt': f'Job {index}'}, headers=headers).status_code == 202
    result = client.post('/api/v1/generations', json={'prompt': 'Burst overflow'})
    assert result.status_code == 429 and result.headers['Retry-After'] == '10'
    assert client.post('/api/v1/generations', json={'prompt': 'Job 0'}, headers={'Idempotency-Key': first_key}).status_code == 202
    assert worker.queue.qsize() == 10
    clock[0] += 11
    assert client.post('/api/v1/generations', json={'prompt': 'After throttle'}).status_code == 202


@pytest.mark.parametrize('path,payload', [
    ('/videos', {'prompt': 'Video test', 'model': 'h3'}),
    ('/upscales', {'model': 'realesrgan-x4'}),
    ('/editing', {'prompt': 'Edit test', 'operation': 'image-to-image'}),
    ('/editing/remove-background', {}),
    ('/editing/variations', {'prompt': 'Fill test', 'operation': 'image-to-image', 'variations': 3}),
])
def test_other_job_endpoints_and_batches_are_guarded(protected_client, path, payload):
    client, worker, _, _ = protected_client
    asset = upload(client)
    if path != '/videos': payload = {**payload, 'asset_id': asset['id']}
    headers = {'Idempotency-Key': uuid4().hex}
    a = client.post('/api/v1'+path, json=payload, headers=headers)
    b = client.post('/api/v1'+path, json=payload, headers=headers)
    assert a.status_code == b.status_code == 202, a.text
    assert a.json() == b.json()
    assert worker.queue.qsize() == (3 if path.endswith('/variations') else 1)


@pytest.mark.parametrize('values', [
    {'prompt': '  '}, {'prompt': 'a\x00b'}, {'prompt': 'a\x1bb'}, {'prompt': 'x'*4001},
    {'steps': True}, {'steps': 1.5}, {'steps': '20'}, {'seed': -2}, {'width': 1000},
    {'reference_ids': ['../../outside']}, {'guidance': True}, {'guidance': 'NaN'}, {'unexpected': 'value'},
])
def test_invalid_inputs_never_enqueue(protected_client, values):
    client, worker, _, _ = protected_client
    response = client.post('/api/v1/generations', json={'prompt': 'Valid prompt', **values})
    assert response.status_code == 422, response.text
    assert worker.queue.qsize() == 0


def test_unicode_quotes_and_markup_are_data_and_upload_names_are_safe(protected_client):
    client, worker, _, _ = protected_client
    prompt = 'Română 日本語\n<script>alert("text")</script> & "$()"'
    response = client.post('/api/v1/generations', json={'prompt': prompt})
    assert response.status_code == 202 and response.json()['payload']['prompt'] == prompt
    bad = client.post('/api/v1/assets', files={'file': ('fake.png', b'<script>bad</script>', 'image/png')})
    assert bad.status_code == 422
    safe = client.post('/api/v1/assets', files={'file': ('../../outside.png', image_bytes(), 'image/png')})
    assert safe.status_code == 201 and safe.json()['name'] == 'outside'


def test_failed_enqueue_does_not_poison_retry(protected_client):
    _, _, guard, clock = protected_client
    key = uuid4().hex
    with pytest.raises(ValueError):
        guard.run('test', '/generations', {}, key, lambda: (_ for _ in ()).throw(ValueError('Queue full')))
    result = guard.run('test', '/generations', {}, key, lambda: {'id': 'success'})
    assert result['id'] == 'success'


@pytest.mark.parametrize('value', ['NaN', 'Infinity', '-Infinity'])
def test_nonfinite_json_returns_validation_error_not_server_error(protected_client, value):
    client, worker, _, _ = protected_client
    response = client.post('/api/v1/generations', content='{"prompt":"Finite check","guidance":'+value+'}', headers={'Content-Type': 'application/json'})
    assert response.status_code == 422, response.text
    assert 'input' not in response.json()['detail'][0]
    assert worker.queue.qsize() == 0


@pytest.mark.parametrize('chunked', [False, True])
def test_oversized_job_body_never_parses_or_enqueues(protected_client, chunked):
    client, worker, _, _ = protected_client
    content = b' '*131073
    response = client.post('/api/v1/generations', content=iter([content[:60000], content[60000:]]) if chunked else content, headers={'Content-Type': 'application/json'})
    assert response.status_code == 413, response.text
    assert worker.queue.qsize() == 0
