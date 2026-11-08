import io
from PIL import Image,ImageDraw
from app.schemas import Artboard,Document,Layer
import pytest

def upload(client,image):
    data=io.BytesIO();image.save(data,format='PNG')
    r=client.post('/api/v1/assets',files={'file':('mask.png',data.getvalue(),'image/png')})
    assert r.status_code==201
    return r.json()

def test_refined_masks_are_new_assets_and_preserve_source(client):
    image=Image.new('L',(64,64),0);ImageDraw.Draw(image).rectangle((20,20,43,43),fill=255)
    asset=upload(client,image)
    original=client.get(asset['url']).content
    for op in ['invert','expand','contract','feather','threshold']:
        response=client.post('/api/v1/masks/refine',json={'asset_id':asset['id'],'operation':op,'amount':3})
        assert response.status_code==200,response.text
        result=response.json()
        assert result['id']!=asset['id']
        with Image.open(io.BytesIO(client.get(result['url']).content)) as mask:
            gray=mask.convert('L')
            if op=='invert':assert gray.getpixel((0,0))==255 and gray.getpixel((30,30))==0
            if op=='expand':assert gray.getpixel((18,30))==255
            if op=='contract':assert gray.getpixel((21,30))==0
            if op=='feather':assert 0<gray.getpixel((19,30))<255
    assert client.get(asset['url']).content==original

def test_artboards_masks_and_adjustments_roundtrip(client):
    asset=upload(client,Image.new('RGB',(64,64),'gold'))
    board=Artboard(name='Mobile',x=128,y=0,width=256,height=512,background='#112233')
    layer=Layer(type='image',asset_id=asset['id'],mask_id=asset['id'],artboard_id=board.id,mask_enabled=False,mask_feather=7,brightness=.1,contrast=20,saturation=.2,blur=1)
    doc=Document(width=512,height=512,artboards=[board],layers=[layer])
    assert client.post('/api/v1/documents',json=doc.model_dump()).status_code==201
    native=client.post(f'/api/v1/documents/{doc.id}/save')
    reopened=client.post('/api/v1/documents/import',files={'file':('project.aics',native.content,'application/zip')})
    assert reopened.status_code==201,reopened.text
    actual=reopened.json()
    assert actual['artboards'][0]['background']=='#112233'
    assert actual['layers'][0]['artboard_id']==board.id
    assert actual['layers'][0]['mask_enabled'] is False
    assert actual['layers'][0]['mask_feather']==7
    assert actual['layers'][0]['brightness']==.1
    assert actual['layers'][0]['contrast']==20

def test_artboard_references_and_bounds_are_validated():
    with pytest.raises(ValueError):Document(width=512,height=512,artboards=[Artboard(x=500,width=100)])
    with pytest.raises(ValueError):Document(layers=[Layer(type='shape',artboard_id='a'*32)])
    with pytest.raises(ValueError):Document(width=8192,height=8192)

def test_background_endpoint_validates_source(client):
    assert client.post('/api/v1/editing/remove-background',json={'asset_id':'a'*32}).status_code==404
    assert client.post('/api/v1/editing/remove-background',json={'asset_id':'a'*32,'variant':'untrusted'}).status_code==422
