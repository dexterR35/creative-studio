import io
import json
import time
import zipfile
from PIL import Image
from app.schemas import Document, Layer

API = '/api/v1'

def image_bytes(color='red'):
    buffer = io.BytesIO()
    Image.new('RGBA', (256,256), color).save(buffer, format='PNG')
    return buffer.getvalue()

def upload(client, color='red'):
    response = client.post(API+'/assets', files={'file': ('input.png', image_bytes(color), 'image/png')})
    assert response.status_code == 201
    return response.json()

def wait_job(client, id):
    deadline = time.monotonic()+40
    while time.monotonic()<deadline:
        job = client.get(API+'/jobs/'+id).json()
        if job['status'] in {'completed','failed','cancelled'}:
            return job
        time.sleep(.05)
    raise AssertionError('Job did not finish')

def test_native_roundtrip_preserves_layers_and_masks(client):
    asset = upload(client)
    mask = upload(client, 'gray')
    doc = Document(name='Round trip', layers=[Layer(type='image', asset_id=asset['id'], mask_id=mask['id'], opacity=.7, blend_mode='screen'),Layer(type='text',text='Editable headline',font_size=48)])
    response = client.post(API+'/documents', json=doc.model_dump())
    assert response.status_code == 201
    archive = client.post(API+f'/documents/{doc.id}/save')
    assert archive.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
        assert f'assets/{asset["id"]}.png' in z.namelist()
        assert f'assets/{mask["id"]}.png' in z.namelist()
    reopened = client.post(API+'/documents/import', files={'file': ('test.aics',archive.content,'application/zip')})
    assert reopened.status_code == 201, reopened.text
    actual = reopened.json()
    assert actual['id'] != doc.id
    assert actual['layers'][0]['opacity'] == .7
    assert actual['layers'][0]['blend_mode'] == 'screen'
    assert actual['layers'][1]['text'] == 'Editable headline'
    assert client.get(API+f'/assets/{actual["layers"][0]["asset_id"]}/file').content == client.get(asset['url']).content

def test_history_branch_and_database_reopen(client):
    doc = Document(name='Initial')
    client.post(API+'/documents',json=doc.model_dump())
    doc.name='Second'
    client.patch(API+'/documents/'+doc.id,json=doc.model_dump())
    undo=client.post(API+f'/documents/{doc.id}/undo')
    assert undo.json()['name']=='Initial'
    assert client.post(API+f'/documents/{doc.id}/redo').json()['name']=='Second'
    client.post(API+f'/documents/{doc.id}/undo')
    doc.name='New branch'
    client.patch(API+'/documents/'+doc.id,json=doc.model_dump())
    assert client.post(API+f'/documents/{doc.id}/redo').status_code==422
    from app.storage import Store
    reopened=Store()
    assert reopened.get('documents',doc.id)['name']=='New branch'
    reopened.engine.dispose()

def test_undo_redo_updates_recovery_autosave(client):
    from app.config import DATA
    doc=Document(name='Before edit')
    assert client.post(API+'/documents',json=doc.model_dump()).status_code==201
    doc.name='After edit'
    assert client.patch(API+'/documents/'+doc.id,json=doc.model_dump()).status_code==200
    recovery=DATA/'documents/autosaves'/f'{doc.id}.json'
    for action,name in [('undo','Before edit'),('redo','After edit')]:
        response=client.post(API+f'/documents/{doc.id}/{action}')
        assert response.status_code==200
        assert response.json()['name']==name
        assert json.loads(recovery.read_text(encoding='utf-8'))==response.json()

def test_diagnostic_is_seeded_and_persisted(client):
    params = {'prompt':'Diagnostic test','model':'diagnostic','width':256,'height':256,'steps':1,'seed':7}
    first=client.post(API+'/generations',json=params)
    assert first.status_code==202
    a=wait_job(client,first.json()['id'])
    assert a['status']=='completed',a
    b=wait_job(client,client.post(API+f'/generations/{a["id"]}/regenerate').json()['id'])
    assert b['status']=='completed',b
    assert client.get(a['result']['url']).content==client.get(b['result']['url']).content
    assert a['payload']['seed']==7
    assert a['metrics']['processing_seconds']>=0

def test_failed_job_does_not_block_queue(client):
    bad=client.post(API+'/generations',json={'prompt':'Test','steps':1}).json()
    good=client.post(API+'/generations',json={'prompt':'Test','model':'diagnostic','steps':1,'width':256,'height':256}).json()
    assert wait_job(client,bad['id'])['status']=='failed'
    assert wait_job(client,good['id'])['status']=='completed'

def test_cancel_queued_job(client):
    from app.main import runtime
    # Use a private runtime without starting its worker to avoid a scheduling race.
    from app.runtime import Runtime
    queue=Runtime(runtime.store)
    job=queue.submit({'seed':1,'model':'diagnostic'})
    assert queue.cancel(job['id'])['status']=='cancelling'
    from app.runtime import Cancelled
    import pytest
    with pytest.raises(Cancelled): queue.check(job['id'])

def test_validation_and_local_access(client):
    assert client.post(API+'/assets',files={'file':('evil.png',b'not an image','image/png')}).status_code==422
    assert client.post(API+'/generations',json={'prompt':'Test','width':1000}).status_code==422
    assert client.post(API+'/generations',json={'prompt':'   '}).status_code==422
    assert client.post(API+'/documents',json={**Document().model_dump(),'path':'C:/Windows'}).status_code==422
    assert client.post(API+'/documents',json=Document().model_dump(),headers={'Origin':'https://untrusted.example'}).status_code==403
    assert client.get(API+'/health',headers={'Host':'untrusted.example'}).status_code==403
    assert client.get(API+'/documents/unknown').status_code==404

def test_archive_never_extracts_untrusted_paths(client):
    payload=io.BytesIO()
    with zipfile.ZipFile(payload,'w') as z:
        z.writestr('document.json',Document(name='Safe').model_dump_json())
        z.writestr('../../outside.txt','unsafe')
    response=client.post(API+'/documents/import',files={'file':('project.aics',payload.getvalue(),'application/zip')})
    assert response.status_code==201
    assert response.json()['name']=='Safe'
    assert client.post(API+'/documents/import',files={'file':('invalid.aics',b'wrong','application/zip')}).status_code==422

def test_export_formats_and_alpha(client):
    doc=Document()
    client.post(API+'/documents',json=doc.model_dump())
    for fmt in ['png','jpeg','webp','tiff']:
        response=client.post(API+f'/documents/{doc.id}/export?format={fmt}',files={'file':('render.png',image_bytes((255,0,0,100)),'image/png')})
        assert response.status_code==200,response.text
        with Image.open(io.BytesIO(response.content)) as im:
            assert im.size==(256,256)
            if fmt=='png':assert im.getpixel((0,0))[3]==100

def test_upscale_is_non_destructive(client):
    asset=upload(client)
    job=client.post(API+'/editing',json={'prompt':'Resize','asset_id':asset['id'],'operation':'upscale','width':256,'height':256,'steps':1}).json()
    result=wait_job(client,job['id'])
    assert result['status']=='completed',result
    with Image.open(io.BytesIO(client.get(result['result']['url']).content)) as im:
        assert im.size==(512,512)
    with Image.open(io.BytesIO(client.get(asset['url']).content)) as im:
        assert im.size==(256,256)

def test_campaign_requires_existing_documents(client):
    assert client.post(API+'/campaigns',json={'name':'Campaign','document_ids':['missing']}).status_code==404
    doc=Document()
    client.post(API+'/documents',json=doc.model_dump())
    campaign=client.post(API+'/campaigns',json={'name':'Campaign','document_ids':[doc.id]})
    assert campaign.status_code==200
    assert campaign.json()['document_ids']==[doc.id]
