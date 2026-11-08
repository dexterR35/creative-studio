import json
import os
import subprocess
import time
from PIL import Image, ImageChops
import psutil
from .config import BIREFNET_MODELS,BIREFNET_RUNTIME,DATA,ROOT
from .assets import asset_path,save_image

def background_status():
    return {'runtime_available':BIREFNET_RUNTIME.is_file(),'variants':[{'id':v,'installed':(BIREFNET_MODELS/v/'model.safetensors').is_file()} for v in ('birefnet-hr','birefnet-matting')]}

def remove_background(runtime,id,payload):
    weights=BIREFNET_MODELS/payload['variant']/'model.safetensors'
    if not BIREFNET_RUNTIME.is_file() or not weights.is_file():
        raise ValueError('BiRefNet runtime or selected weights are missing from the configured local installation.')
    work=DATA/'temp'/id;work.mkdir(parents=True,exist_ok=True)
    output=work/'mask.png'
    config=work/'request.json'
    config.write_text(json.dumps({'weights':str(weights),'input':str(asset_path(runtime.store,payload['asset_id'])),'output':str(output),'resolution':payload['resolution']}),encoding='utf-8')
    runtime.unload()
    runtime.store.update('jobs',id,stage=f'Removing background · {payload["variant"]}',progress=10)
    with (DATA/'logs'/f'{id}.log').open('w',encoding='utf-8') as log:
        process=subprocess.Popen([str(BIREFNET_RUNTIME),str(ROOT/'scripts/birefnet_worker.py'),str(config)],stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONIOENCODING':'utf-8'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            while process.poll() is None:
                runtime.check(id);time.sleep(.3)
        finally:
            if process.poll() is None:
                try:children=psutil.Process(process.pid).children(recursive=True)
                except psutil.NoSuchProcess:children=[]
                for child in children:
                    try:child.terminate()
                    except psutil.NoSuchProcess:pass
                process.terminate();process.wait(timeout=10)
                _,alive=psutil.wait_procs(children,timeout=5)
                for child in alive:
                    try:child.kill()
                    except psutil.NoSuchProcess:pass
    runtime.check(id)
    if process.returncode or not output.exists():
        raise ValueError(f'BiRefNet inference failed. See logs/{id}.log for details.')
    runtime.store.update('jobs',id,stage='Saving editable mask',progress=95)
    with Image.open(output) as im: mask=im.convert('L')
    mask_asset=save_image(runtime.store,mask,name='BiRefNet subject mask',generation_id=id)
    with Image.open(asset_path(runtime.store,payload['asset_id'])) as im:cutout=im.convert('RGBA')
    cutout.putalpha(ImageChops.multiply(cutout.getchannel('A'),mask))
    asset=save_image(runtime.store,cutout,name='Background removed',generation_id=id)
    return {'asset_id':asset['id'],'source_asset_id':payload['asset_id'],'mask_id':mask_asset['id'],'url':asset['url']}
