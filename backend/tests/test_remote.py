import pytest
from app import remote

TUNNEL = {'host': 'quiet-river-demo.trycloudflare.com', 'cf-connecting-ip': '203.0.113.9', 'cf-ray': 'abc'}
PASSWORD = 'correct-horse-battery'


@pytest.fixture
def tunnel(monkeypatch, client):
    monkeypatch.setenv('AICS_TUNNEL_PASSWORD', PASSWORD)
    remote._failures.clear()
    client.cookies.clear()
    yield client
    client.cookies.clear()
    remote._failures.clear()


def test_local_access_needs_no_password(tunnel):
    assert tunnel.get('/api/v1/health').status_code == 200


def test_remote_blocked_when_tunnel_mode_off(client, monkeypatch):
    monkeypatch.delenv('AICS_TUNNEL_PASSWORD', raising=False)
    assert client.get('/api/v1/health', headers=TUNNEL).status_code == 403


def test_cloudflare_headers_cannot_pose_as_local(tunnel):
    spoof = {'host': '127.0.0.1', 'cf-connecting-ip': '203.0.113.9'}
    assert tunnel.get('/api/v1/health', headers=spoof).status_code == 403


def test_other_hosts_are_rejected(tunnel):
    assert tunnel.get('/api/v1/health', headers={'host': 'evil.example.com'}).status_code == 403


def test_remote_requires_sign_in(tunnel):
    assert tunnel.get('/api/v1/health', headers=TUNNEL).status_code == 401
    page = tunnel.get('/', headers=TUNNEL, follow_redirects=False)
    assert page.status_code == 303 and page.headers['location'] == '/login'
    assert tunnel.get('/login', headers=TUNNEL).status_code == 200


def test_wrong_password_then_lockout(tunnel):
    for _ in range(remote.MAX_FAILURES):
        assert tunnel.post('/login', data={'password': 'nope'}, headers=TUNNEL).status_code == 401
    assert tunnel.post('/login', data={'password': PASSWORD}, headers=TUNNEL).status_code == 429


def test_correct_password_opens_studio(tunnel):
    signed = tunnel.post('/login', data={'password': PASSWORD}, headers=TUNNEL, follow_redirects=False)
    assert signed.status_code == 303
    cookie = signed.cookies.get(remote.COOKIE) or signed.headers['set-cookie'].split(';')[0].split('=', 1)[1]
    assert 'httponly' in signed.headers['set-cookie'].lower()
    ok = tunnel.get('/api/v1/health', headers={**TUNNEL, 'cookie': f'{remote.COOKIE}={cookie}'})
    assert ok.status_code == 200


def test_remote_origin_must_match_tunnel(tunnel):
    cookie = {'cookie': f'{remote.COOKIE}={remote.session_token()}'}
    good = tunnel.get('/api/v1/health', headers={**TUNNEL, **cookie, 'origin': 'https://quiet-river-demo.trycloudflare.com'})
    bad = tunnel.get('/api/v1/health', headers={**TUNNEL, **cookie, 'origin': 'https://evil.example.com'})
    assert good.status_code == 200 and bad.status_code == 403


def signed_headers():
    return {**TUNNEL, 'cookie': f'{remote.COOKIE}={remote.session_token()}'}


@pytest.mark.parametrize('method,path', [('GET', '/api/v1/system/gpu'), ('GET', '/api/v1/system/storage'),
    ('POST', '/api/v1/models/qwen21/install'), ('POST', '/api/v1/models/sdxl/unload'),
    ('DELETE', '/api/v1/trash'), ('GET', '/openapi.json'), ('GET', '/docs')])
def test_tunnel_blocks_machine_administration(tunnel, monkeypatch, method, path):
    from app import main
    monkeypatch.setattr(main.runtime, 'submit', lambda *args: pytest.fail('Remote administration must never queue work'))
    response = tunnel.request(method, path, headers=signed_headers())
    assert response.status_code == 403
    assert 'only on the Studio computer' in response.json()['detail']


def test_model_filenames_only_in_local_and_remote_api(tunnel, monkeypatch):
    from app import main
    monkeypatch.setattr(main.runtime, 'models', lambda: [{'id': 'sample', 'name': 'Sample',
        'revision': 'secret-revision', 'validation': {'peak_vram_mb': 5000},
        'components': [{'path': 'upscale_models/sample.pth', 'local_path': r'D:\ComfyUI\models\sample.pth',
                        'shared_path': r'C:\private\sample.pth', 'sha256': 'secret-hash', 'size': 100, 'present': True, 'downloadable': True}]}])
    for headers in ({}, signed_headers()):
        response = tunnel.get('/api/v1/models', headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data[0]['components'] == [{'path': 'sample.pth', 'size': 100, 'present': True, 'downloadable': True}]
        assert not any(term in response.text for term in ('ComfyUI', 'secret-revision', 'secret-hash', 'local_path', 'shared_path'))
        assert ('validation' in data[0]) == (not headers)
    local = tunnel.get('/api/v1/health').json()
    public = tunnel.get('/api/v1/health', headers=signed_headers()).json()
    assert 'storage' in local and 'storage' not in public
    assert local['access']['manage_models'] and not public['access']['manage_models']


def test_remote_job_history_and_websocket_hide_machine_details(tunnel):
    from app import main
    main.store.put('jobs', {'id': 'a'*32, 'type': 'install', 'status': 'queued', 'payload': {'model_id': 'other'}})
    main.store.put('jobs', {'id': 'b'*32, 'type': 'generation', 'status': 'failed',
        'error': r'Failed to load D:\ComfyUI\models\weights.safetensors',
        'stage': 'Failed', 'metrics': {'peak_vram_mb': 5000}, 'payload': {'prompt': 'A landscape'}})
    headers = {**signed_headers(), 'origin': 'https://' + TUNNEL['host']}
    public = tunnel.get('/api/v1/jobs', headers=headers)
    matching = [job for job in public.json() if job['id'] in {'a'*32, 'b'*32}]
    assert len(matching) == 1 and matching[0]['id'] == 'b'*32
    assert 'ComfyUI' not in public.text and 'peak_vram_mb' not in public.text
    assert 'ComfyUI' in tunnel.get('/api/v1/jobs/'+'b'*32).text
    for method, suffix in [('GET', ''), ('POST', '/cancel')]:
        assert tunnel.request(method, '/api/v1/jobs/'+'a'*32+suffix, headers=headers).status_code == 403
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with tunnel.websocket_connect('/ws/jobs/'+'a'*32, headers=headers): pass
    with tunnel.websocket_connect('/ws/jobs/'+'b'*32, headers=headers) as socket:
        message = socket.receive_json()
        assert 'ComfyUI' not in str(message) and 'peak_vram_mb' not in str(message)


def test_tunnel_can_still_upload_and_generate(tunnel, monkeypatch):
    from app import main
    import io
    from PIL import Image
    image = io.BytesIO(); Image.new('RGB', (64,64), 'green').save(image, 'PNG')
    uploaded = tunnel.post('/api/v1/assets', headers=signed_headers(), files={'file': ('reference.png', image.getvalue(), 'image/png')})
    assert uploaded.status_code == 201
    monkeypatch.setattr(main.runtime, 'submit', lambda payload, kind='generation': {'id': 'f'*32, 'payload': payload})
    response = tunnel.post('/api/v1/generations', headers=signed_headers(), json={'model': 'qwen21', 'prompt': 'Make it blue', 'reference_ids': [uploaded.json()['id']]})
    assert response.status_code == 202
    assert response.json()['payload']['reference_ids'] == [uploaded.json()['id']]


def test_local_model_management_remains_available(tunnel, monkeypatch):
    from app import main
    monkeypatch.setattr(main.runtime, 'submit', lambda payload, kind='generation': {'id': 'f'*32, 'type': kind})
    assert tunnel.post('/api/v1/models/qwen21/install').status_code == 202
    assert tunnel.post('/api/v1/models/sdxl/unload').status_code == 202


def test_tunnel_can_move_finished_job_to_trash(tunnel):
    from app import main
    main.store.put('jobs', {'id': 'c'*32, 'type': 'generation', 'status': 'completed', 'payload': {'prompt': 'A lake'}, 'outputs': []})
    response = tunnel.delete('/api/v1/jobs/'+'c'*32, headers=signed_headers())
    assert response.status_code == 204 and response.content == b''
