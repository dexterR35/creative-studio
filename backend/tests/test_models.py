import hashlib
import httpx
import pytest
import time
from app import model_catalog as catalog
from app.schemas import Generation, Editing, VideoGeneration

@pytest.fixture
def model_files(tmp_path, monkeypatch):
    native = tmp_path/'native'
    shared = tmp_path/'runtime'
    native.mkdir(); (shared/'models/text_encoders').mkdir(parents=True)
    payload=b'checked-model-weights'
    item=catalog.artifact('test/model','a'*40,'diffusion_models/test.safetensors',len(payload),hashlib.sha256(payload).hexdigest())
    monkeypatch.setattr(catalog,'NATIVE_MODELS',native)
    monkeypatch.setattr(catalog,'SHARED_MODELS',shared/'models')
    monkeypatch.setattr(catalog,'CATALOG',{'test':{'artifacts':[item]}})
    return native,shared,item,payload

def test_shared_files_are_reused_without_download(model_files, monkeypatch):
    native,shared,item,payload=model_files
    source=shared/'models'/item['path'];source.parent.mkdir(parents=True);source.write_bytes(payload)
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:pytest.fail('Existing files must not be downloaded'))
    result=catalog.install_model('test',lambda **kw:None,lambda:None)
    assert result['downloaded_bytes']==0
    assert result['reused_components']==1
    assert source.read_bytes()==payload
    assert not (native/item['path']).exists()

def test_resume_and_verify_download(model_files, monkeypatch):
    native,shared,item,payload=model_files
    target=native/item['path'];target.parent.mkdir(parents=True)
    target.with_suffix('.part').write_bytes(payload[:5])
    def handler(request):
        assert request.headers['range']=='bytes=5-'
        assert '/'+item['revision']+'/' in str(request.url)
        return httpx.Response(206,content=payload[5:],headers={'Content-Range':f'bytes 5-{len(payload)-1}/{len(payload)}'})
    original=httpx.Client
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    result=catalog.install_model('test',lambda **kw:None,lambda:None)
    assert result['installed']
    assert result['network_bytes'] == len(payload)-5
    assert target.read_bytes()==payload
    assert not target.with_suffix('.part').exists()


@pytest.mark.parametrize('cancel_at', [2, 3])
def test_cancelled_download_keeps_measured_network_traffic(model_files, monkeypatch, cancel_at):
    native, shared, item, payload = model_files
    original = httpx.Client
    monkeypatch.setattr(catalog.httpx, 'Client', lambda **kw: original(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=payload)), **kw))
    updates, checks = [], []
    def check():
        checks.append(True)
        if len(checks) == cancel_at:
            raise ValueError('Cancelled test download')
    with pytest.raises(ValueError, match='Cancelled test download'):
        catalog.install_model('test', lambda **values: updates.append(values), check)
    assert updates[-1]['metrics']['network_bytes'] == len(payload)
    assert updates[-1]['metrics']['download_metrics_version'] == 1

def test_resume_only_requires_space_for_remaining_bytes(model_files, monkeypatch):
    from types import SimpleNamespace
    native,shared,item,payload=model_files
    target=native/item['path'];target.parent.mkdir(parents=True)
    target.with_suffix('.part').write_bytes(payload[:5])
    monkeypatch.setattr(catalog.shutil,'disk_usage',lambda path:SimpleNamespace(free=1024**3+len(payload)-5))
    original=httpx.Client
    def handler(request):
        assert request.headers['range']=='bytes=5-'
        return httpx.Response(206,content=payload[5:],headers={'Content-Range':f'bytes 5-{len(payload)-1}/{len(payload)}'})
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    assert catalog.install_model('test',lambda **kw:None,lambda:None)['installed']
    assert target.read_bytes()==payload

def test_download_still_requires_remaining_space_and_reserve(model_files, monkeypatch):
    from types import SimpleNamespace
    native,shared,item,payload=model_files
    target=native/item['path'];target.parent.mkdir(parents=True)
    target.with_suffix('.part').write_bytes(payload[:5])
    monkeypatch.setattr(catalog.shutil,'disk_usage',lambda path:SimpleNamespace(free=1024**3+len(payload)-6))
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:pytest.fail('Insufficient storage must stop before downloading'))
    with pytest.raises(ValueError,match='Not enough free storage'):
        catalog.install_model('test',lambda **kw:None,lambda:None)
    assert target.with_suffix('.part').read_bytes()==payload[:5]

def test_complete_partial_can_be_verified_without_download_space(model_files, monkeypatch):
    from types import SimpleNamespace
    native,shared,item,payload=model_files
    target=native/item['path'];target.parent.mkdir(parents=True)
    target.with_suffix('.part').write_bytes(payload)
    monkeypatch.setattr(catalog.shutil,'disk_usage',lambda path:SimpleNamespace(free=1024))
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:pytest.fail('A complete partial only needs checksum verification'))
    assert catalog.install_model('test',lambda **kw:None,lambda:None)['installed']
    assert target.read_bytes()==payload

def test_remote_artifact_layout_keeps_local_model_filename(model_files, monkeypatch):
    native,shared,item,payload=model_files
    item['remote_path']='split_files/diffusion_models/test.safetensors'
    def handler(request):
        assert str(request.url).endswith('/'+item['revision']+'/'+item['remote_path'])
        return httpx.Response(200,content=payload)
    original=httpx.Client
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))
    catalog.install_model('test',lambda **kw:None,lambda:None)
    assert (native/item['path']).read_bytes()==payload

def test_checksum_failure_is_not_installed(model_files, monkeypatch):
    native,shared,item,payload=model_files
    original=httpx.Client
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(lambda request:httpx.Response(200,content=b'x'*len(payload))),**kw))
    with pytest.raises(ValueError,match='checksum'):
        catalog.install_model('test',lambda **kw:None,lambda:None)
    assert catalog.locate(item) is None

def test_cancellation_preserves_partial_download(model_files, monkeypatch):
    native,shared,item,payload=model_files
    original=httpx.Client
    monkeypatch.setattr(catalog.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(lambda request:httpx.Response(200,content=payload)),**kw))
    calls=[0]
    def check():
        calls[0]+=1
        if calls[0]>=3:raise InterruptedError('Cancelled')
    with pytest.raises(InterruptedError):
        catalog.install_model('test',lambda **kw:None,check)
    assert (native/item['path']).with_suffix('.part').exists()
    assert catalog.locate(item) is None

def test_unknown_model_does_not_trigger_download(model_files):
    with pytest.raises(ValueError,match='Unknown'):
        catalog.install_model('untrusted-model',lambda **kw:None,lambda:None)


def test_gated_download_requires_credentials_before_network(model_files, monkeypatch):
    _, _, item, _ = model_files
    item['requires_auth'] = True
    monkeypatch.setattr(catalog, 'huggingface_token', lambda: None)
    monkeypatch.setattr(catalog.httpx, 'Client', lambda **kw: pytest.fail('Missing credentials must stop before HTTP'))
    with pytest.raises(ValueError, match='Hugging Face access is required'):
        catalog.install_model('test', lambda **kw: None, lambda: None)


def test_authorized_gated_download_resumes_and_verifies(model_files, monkeypatch):
    native, _, item, payload = model_files
    item['requires_auth'] = True
    monkeypatch.setattr(catalog, 'huggingface_token', lambda: 'test-only-token')
    target = native / item['path']
    target.parent.mkdir(parents=True)
    target.with_suffix('.part').write_bytes(payload[:5])
    def handler(request):
        assert request.headers['authorization'] == 'Bearer test-only-token'
        assert request.headers['range'] == 'bytes=5-'
        return httpx.Response(206, content=payload[5:], headers={'Content-Range': f'bytes 5-{len(payload)-1}/{len(payload)}'})
    original = httpx.Client
    monkeypatch.setattr(catalog.httpx, 'Client', lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    assert catalog.install_model('test', lambda **kw: None, lambda: None)['installed']
    assert target.read_bytes() == payload


def test_gated_access_denied_explains_recovery_without_token(model_files, monkeypatch):
    _, _, item, _ = model_files
    item['requires_auth'] = True
    monkeypatch.setattr(catalog, 'huggingface_token', lambda: 'test-only-token')
    original = httpx.Client
    monkeypatch.setattr(catalog.httpx, 'Client', lambda **kw: original(transport=httpx.MockTransport(lambda request: httpx.Response(403)), **kw))
    with pytest.raises(ValueError, match='accept access on the official model page') as error:
        catalog.install_model('test', lambda **kw: None, lambda: None)
    assert 'test-only-token' not in str(error.value)


def test_blocked_install_is_rejected_before_queueing(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main, 'installation_blocker', lambda model: 'Model access is required.')
    monkeypatch.setattr(main.runtime, 'submit', lambda *args: pytest.fail('Blocked installs must not enter the GPU queue'))
    response = client.post('/api/v1/models/ltx25/install')
    assert response.status_code == 409 and response.json()['detail'] == 'Model access is required.'


def test_ltx_vae_sources_are_official_and_pinned():
    assert {item['path'] for item in catalog.LTX25_VAES} == {
        'vae/ltx-2.5-video-vae-bf16.safetensors', 'vae/ltx-2.5-audio-vae-bf16.safetensors'}
    for item in catalog.LTX25_VAES:
        assert item['repository'] == 'Lightricks/LTX-2.5' and item['requires_auth']
        assert len(item['revision']) == 40 and len(item['sha256']) == 64

def test_image_video_and_editor_models_are_distinct():
    qwen=Generation(prompt='Test',model='qwen21',steps=25,guidance=7,negative_prompt='unused')
    assert qwen.model=='qwen21'
    assert (qwen.steps,qwen.guidance,qwen.negative_prompt)==(8,1,'')
    with pytest.raises(ValueError): Generation(prompt='Test',model='h3')
    assert Editing(prompt='Test',model='qwen21',asset_id='a'*32).steps==8
    with pytest.raises(ValueError): Editing(prompt='Test',model='h3',asset_id='a'*32)
    with pytest.raises(ValueError): VideoGeneration(prompt='Test',width=333)
    with pytest.raises(ValueError): VideoGeneration(prompt='Test',duration=50)

def test_full_qwen_keeps_adjustable_sampling_and_editing():
    defaults = Generation(prompt='A landscape', model='qwen21-full')
    assert (defaults.steps, defaults.guidance) == (40, 1)
    full = Generation(prompt='A portrait', model='qwen21-full', steps=32, guidance=3, negative_prompt='blurry')
    assert (full.steps, full.guidance, full.negative_prompt) == (32, 3, 'blurry')
    edit = Editing(prompt='Add a plant', model='qwen21-full', asset_id='a'*32)
    assert (edit.steps, edit.guidance) == (40, 1)
    assert catalog.QWEN_FULL[0]['sha256'] != catalog.QWEN[0]['sha256']
    assert catalog.QWEN_FULL[1:] == catalog.QWEN[1:]

def test_full_qwen_generation_reaches_native_worker(client, monkeypatch):
    import app.runtime as runtime
    received = []
    def native(worker, id, payload):
        received.append(payload)
        return {'asset_id': 'b'*32, 'url': '/native-test.png'}
    monkeypatch.setattr(runtime, 'run_image', native)
    response = client.post('/api/v1/generations', json={'prompt': 'A sunlit room', 'model': 'qwen21-full'})
    assert response.status_code == 202
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        job = client.get('/api/v1/jobs/' + response.json()['id']).json()
        if job['status'] in {'completed', 'failed'}:
            break
        time.sleep(.05)
    assert job['status'] == 'completed', job
    assert received[0]['model'] == 'qwen21-full'
    assert received[0]['steps'] == 40
    assert job['result']['url'] == '/native-test.png'

def test_model_install_endpoints_and_video_validation(client):
    assert client.post('/api/v1/models/unknown/install').status_code==404
    assert client.post('/api/v1/videos',json={'prompt':'Video','asset_id':'a'*32}).status_code==404
    assert client.post('/api/v1/videos',json={'prompt':'Video','duration':100}).status_code==422
    models=client.get('/api/v1/models').json()
    assert {m['id'] for m in models}>={'sdxl','diagnostic','qwen21','qwen21-full','h3'}
    assert next(m for m in models if m['id']=='h3')['task']=='video'

@pytest.mark.parametrize('model',['realesrgan-x4','ultrasharp-v2','nomos8k-dat','seedvr2-3b','seedvr2-7b'])
def test_upscale_input_limits_and_native_routing(client, monkeypatch, model):
    import app.main as main
    import app.runtime as runtime
    from test_studio import upload, wait_job
    source = upload(client)
    assert client.post('/api/v1/upscales',json={'asset_id':source['id'],'factor':3}).status_code==422
    assert client.post('/api/v1/upscales',json={'asset_id':'a'*32,'factor':2}).status_code==404
    received=[]
    monkeypatch.setattr(runtime,'run_upscale',lambda worker,id,p: received.append(p) or {'asset_id':'b'*32,'source_asset_id':p['asset_id'],'url':'/enhanced.png'})
    response=client.post('/api/v1/upscales',json={'asset_id':source['id'],'factor':4,'model':model,'color_correction':'wavelet','seed':123})
    job=wait_job(client,response.json()['id'])
    assert job['status']=='completed',job
    assert received[0]['model']==model
    assert (received[0]['seed'],received[0]['color_correction'])==(123,'wavelet')
    assert job['type']=='upscale'
    assert job['result']['source_asset_id']==source['id']
    main.store.update('assets',source['id'],width=4096,height=4096)
    assert client.post('/api/v1/upscales',json={'asset_id':source['id'],'factor':2}).status_code==422

def test_flux_is_a_distinct_image_model_and_upscalers_cannot_generate():
    flux=Generation(prompt='A forest',model='flux2-klein-4b',steps=50,guidance=8,negative_prompt='unused')
    assert (flux.steps,flux.guidance,flux.negative_prompt)==(4,1,'')
    for model in ('seedvr2-3b','seedvr2-7b','ultrasharp-v2','nomos8k-dat'):
        with pytest.raises(ValueError): Generation(prompt='A forest',model=model)
    with pytest.raises(ValueError): Editing(prompt='Edit',model='flux2-klein-4b',asset_id='a'*32)

def test_trash_restores_creations_without_breaking_document_assets(client):
    from test_studio import wait_job
    response=client.post('/api/v1/generations',json={'model':'diagnostic','prompt':'Trash test','width':256,'height':256})
    job=wait_job(client,response.json()['id'])
    asset_id=job['result']['asset_id']
    assert client.delete('/api/v1/jobs/'+job['id']).status_code==204
    assert job['id'] not in {j['id'] for j in client.get('/api/v1/jobs').json()}
    assert asset_id not in {a['id'] for a in client.get('/api/v1/assets').json()}
    assert client.get(job['result']['url']).status_code==200
    assert job['id'] in {j['id'] for j in client.get('/api/v1/trash').json()['jobs']}
    assert client.post('/api/v1/jobs/'+job['id']+'/restore').status_code==200
    assert asset_id in {a['id'] for a in client.get('/api/v1/assets').json()}
    assert job['id'] in {j['id'] for j in client.get('/api/v1/jobs').json()}
    # Removing the output from the library also removes its generation card.
    assert client.delete('/api/v1/assets/'+asset_id).status_code==204
    assert job['id'] not in {j['id'] for j in client.get('/api/v1/jobs').json()}
    assert client.post('/api/v1/assets/'+asset_id+'/restore').status_code==200
    assert job['id'] in {j['id'] for j in client.get('/api/v1/jobs').json()}

def test_active_jobs_cannot_be_trashed(client):
    import app.main as main
    from app.schemas import uid
    id=uid()
    main.store.put('jobs',dict(id=id,type='generation',status='running',payload={},created_at='test'))
    assert client.delete('/api/v1/jobs/'+id).status_code==409
    assert not main.store.get('jobs',id).get('trashed_at')
    main.store.delete('jobs',id)

def test_imported_assets_have_recoverable_trash(client):
    from test_studio import upload
    source=upload(client)
    assert client.delete('/api/v1/assets/'+source['id']).status_code==204
    assert source['id'] in {a['id'] for a in client.get('/api/v1/trash').json()['assets']}
    assert client.get(source['url']).status_code==200
    assert client.post('/api/v1/upscales',json={'asset_id':source['id']}).status_code==422
    assert client.post('/api/v1/assets/'+source['id']+'/restore').status_code==200
    assert source['id'] in {a['id'] for a in client.get('/api/v1/assets').json()}

def test_flux3_models_use_official_defaults_and_local_files():
    from app.model_catalog import CATALOG
    fast=Generation(prompt='A forest',model='flux3-klein',guidance=8,negative_prompt='unused')
    assert (fast.steps,fast.guidance,fast.negative_prompt)==(16,1,'')
    assert Generation(prompt='A forest',model='flux3-klein',steps=24).steps==24
    base=Generation(prompt='A forest',model='flux3-klein-base',negative_prompt='blurry')
    assert (base.steps,base.guidance,base.negative_prompt)==(50,3.5,'blurry')
    assert Generation(prompt='A forest',model='flux3-klein-base',steps=30,guidance=5).guidance==5
    for id in ('flux3-klein','flux3-klein-base'):
        spec=CATALOG[id]
        assert spec['task']=='image' and spec['adapter']=='flux3'
        assert [a['path'].split('/')[0] for a in spec['artifacts']]==['diffusion_models','text_encoders','vae']
        assert not any('repository' in a for a in spec['artifacts'])  # gated upstream: reuse local files only
    assert Editing(prompt='Edit',model='flux3-klein',asset_id='a'*32).steps == 16
    assert Editing(prompt='Edit',model='flux3-klein-base',asset_id='a'*32).guidance == 3.5

def test_seedvr_tiles_cover_large_outputs_with_overlap():
    from app import comfy_adapter as seedvr
    for length in (1000, 1536, 2048, 3072, 4096, 6144):
        starts = seedvr.tile_starts(length)
        assert starts[0] == 0 and min(length, starts[-1] + 1536) == length
        assert all(b - a <= 1280 for a, b in zip(starts, starts[1:]))
    assert len(seedvr.tile_starts(4096)) * len(seedvr.tile_starts(6144)) == 15
    edge = seedvr.tile_weights(1536, 1, 0, 0, 4096, 1)
    assert edge.getpixel((0, 0)) == 1 and edge.getpixel((1535, 0)) < .01
    from app.model_catalog import CATALOG
    assert CATALOG['seedvr2-3b']['max_output_pixels'] >= 4096 * 6144

def test_z_image_turbo_uses_official_defaults():
    from app.model_catalog import CATALOG
    z=Generation(prompt='A sign',model='z-image-turbo',guidance=6,negative_prompt='unused')
    assert (z.steps,z.guidance,z.negative_prompt)==(8,1,'')
    assert Generation(prompt='A sign',model='z-image-turbo',steps=12).steps==12
    spec=CATALOG['z-image-turbo']
    assert spec['task']=='image' and spec['adapter']=='zimage'
    assert [a['path'] for a in spec['artifacts']]==['diffusion_models/z_image_turbo_bf16.safetensors','text_encoders/qwen_3_4b.safetensors','vae/ae.safetensors']

def test_ltx25_video_rules_and_frame_counts():
    import importlib.util
    from pathlib import Path
    from app.schemas import VideoGeneration
    from app.model_catalog import CATALOG
    ok=VideoGeneration(model='ltx25',prompt='A wave',width=1280,height=704,duration=5)
    assert ok.model=='ltx25'
    with pytest.raises(ValueError): VideoGeneration(model='ltx25',prompt='A wave',width=1280,height=720)
    with pytest.raises(ValueError): VideoGeneration(model='ltx25',prompt='A wave',width=1280,height=704,asset_id='a'*32)
    with pytest.raises(ValueError): VideoGeneration(model='h3',prompt='A wave',width=1280,height=704)
    assert VideoGeneration(model='h3',prompt='A wave',width=768,height=512).width==768
    assert CATALOG['ltx25']['task']=='video' and len(CATALOG['ltx25']['artifacts'])==5


def test_official_flux_prompt_model_is_pinned_and_separate_from_image_models():
    spec = catalog.CATALOG['flux3-prompt-upsampler']
    assert spec['task'] == 'prompt' and spec['adapter'] == 'flux3-prompt'
    assert spec['license'] == 'Apache-2.0'
    weights, instructions = spec['artifacts'][:2]
    assert all(item['repository'] == 'black-forest-labs/flux-3-image-klein-pup'
               and item['revision'] == 'a57899549f8f6f64c6c4d88db30827d496ff76d0'
               for item in spec['artifacts'])
    assert weights['remote_path'] == 'model.safetensors'
    assert weights['path'] == 'text_encoders/qwen3.5_9b_flux3_prompt_upsampler_bf16.safetensors'
    assert weights['size'] == 18819722392
    assert weights['sha256'] == 'f5062a1fba3e63afe5c88349a311903fec06c959b362f1247127e63d5c860ed4'
    assert instructions['remote_path'] == 'system_prompts.json'
    assert instructions['path'] == 'prompt_upsamplers/flux3/system_prompts.json'
    assert instructions['size'] == 12602
    assert instructions['sha256'] == 'b5da3ed8bc04ab59dbdb747930f7dbff847e868903fed8028f85ee1a4ac82fb4'
    assert len(spec['artifacts']) == 2
    with pytest.raises(ValueError):
        Generation(prompt='A lighthouse', model='flux3-prompt-upsampler')
