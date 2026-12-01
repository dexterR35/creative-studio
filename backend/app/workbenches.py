"""Creative Studio host for the existing ComfyUI camera, motion and scene controllers."""
import asyncio
import json
import re
import uuid
from html.parser import HTMLParser
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from websockets import connect
from websockets.exceptions import ConnectionClosed

from . import remote
from .assets import asset_path, import_image
from .config import ROOT, COMFY_PORTABLE, COMFY_URL
from .storage import now

PORTABLE = COMFY_PORTABLE
WEB = PORTABLE / 'ComfyUI/custom_nodes/ComfyUI-Camera-Studio/web'
UPSTREAM = COMFY_URL
PREFIX = '/api/v1/workbenches'
PROXY = PREFIX + '/comfy'
STATIC = PREFIX + '/static/'
PAGES = {'camera': 'index.html', 'motion': 'animation.html', 'scene': 'scene.html'}
ASSETS = {'style.css', 'animation.css', 'scene.css', 'app.js', 'animation.js', 'scene.js', 'camera.js',
          'masking.js', 'three.module.js', 'OrbitControls.js', 'THREE-LICENSE.txt'}
CONFIGS = {'camera': '/camera-studio/api/config', 'motion': '/camera-studio/animation/api/config', 'scene': '/scene-studio/api/config'}
GET_PATH = re.compile(r'(?:/queue|/view|/history/[a-fA-F0-9-]+|/camera-studio/(?:animation/)?api/config|/scene-studio/api/config)')
POST_PATHS = {'/prompt', '/queue', '/interrupt', '/upload/image', '/camera-studio/api/graph',
              '/camera-studio/api/example', '/camera-studio/api/zip', '/scene-studio/api/graph',
              '/scene-studio/api/extract', '/scene-studio/api/reuse',
              *('/camera-studio/animation/api/' + name for name in ('plan', 'graph', 'frame', 'mask-graph', 'finalize'))}


def rewrite(source):
    for path in ('/camera-studio/static/', '/scene-studio/static/'):
        source = source.replace(path, STATIC)
    for path in ('/camera-studio/animation/api/', '/camera-studio/api/', '/scene-studio/api/'):
        source = source.replace(path, PROXY + path)
    source = re.sub(r'''(?<=["'`])/(view\?|upload/image|history/|prompt(?=["'`])|queue(?=["'`])|interrupt(?=["'`]))''', PROXY + r'/\1', source)
    return source.replace('}/ws?clientId=', '}/ws/workbenches?clientId=')


class WorkspaceHTML(HTMLParser):
    """Hide standalone chrome while preserving IDs used by the existing controllers."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get('class', '').split()
        hidden = tag == 'footer' or any(name in classes for name in ('topbar', 'page-title', 'studio-tabs', 'source-footer'))
        text = self.get_starttag_text()
        self.parts.append(text[:-1] + ' hidden style="display:none!important">' if hidden else text)

    def handle_startendtag(self, tag, attrs):
        self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag):
        self.parts.append(f'</{tag}>')

    def handle_data(self, data):
        self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f'&{name};')

    def handle_charref(self, name):
        self.parts.append(f'&#{name};')

    def handle_decl(self, decl):
        self.parts.append(f'<!{decl}>')


async def upstream_json(path):
    async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
        try:
            response = await client.get(UPSTREAM + path)
        except httpx.RequestError:
            raise HTTPException(503, 'The shared ComfyUI engine on port 8188 is unavailable.')
        if response.is_error:
            raise HTTPException(response.status_code, 'This workspace needs the ComfyUI Studio extension. Restart ComfyUI after rendering finishes.' if response.status_code == 404 else 'ComfyUI could not complete this request.')
        return response.json()


def create_router(store):
    router = APIRouter()

    @router.get(PREFIX + '/status')
    async def status():
        async def one(name, path):
            try:
                return name, {'available': True, 'config': await upstream_json(path)}
            except HTTPException as exc:
                return name, {'available': False, 'message': exc.detail}
        return dict(await asyncio.gather(*(one(name, path) for name, path in CONFIGS.items())))

    @router.get(PREFIX + '/page/{studio}')
    def page(studio: str):
        if studio not in PAGES:
            raise HTTPException(404)
        source = WEB / PAGES[studio]
        if not source.is_file():
            raise HTTPException(503, 'Studio workspace files are missing. Check AICS_COMFY_PORTABLE_DIR.')
        parser = WorkspaceHTML()
        parser.feed(source.read_text(encoding='utf-8'))
        html = rewrite(''.join(parser.parts))
        html = re.sub(r'<title>.*?</title>', '<title>Creative Studio</title>', html)
        html = html.replace('</head>', f'<link rel="stylesheet" href="{STATIC}palette.css"><link rel="stylesheet" href="{STATIC}workbench.css"></head>')
        html = html.replace('<body>', f'<body data-studio="{studio}">')
        html = html.replace('</body>', f'<script type="module" src="{STATIC}workbench.js"></script></body>')
        return HTMLResponse(html, headers={'Cache-Control': 'no-store'})

    @router.get(PREFIX + '/static/{name}')
    def static(name: str):
        local = {'palette.css': ROOT / 'frontend/src/colors.css', 'workbench.css': ROOT / 'frontend/src/ComfyWorkbench.css',
                 'workbench.js': ROOT / 'frontend/src/comfy-workbench.js'}
        if name in local:
            return FileResponse(local[name], headers={'Cache-Control': 'no-cache'})
        if name not in ASSETS or not (WEB / name).is_file():
            raise HTTPException(404)
        if name.endswith('.js') and name != 'three.module.js':
            source = rewrite((WEB / name).read_text(encoding='utf-8'))
            # Use the current Studio canvas color for the two WebGL workspaces.
            source = source.replace('0x101820', '0x171717').replace('0x10191f', '0x171717')
            if name == 'camera.js':
                source = source.replace('if(document.hidden)return;', 'if(document.hidden||window.creativeWorkbenchHidden)return;')
            exports = {
                'app.js': '{useImage:setSource,isBusy:()=>busy}',
                'animation.js': '{useImage:setImage,isBusy:()=>busy||starting}',
                'scene.js': '{useImage:loadSource,isBusy:()=>busy}',
            }
            if name in exports:
                source = source.replace('\ninit();', '\ninit().finally(()=>{window.creativeWorkbenchReady=true;});')
                source = source.replace("init().catch(error=>status(error.message,'Open an image to start a fresh scene.'));",
                                        "init().catch(error=>status(error.message,'Open an image to start a fresh scene.')).finally(()=>{window.creativeWorkbenchReady=true;});")
                source += '\nwindow.creativeWorkbench=' + exports[name] + ';\n'
            return Response(source, media_type='text/javascript', headers={'Cache-Control': 'no-cache'})
        return FileResponse(WEB / name, headers={'Cache-Control': 'no-cache'})

    @router.post(PREFIX + '/import-image')
    async def import_result(request: Request):
        body = await request.json()
        media = body.get('media', {})
        if not isinstance(media, dict):
            raise HTTPException(422, 'Choose a generated Studio PNG.')
        subfolder = str(media.get('subfolder', '')).replace('\\', '/')
        filename = str(media.get('filename', ''))
        if (media.get('type', 'output') != 'output' or subfolder.split('/')[0] != 'Camera_Studio'
                or '..' in subfolder.split('/') or '/' in filename or '\\' in filename
                or not filename.lower().endswith('.png')):
            raise HTTPException(422, 'Choose a generated Studio PNG.')
        identity = json.dumps([subfolder, filename])
        existing = store.get('workbench_assets', identity)
        if existing and store.get('assets', existing['asset_id']):
            return store.update('assets', existing['asset_id'], trashed_at=None, trashed_by_job=None)
        async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
            try:
                async with client.stream('GET', UPSTREAM + '/view', params={'filename': filename, 'subfolder': subfolder, 'type': 'output'}) as response:
                    if response.is_error:
                        raise HTTPException(404, 'The generated image is no longer available.')
                    raw = bytearray()
                    async for chunk in response.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw) > 30 * 1024 * 1024:
                            raise HTTPException(413, 'Image exceeds the asset library’s 30 MB limit.')
            except httpx.RequestError:
                raise HTTPException(503, 'ComfyUI is unavailable.')
        asset = await asyncio.to_thread(import_image, store, bytes(raw), filename)
        store.put('workbench_assets', {'id': identity, 'asset_id': asset['id']})
        return asset

    @router.post(PREFIX + '/source/{asset_id}')
    async def source(asset_id: str):
        try:
            path = asset_path(store, asset_id)
        except ValueError as exc:
            raise HTTPException(404, str(exc))
        async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
            try:
                with path.open('rb') as image:
                    response = await client.post(UPSTREAM + '/upload/image', files={'image': (path.name, image, 'image/png')},
                                                 data={'subfolder': 'camera_studio/creative', 'overwrite': 'false'})
            except httpx.RequestError:
                raise HTTPException(503, 'ComfyUI is unavailable.')
        if response.is_error:
            raise HTTPException(502, 'ComfyUI could not receive this asset.')
        return response.json()

    @router.api_route(PROXY + '/{path:path}', methods=['GET', 'POST'])
    async def proxy(path: str, request: Request):
        path = '/' + path
        if not (request.method == 'GET' and GET_PATH.fullmatch(path) or request.method == 'POST' and path in POST_PATHS):
            raise HTTPException(404)
        body = None
        if request.method == 'POST' and path != '/upload/image':
            raw = bytearray()
            async for chunk in request.stream():
                raw.extend(chunk)
                if len(raw) > 1024 * 1024:
                    raise HTTPException(413, 'Workspace request is too large.')
            body = json.loads(raw or b'{}')
            if not isinstance(body, dict):
                raise HTTPException(422, 'Expected a workspace operation.')
        if path == '/prompt':
            prompt_id = body.setdefault('prompt_id', str(uuid.uuid4()))
            if not isinstance(prompt_id, str) or not re.fullmatch(r'[a-fA-F0-9-]{32,36}', prompt_id):
                raise HTTPException(422, 'Invalid prompt id.')
            if store.get('workbench_prompts', prompt_id):
                return {'prompt_id': prompt_id, 'node_errors': {}}
        if path in {'/queue', '/interrupt'} and body is not None:
            ids = body.get('delete') if path == '/queue' else [body.get('prompt_id')]
            if (set(body) != ({'delete'} if path == '/queue' else {'prompt_id'}) or not isinstance(ids, list)
                    or not ids or any(not isinstance(id, str) or not store.get('workbench_prompts', id) for id in ids)):
                raise HTTPException(403, 'Only jobs submitted from Creative Studio can be cancelled here.')
            if path == '/interrupt':
                queue = await upstream_json('/queue')
                if not any(item[1] == ids[0] for item in queue.get('queue_running', [])):
                    return Response(status_code=204)
        client = httpx.AsyncClient(timeout=httpx.Timeout(660, connect=5), trust_env=False)
        headers = {'Content-Type': request.headers['content-type']} if 'content-type' in request.headers else {}

        async def upload_body():
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > 1024 ** 3:
                    raise HTTPException(413, 'Uploads are limited to 1 GB.')
                yield chunk

        content = upload_body() if path == '/upload/image' else json.dumps(body).encode() if body is not None else None
        try:
            upstream = await client.send(client.build_request(request.method, UPSTREAM + path, params=request.query_params,
                                                              headers=headers, content=content), stream=True)
        except httpx.RequestError:
            await client.aclose()
            return Response(json.dumps({'error': 'ComfyUI is unavailable. Reconnect after the current render finishes.'}), status_code=503, media_type='application/json')
        if path == '/prompt' and upstream.is_success:
            result = await upstream.aread()
            record = json.loads(result)
            if record.get('prompt_id'):
                store.put('workbench_prompts', {'id': record['prompt_id'], 'created_at': now()})
            await upstream.aclose()
            await client.aclose()
            return Response(result, media_type='application/json', status_code=upstream.status_code)

        async def stream():
            try:
                async for chunk in upstream.aiter_bytes():
                    yield chunk
            finally:
                await upstream.aclose()
                await client.aclose()
        return StreamingResponse(stream(), status_code=upstream.status_code,
                                 headers={key: value for key, value in upstream.headers.items() if key in {'content-type', 'content-disposition'}},
                                 media_type=upstream.headers.get('content-type'))

    @router.websocket('/ws/workbenches')
    async def socket(websocket: WebSocket):
        if (not remote.origin_allowed(websocket.headers, websocket.headers.get('origin'))
                or remote.is_remote(websocket.headers) and not (remote.enabled() and remote.tunnel_host(remote.host_of(websocket.headers)) and remote.authenticated(websocket.cookies))):
            await websocket.close(code=1008)
            return
        client_id = websocket.query_params.get('clientId', '')
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}', client_id):
            await websocket.close(code=1008)
            return
        await websocket.accept()
        try:
            async with connect('ws://127.0.0.1:8188/ws?clientId=' + client_id, max_size=32 * 1024 * 1024) as upstream:
                async def receive():
                    while True:
                        await websocket.receive_text()
                async def send():
                    async for message in upstream:
                        if isinstance(message, bytes):
                            await websocket.send_bytes(message)
                        else:
                            await websocket.send_text(message)
                tasks = [asyncio.create_task(receive()), asyncio.create_task(send())]
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (OSError, ConnectionClosed, WebSocketDisconnect):
            pass
        finally:
            try:
                await websocket.close()
            except RuntimeError:
                pass

    return router
