import json
import os
import subprocess
import time
import psutil
from PIL import Image,ImageFilter,ImageChops
from .config import DATA, ROOT, NATIVE_MODELS, NATIVE_RUNTIME
from .model_catalog import CATALOG, locate
from .assets import asset_path, save_image
from .storage import now

def run_native(runtime, id, payload, *, probe=False):
    spec = CATALOG[payload['model']]
    files = [locate(f) for f in spec['artifacts']]
    if not probe and not all(files):
        raise ValueError('Model components are missing. Install the model from Models & system first.')
    interpreter = NATIVE_RUNTIME / 'venv/Scripts/python.exe'
    if not interpreter.is_file():
        raise ValueError('The optional native model runtime is unavailable. Set AICS_NATIVE_RUNTIME_DIR to the compatible local installation.')
    work = DATA / 'temp' / id
    work.mkdir(parents=True,exist_ok=True)
    output = work / ('result.mp4' if spec['task']=='video' else 'result.png')
    state = work / 'status.json'
    request = dict(runtime=str(NATIVE_RUNTIME),payload=payload,files=[f.name if f else '' for f in files],model_roots={category:[str(NATIVE_MODELS/category),str(NATIVE_RUNTIME/'models'/category)] for category in ('diffusion_models','text_encoders','vae','loras','upscale_models','latent_upscale_models')},output_path=str(output),status_path=str(state),probe=probe)
    request.update(adapter=spec.get('adapter'),model_name=spec['name'],max_output_pixels=spec.get('max_output_pixels',40_000_000))
    for item, path in zip(spec['artifacts'],files):
        if path:
            category=item['path'].split('/')[0]
            parent=str(path.parent)
            if parent not in request['model_roots'][category]:
                request['model_roots'][category].insert(0,parent)
    if payload.get('asset_id'):
        request['input_path'] = str(asset_path(runtime.store,payload['asset_id']))
    if payload.get('last_frame_id'):
        request['last_frame_path'] = str(asset_path(runtime.store,payload['last_frame_id']))
    if payload.get('mask_id'):
        request['mask_path']=str(asset_path(runtime.store,payload['mask_id']))
    request['reference_paths'] = [str(asset_path(runtime.store, asset_id)) for asset_id in payload.get('reference_ids', [])]
    config = work / 'request.json'
    config.write_text(json.dumps(request),encoding='utf-8')
    runtime.unload()
    env = {**os.environ,'PYTHONIOENCODING':'utf-8','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_TELEMETRY':'1'}
    log_path = DATA / 'logs' / f'{id}.log'
    last = None
    with log_path.open('w',encoding='utf-8') as log:
        process = subprocess.Popen([str(interpreter),'-u',str(ROOT/'scripts/native_models_worker.py'),'--request',str(config)],cwd=str(NATIVE_RUNTIME),stdout=log,stderr=subprocess.STDOUT,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            while process.poll() is None:
                runtime.check(id)
                if state.exists():
                    try:
                        current = json.loads(state.read_text(encoding='utf-8'))
                    except (OSError,json.JSONDecodeError):
                        current = None
                    if current and current!=last:
                        runtime.store.update('jobs',id,stage=current['stage'],progress=current.get('progress',0))
                        last=current
                time.sleep(.3)
        finally:
            if process.poll() is None:
                # Windows virtual-environment launchers can have a second Python child.
                # Stop only this job's process tree so cancellation reclaims its GPU memory.
                try:
                    children = psutil.Process(process.pid).children(recursive=True)
                except psutil.NoSuchProcess:
                    children = []
                for child in children:
                    try: child.terminate()
                    except psutil.NoSuchProcess: pass
                process.terminate()
                try: process.wait(timeout=10)
                except subprocess.TimeoutExpired: process.kill();process.wait(timeout=5)
                _, alive = psutil.wait_procs(children,timeout=5)
                for child in alive:
                    try: child.kill()
                    except psutil.NoSuchProcess: pass
    runtime.check(id)
    final = json.loads(state.read_text(encoding='utf-8')) if state.exists() else {}
    if process.returncode or not final.get('done'):
        raise ValueError(final.get('error') or f'Native runtime exited unexpectedly. See logs/{id}.log.')
    if probe:
        return {'runtime_available':True}
    if spec['task'] in {'image','upscale'}:
        with Image.open(output) as image:
            generated=image.convert('RGBA')
        if payload.get('asset_id') and spec['task']=='image':
            with Image.open(asset_path(runtime.store,payload['asset_id'])) as source:original_size=source.size
            generated=generated.resize(original_size,Image.Resampling.LANCZOS)
        source_asset=save_image(runtime.store,generated,name=payload['prompt'][:80],generation_id=id)
        asset=source_asset
        mask_asset=None
        if payload.get('mask_id'):
            with Image.open(asset_path(runtime.store,payload['mask_id'])) as im:mask=im.convert('L').resize(generated.size,Image.Resampling.LANCZOS)
            # Feather inside the selection: pixels outside a black selection remain untouched.
            mask=ImageChops.multiply(mask, mask.filter(ImageFilter.GaussianBlur(payload.get('feather',0))))
            mask_asset=save_image(runtime.store,mask,name='AI fill mask',generation_id=id)
            generated.putalpha(mask)
            asset=save_image(runtime.store,generated,name='Fill · '+payload['prompt'][:70],generation_id=id)
        result = {'asset_id':asset['id'],'url':asset['url']}
        if spec['task']=='upscale':
            result.update(source_asset_id=payload['asset_id'],factor=payload['factor'])
        if mask_asset:
            result.update(source_asset_id=source_asset['id'],mask_id=mask_asset['id'])
    else:
        target=DATA/'assets'/f'{id}.mp4'
        output.replace(target)
        fps = final.get('fps', payload.get('fps', 24))
        duration = round(final['frames'] / fps, 3)
        generate_audio = final.get('generate_audio', payload.get('generate_audio', True))
        record=dict(id=id,name=payload['prompt'][:80],width=final['width'],height=final['height'],frames=final['frames'],fps=fps,duration=duration,generate_audio=generate_audio,url=f'/api/v1/videos/{id}/file',generation_id=id,created_at=now())
        runtime.store.put('videos',record)
        result = {'video_id':id,'url':record['url'],'frames':final['frames'],'fps':fps,'duration':duration,'generate_audio':generate_audio}
    runtime.store.put('model_validation',dict(id=payload['model'],job_id=id,validated_at=now(),runtime='native',peak_vram_mb=final.get('peak_vram_mb')))
    runtime.store.update('jobs',id,metrics={'peak_vram_mb':final.get('peak_vram_mb',0)})
    return result
