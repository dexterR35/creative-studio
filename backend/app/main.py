import asyncio
import io
import json
import secrets
import shutil
import subprocess
import time
from typing import Literal
from contextlib import asynccontextmanager
from pathlib import Path
import psutil
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from .config import DATA, ROOT
from .schemas import PromptExpansion, BackgroundRemoval,Campaign, Document, Editing, EditingVariations, Generation, Layer,MaskRefine, Preset, Upscaling, VideoGeneration, uid
from .background import background_status
from .masks import refine_mask
from .model_catalog import CATALOG, installation_blocker, model_summary
from .storage import Store, now
from .documents import Documents
from .trash import purge as purge_trash
from .assets import MAX_UPLOAD, asset_path, import_image
from .runtime import Runtime, Detached
from .submissions import SubmissionGuard, SubmissionBodyLimit
from . import remote
from . import prompts
from .analytics import build_report
from .workbenches import create_router as create_workbench_router
from .telemetry import attributed_response, console_snapshot, current_submitter, token_count

store = Store()
documents = Documents(store)
runtime = Runtime(store)
submissions = SubmissionGuard(store)

def submit_once(request, payload, submit):
    if request is None:
        return submit()
    source = current_submitter()
    scope = f'{source.get("channel")}:{source.get("client_ip")}'
    return submissions.run(scope, request.url.path, payload, request.headers.get('Idempotency-Key'), submit)

@asynccontextmanager
async def lifespan(app):
    runtime.start()
    yield
    runtime.close()

app = FastAPI(title='AI Creative Studio', version='0.1.0', lifespan=lifespan)
app.add_middleware(SubmissionBodyLimit)
PREFIX = '/api/v1'
THUMBS = DATA / 'assets' / 'thumbs'
app.include_router(create_workbench_router(store))

@app.middleware('http')
async def local_browser_access(request, call_next):
    # Same-origin UI and local Vite only; reject cross-site browser mutations.
    # With AICS_TUNNEL_PASSWORD set, a Cloudflare quick tunnel may also connect after signing in.
    headers = request.headers
    if not remote.origin_allowed(headers, headers.get('origin')):
        return Response('Untrusted origin', status_code=403)
    if not remote.is_remote(headers):
        return await attributed_response(request, call_next, remote)
    if not (remote.enabled() and remote.tunnel_host(remote.host_of(headers))):
        return Response('Local access only', status_code=403)
    path = request.url.path
    if path == '/login':
        return await call_next(request)
    if not remote.authenticated(request.cookies):
        if path.startswith('/api/') or path.startswith('/ws/'):
            return Response('Sign in required', status_code=401)
        return RedirectResponse('/login', status_code=303)
    if remote.local_only(path, request.method):
        return JSONResponse({'detail': 'This control is available only on the Studio computer.'}, status_code=403)
    response = await attributed_response(request, call_next, remote)
    if path.startswith('/api/') and response.headers.get('content-type', '').startswith('application/json'):
        raw = b''.join([chunk async for chunk in response.body_iterator])
        headers = {key: value for key, value in response.headers.items() if key.lower() != 'content-length'}
        if not raw.strip():  # 204 replies (e.g. moving a job to Trash) have no body to filter
            return Response(status_code=response.status_code, headers=headers, background=response.background)
        return JSONResponse(remote.public_json(json.loads(raw)), status_code=response.status_code, headers=headers,
                            background=response.background)
    return response

@app.get('/login', include_in_schema=False)
def login_page():
    return HTMLResponse(remote.LOGIN_PAGE.replace('{error}', ''), headers={'Cache-Control': 'no-store'})

@app.post('/login', include_in_schema=False)
async def login(request: Request):
    if not remote.enabled():
        raise HTTPException(404)
    ip = remote.client_ip(request.headers, request.client.host if request.client else 'unknown')
    if remote.locked_out(ip):
        return HTMLResponse(remote.LOGIN_PAGE.replace('{error}', '<p class="error">Too many attempts. Try again in a few minutes.</p>'), status_code=429)
    form = await request.form()
    if not remote.check_password(ip, str(form.get('password', ''))):
        return HTMLResponse(remote.LOGIN_PAGE.replace('{error}', '<p class="error">That password is not correct.</p>'), status_code=401)
    response = RedirectResponse('/', status_code=303)
    response.set_cookie(remote.COOKIE, remote.session_token(), httponly=True, secure=remote.is_remote(request.headers), samesite='strict', max_age=60*60*12)
    return response

@app.exception_handler(ValueError)
async def value_error(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=422, content={'detail': str(exc)})

@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    # Do not echo prompt text, uploaded data or NaN/Infinity into errors.
    return JSONResponse(status_code=422, content={'detail': [
        {key: error[key] for key in ('loc', 'msg', 'type')} for error in exc.errors()
    ]})

def require(kind, id):
    item = store.get(kind, id)
    if item is None:
        raise HTTPException(404, f'{kind.title()} not found')
    return item

@app.get(PREFIX + '/health')
def health(request: Request):
    return {'status': 'ok', 'version': '0.1.0', 'storage': str(DATA), 'video_settings_version': 1,
            'reference_images_version': 1, 'editing_variations_version': 1, 'tunnel_privacy_version': 1, 'analytics_version': 2, 'console_version': 1,
            'trash_version': 2, 'submission_safety_version': 1, 'inference_engine': 'comfy-server',
            'access': {'remote': remote.is_remote(request.headers), 'manage_models': not remote.is_remote(request.headers)}}

@app.get(PREFIX + '/system/gpu')
def gpu():
    result = {'available': False, 'name': 'No NVIDIA GPU detected', 'total_mb': 0, 'used_mb': 0, 'utilization': 0, 'temperature': 0}
    try:
        output = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=True)
        name, total, used, utilization, temperature = output.stdout.strip().splitlines()[0].split(', ')
        result.update(available=True, name=name, total_mb=int(total), used_mb=int(used), utilization=int(utilization), temperature=int(temperature))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {**result, 'ram_used_gb': round(psutil.virtual_memory().used/1024**3, 1), 'ram_total_gb': round(psutil.virtual_memory().total/1024**3, 1)}

@app.get(PREFIX + '/system/storage')
def disk():
    usage = shutil.disk_usage(DATA)
    return {'root': str(DATA), 'free_gb': round(usage.free/1024**3, 1), 'total_gb': round(usage.total/1024**3, 1)}

@app.get(PREFIX + '/system/console')
def console_status():
    with runtime.queue.mutex:
        queue_order = list(runtime.queue.queue)
    reserved = getattr(runtime, 'current_job_id', None)
    if reserved and reserved not in queue_order:
        queue_order.insert(0, reserved)
    return console_snapshot(store.all('jobs'), store.all('analytics_events'), queue_order=queue_order, loaded_model=runtime.loaded)

@app.get(PREFIX + '/models')
def models(request: Request):
    return [model_summary(model, hardware=not remote.is_remote(request.headers)) for model in runtime.models()]

@app.get(PREFIX + '/analytics')
def analytics(request: Request, period: Literal['7', '30', 'all'] = 'all', model: str = 'all',
              models_page: int = Query(1, ge=1), configurations_page: int = Query(1, ge=1),
              recent_page: int = Query(1, ge=1), downloads_page: int = Query(1, ge=1),
              models_page_size: int = Query(20, ge=20, le=100), configurations_page_size: int = Query(20, ge=20, le=100),
              recent_page_size: int = Query(20, ge=20, le=100), downloads_page_size: int = Query(20, ge=20, le=100)):
    report = build_report(store.all('jobs'), store.all('analytics_events'), period=period, model=model,
                          local=not remote.is_remote(request.headers), catalog=CATALOG,
                          pages={'models': models_page, 'configurations': configurations_page, 'recent': recent_page, 'downloads': downloads_page},
                          page_sizes={'models': models_page_size, 'configurations': configurations_page_size, 'recent': recent_page_size, 'downloads': downloads_page_size})
    report['workspace'] = {'documents': sum(not item.get('trashed_at') for item in store.all('documents')),
                           'assets': sum(not item.get('trashed_at') for item in store.all('assets'))}
    return report

@app.post(PREFIX + '/models/{model_id}/install', status_code=202)
def install(model_id: str, request: Request = None):
    if model_id not in CATALOG:
        raise HTTPException(404,'Unknown downloadable model')
    blocker = installation_blocker(model_id)
    if blocker:
        raise HTTPException(409, blocker)
    for job in store.all('jobs'):
        if job['type']=='install' and job['payload'].get('model_id')==model_id and job['status'] in {'queued','running','cancelling'}:
            return job
    return submit_once(request, {'model_id': model_id}, lambda: runtime.submit({'model_id':model_id},'install'))

@app.post(PREFIX + '/videos', status_code=202)
def video_generate(payload: VideoGeneration, request: Request):
    for asset_id in (payload.asset_id, payload.last_frame_id):
        if asset_id:
            asset = require('assets', asset_id)
            if asset.get('trashed_at'):
                raise ValueError('Restore this frame from Trash before using it in a video.')
    return submit_once(request, payload.model_dump(), lambda: runtime.submit(payload.model_dump(),'video'))

@app.get(PREFIX + '/videos')
def videos():
    return [v for v in store.list('videos') if not v.get('trashed_at')]

@app.get(PREFIX + '/videos/{id}/file')
def video_file(id: str):
    record = require('videos',id)
    return FileResponse(DATA/'assets'/f'{record["id"]}.mp4',media_type='video/mp4')

@app.post(PREFIX + '/models/sdxl/unload', status_code=202)
def unload(request: Request):
    raise HTTPException(409, 'Model memory is managed by the shared ComfyUI engine. Studio does not unload models used by other interfaces.')

@app.get(PREFIX + '/prompts/status')
def prompt_status():
    return prompts.status()

@app.post(PREFIX + '/prompts/expand')
def expand_prompt(payload: PromptExpansion):
    event = dict(id=uid(), type='prompt', status='queued', stage='Waiting for GPU', created_at=now(), submitter=current_submitter(),
                 payload={'model': prompts.OFFICIAL_ID, 'width': payload.width, 'height': payload.height},
                 metrics={'input_words': len(payload.prompt.split())})
    store.put('analytics_events', event)
    started = None
    try:
        started = time.perf_counter()
        store.update('analytics_events', event['id'], started_at=now(), status='running', stage='Submitting prompt expansion to ComfyUI')
        def check():
            if runtime.stop.is_set():
                raise Detached()
        def submitted(prompt_id):
            store.update('analytics_events', event['id'], comfy_prompt_id=prompt_id)
            store.put('workbench_prompts', {'id': prompt_id, 'created_at': now()})
        result = prompts.expand(payload.prompt, payload.width, payload.height, payload.expected_provider, check=check,
                                update=lambda **values: store.update('analytics_events', event['id'], **values), submitted=submitted)
        store.put('model_validation', {'id': prompts.OFFICIAL_ID, 'validated_at': now(), 'runtime': 'comfy-server'})
        store.update('analytics_events', event['id'], status='completed', stage='Complete', progress=100, completed_at=now(),
                     metrics={**event['metrics'], 'processing_seconds': round(time.perf_counter()-started, 3),
                              'output_words': len(result.get('prompt', '').split()),
                              'input_tokens': token_count(result.get('input_tokens')), 'output_tokens': token_count(result.get('output_tokens'))})
        return result
    except Exception as error:
        store.update('analytics_events', event['id'], status='failed', completed_at=now(),
                     error=f'{type(error).__name__}: {str(error)[:1200]}', metrics={**event['metrics'], 'processing_seconds': round(time.perf_counter()-started, 3) if started is not None else None})
        raise

@app.post(PREFIX + '/generations', status_code=202)
def generate(payload: Generation, request: Request):
    validate_images(payload.reference_ids)
    return submit_once(request, payload.model_dump(), lambda: runtime.submit(payload.model_dump()))

def validate_images(ids):
    for asset_id in ids:
        if not asset_id:
            continue
        asset = require('assets', asset_id)
        if asset.get('trashed_at'):
            raise ValueError('Restore this reference image from Trash before using it.')

@app.get(PREFIX + '/generations')
def generations():
    return [j for j in store.list('jobs') if j['type'] == 'generation' and not j.get('trashed_at')]

@app.post(PREFIX + '/upscales', status_code=202)
def upscale_image(payload: Upscaling, request: Request):
    asset = require('assets', payload.asset_id)
    if asset.get('trashed_at'):
        raise ValueError('Restore this image from Trash before upscaling it.')
    if payload.kandinsky and payload.kandinsky.protection_mask_id:
        mask_id = payload.kandinsky.protection_mask_id
        validate_images([mask_id])
        mask = require('assets', mask_id)
        scale = max(mask['width'], mask['height']) / max(asset['width'], asset['height'])
        if max(mask['width'], mask['height']) > 1536 or any(
            abs(mask[key] - asset[key] * scale) > 1 for key in ('width', 'height')
        ):
            raise ValueError('The protection mask must match the source image shape.')
    limit = CATALOG[payload.model].get('max_output_pixels',40_000_000)
    if asset['width'] * asset['height'] * payload.factor**2 > limit:
        raise ValueError(f'This model is limited to {limit/1e6:g} megapixels on this computer. Choose a lower scale or a smaller image.')
    values = payload.model_dump()
    values['prompt'] = asset['name'][:100] + f' · {payload.factor}× enhanced'
    return submit_once(request, values, lambda: runtime.submit(values, 'upscale'))

@app.post(PREFIX + '/editing', status_code=202)
def editing(payload: Editing, request: Request):
    validate_images([payload.asset_id, payload.mask_id, *payload.reference_ids])
    return submit_once(request, payload.model_dump(), lambda: runtime.submit(payload.model_dump(), 'editing'))

@app.post(PREFIX + '/editing/variations', status_code=202)
def editing_variations(payload: EditingVariations, request: Request):
    validate_images([payload.asset_id, payload.mask_id, *payload.reference_ids])
    return submit_once(request, payload.model_dump(), lambda: enqueue_variations(payload))

def enqueue_variations(payload):
    values = payload.model_dump(exclude={'variations'})
    first_seed = payload.seed if payload.seed >= 0 else secrets.randbelow(2**32)
    group = uid()
    jobs = []
    try:
        for index in range(payload.variations):
            jobs.append(runtime.submit({**values, 'seed': (first_seed + index) % 2**32,
                                        'variation_group': group, 'variation_index': index + 1}, 'editing'))
    except Exception:
        # A full queue must not leave hidden jobs running after the request fails.
        for job in jobs:
            runtime.cancel(job['id'])
        raise
    return {'batch_id': group, 'jobs': jobs}

@app.get(PREFIX + '/editing/background-models')
def background_models():
    return background_status()

@app.post(PREFIX + '/editing/remove-background',status_code=202)
def remove_background_job(payload:BackgroundRemoval, request: Request):
    validate_images([payload.asset_id])
    return submit_once(request, payload.model_dump(), lambda: runtime.submit(payload.model_dump(),'background'))

@app.post(PREFIX + '/masks/refine')
def mask_refine(payload:MaskRefine):
    require('assets',payload.asset_id)
    return refine_mask(store,payload)

@app.get(PREFIX + '/jobs')
def jobs():
    return [j for j in store.list('jobs') if not j.get('trashed_at')]

@app.get(PREFIX + '/trash')
def trash():
    return {'jobs': [j for j in store.all('jobs') if j.get('trashed_at')],
            'assets': [a for a in store.all('assets') if a.get('trashed_at') and not a.get('trashed_by_job')]}

@app.delete(PREFIX + '/jobs/{id}', status_code=204)
def trash_job(id: str):
    job = require('jobs', id)
    if job['status'] in {'queued','running','cancelling'}:
        raise HTTPException(409, 'Cancel this job and wait for it to stop before moving it to Trash.')
    if job['type'] not in {'generation','video','editing','upscale'}:
        raise HTTPException(422, 'This job cannot be moved to Trash.')
    with store.lock:
        store.update('jobs', id, trashed_at=now())
        for kind in ('assets','videos'):
            for item in store.all(kind):
                if item.get('generation_id')==id and not item.get('trashed_at'):
                    store.update(kind,item['id'],trashed_at=now(),trashed_by_job=id)

@app.delete(PREFIX + '/trash')
def empty_trash():
    """Delete all trashed media from disk and remove references from project recovery data."""
    return purge_trash(store, documents, DATA)

@app.post(PREFIX + '/jobs/{id}/restore')
def restore_job(id: str):
    require('jobs',id)
    with store.lock:
        for kind in ('assets','videos'):
            for item in store.all(kind):
                if item.get('trashed_by_job')==id:
                    store.update(kind,item['id'],trashed_at=None,trashed_by_job=None)
        return store.update('jobs',id,trashed_at=None)

@app.get(PREFIX + '/jobs/{id}')
@app.get(PREFIX + '/generations/{id}')
def job(id: str, request: Request):
    item = require('jobs', id)
    if remote.is_remote(request.headers) and not remote.visible_job(item):
        raise HTTPException(403, 'Model management is available only on the Studio computer.')
    return item

@app.post(PREFIX + '/generations/{id}/regenerate', status_code=202)
def regenerate(id: str, request: Request):
    old = require('jobs', id)
    return generate(Generation.model_validate(old['payload']), request)

@app.post(PREFIX + '/jobs/{id}/cancel')
def cancel(id: str, request: Request):
    item = require('jobs', id)
    if remote.is_remote(request.headers) and not remote.visible_job(item):
        raise HTTPException(403, 'Model management is available only on the Studio computer.')
    return runtime.cancel(id)

@app.websocket('/ws/jobs/{id}')
async def job_socket(socket: WebSocket, id: str):
    headers = socket.headers
    origin = headers.get('origin')
    remote_ok = remote.is_remote(headers) and remote.enabled() and remote.tunnel_host(remote.host_of(headers)) and remote.authenticated(socket.cookies)
    if not origin or not remote.origin_allowed(headers, origin) or (remote.is_remote(headers) and not remote_ok):
        await socket.close(code=1008)
        return
    item = store.get('jobs', id)
    if remote_ok and item and not remote.visible_job(item):
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        while True:
            record = store.get('jobs', id)
            if not record:
                await socket.close(code=1008)
                break
            await socket.send_json(remote.public_json(record) if remote_ok else record)
            if record['status'] in {'completed', 'failed', 'cancelled'}:
                await socket.close()
                break
            await asyncio.sleep(.75)
    except WebSocketDisconnect:
        pass

@app.get(PREFIX + '/assets')
def assets():
    return [a for a in store.list('assets') if not a.get('trashed_at')]

@app.delete(PREFIX + '/assets/{id}', status_code=204)
def trash_asset(id: str):
    asset = require('assets',id)
    job = store.get('jobs',asset.get('generation_id')) if asset.get('generation_id') else None
    if job and (job.get('result') or {}).get('asset_id')==id:
        trash_job(job['id'])
        return
    store.update('assets',id,trashed_at=now())

@app.post(PREFIX + '/assets/{id}/restore')
def restore_asset(id: str):
    asset = require('assets',id)
    if asset.get('trashed_by_job'):
        restore_job(asset['trashed_by_job'])
        return require('assets',id)
    return store.update('assets',id,trashed_at=None,trashed_by_job=None)

@app.post(PREFIX + '/assets', status_code=201)
async def upload_asset(file: UploadFile = File()):
    return import_image(store, await file.read(MAX_UPLOAD+1), file.filename or 'Imported image')

@app.get(PREFIX + '/assets/{id}/file')
def asset_file(id: str):
    require('assets', id)
    return FileResponse(asset_path(store, id), media_type='image/png')

@app.get(PREFIX + '/assets/{id}/thumb')
def asset_thumb(id: str):
    """Small cached WebP preview for grids; the original PNG is never changed."""
    with store.lock:
        require('assets', id)
        source = asset_path(store, id)
        thumb = THUMBS / f'{id}.webp'
        if not thumb.exists() or thumb.stat().st_mtime < source.stat().st_mtime:
            from PIL import Image
            THUMBS.mkdir(parents=True, exist_ok=True)
            with Image.open(source) as image:
                image.thumbnail((640, 640), Image.Resampling.LANCZOS)
                temp = thumb.with_suffix('.tmp')
                image.convert('RGBA' if 'A' in image.getbands() else 'RGB').save(temp, format='WEBP', quality=82, method=4)
                temp.replace(thumb)
        return FileResponse(thumb, media_type='image/webp', headers={'Cache-Control': 'private, max-age=86400'})

@app.get(PREFIX + '/documents')
def list_documents():
    return store.list('documents')

@app.post(PREFIX + '/documents', status_code=201)
def create_document(doc: Document):
    if store.get('documents', doc.id):
        raise HTTPException(409, 'Document already exists')
    return documents.save(doc, 'Create document')

@app.post(PREFIX + '/documents/import', status_code=201)
async def import_document(file: UploadFile = File()):
    return documents.open_archive(await file.read(100*1024*1024+1))

@app.get(PREFIX + '/documents/{id}')
def get_document(id: str):
    return require('documents', id)

@app.patch(PREFIX + '/documents/{id}')
def update_document(id: str, doc: Document):
    require('documents', id)
    if id != doc.id:
        raise HTTPException(422, 'Document IDs do not match')
    return documents.save(doc)

@app.delete(PREFIX + '/documents/{id}', status_code=204)
def delete_document(id: str):
    require('documents', id)
    store.delete('documents', id)
    store.delete('history', id)

@app.post(PREFIX + '/documents/{id}/duplicate', status_code=201)
def duplicate_document(id: str):
    doc = Document.model_validate(require('documents', id))
    doc.id = uid()
    doc.name += ' copy'
    return documents.save(doc, 'Duplicate document')

@app.post(PREFIX + '/documents/{id}/save')
def native_save(id: str):
    require('documents', id)
    path = documents.archive(id)
    return FileResponse(path, media_type='application/zip', filename=f'composition-{id[:8]}.aics')

@app.post(PREFIX + '/documents/{id}/export')
async def export_image(id: str, format: str = 'png', file: UploadFile = File()):
    # The same Konva renderer produces preview and export; no divergent compositor.
    from PIL import Image
    require('documents', id)
    if format not in {'png', 'jpeg', 'webp', 'tiff'}:
        raise HTTPException(422, 'Unsupported export format')
    raw = await file.read(MAX_UPLOAD+1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, 'Export exceeds 30 MB')
    with Image.open(io.BytesIO(raw)) as image:
        if image.width * image.height > 40_000_000:
            raise HTTPException(422, 'Export exceeds 40 megapixels')
        image.load()
        if format == 'jpeg':
            bg = Image.new('RGB', image.size, 'white')
            bg.paste(image, mask=image.getchannel('A') if image.mode == 'RGBA' else None)
            image = bg
        path = DATA / 'exports' / f'{id}.{format}'
        image.save(path, format=format.upper(), **({'quality': 95} if format in {'jpeg', 'webp'} else {}))
    return FileResponse(path, filename=f'composition.{format}')

@app.get(PREFIX + '/documents/{id}/history')
def history(id: str):
    require('documents', id)
    return store.get('history', id)

@app.post(PREFIX + '/documents/{id}/undo')
def undo(id: str):
    require('documents', id)
    return documents.travel(id, -1)

@app.post(PREFIX + '/documents/{id}/redo')
def redo(id: str):
    require('documents', id)
    return documents.travel(id, 1)

@app.get(PREFIX + '/campaigns')
def campaigns():
    return store.list('campaigns')

@app.post(PREFIX + '/campaigns')
def save_campaign(campaign: Campaign):
    for id in campaign.document_ids:
        require('documents', id)
    return store.put('campaigns', campaign.model_dump())

@app.get(PREFIX + '/presets')
def presets():
    return store.list('presets')

@app.post(PREFIX + '/presets')
def save_preset(preset: Preset):
    return store.put('presets', preset.model_dump())

@app.delete(PREFIX + '/presets/{id}', status_code=204)
def delete_preset(id: str):
    require('presets', id)
    store.delete('presets', id)

# Build once to serve the full local app from a single localhost process.
dist = ROOT / 'frontend/dist'
if dist.exists():
    app.mount('/', StaticFiles(directory=dist, html=True), name='frontend')
