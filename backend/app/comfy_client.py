"""Transport to the existing ComfyUI engine. This module never starts an inference process."""
import io
import json
import threading
import time
from contextlib import suppress

import httpx
from PIL import Image
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

from .config import COMFY_URL

MODEL_INPUTS = {
    'diffusion_models': ('UNETLoader', 'unet_name'),
    'diffusion_models_gguf': ('UnetLoaderGGUF', 'unet_name'),
    'text_encoders': ('CLIPLoader', 'clip_name'),
    'vae': ('VAELoader', 'vae_name'),
    'loras': ('LoraLoaderModelOnly', 'lora_name'),
    'upscale_models': ('UpscaleModelLoader', 'model_name'),
    'latent_upscale_models': ('LatentUpscaleModelLoader', 'model_name'),
    'diffusers': ('DiffusersLoader', 'model_path'),
    'birefnet': ('CreativeStudioBiRefNet', 'weights'),
}


class ComfyUnavailable(ValueError):
    pass


class ComfyClient:
    def __init__(self):
        self._info = {}
        self._checked_at = 0
        self._info_lock = threading.Lock()

    def request(self, method, path, **kwargs):
        try:
            with httpx.Client(timeout=30, trust_env=False) as client:
                response = client.request(method, COMFY_URL + path, **kwargs)
        except httpx.RequestError as exc:
            raise ComfyUnavailable('The shared ComfyUI engine on port 8188 is unavailable.') from exc
        if response.is_error:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text[:500]
            raise ValueError(f'ComfyUI rejected the request ({response.status_code}): {str(detail)[:1600]}')
        return response

    def information(self, *, refresh=False):
        with self._info_lock:
            if refresh or time.monotonic() - self._checked_at > (20 if self._info else 3):
                try:
                    self._info = self.request('GET', '/object_info').json()
                except ValueError:
                    self._info = {}
                self._checked_at = time.monotonic()
            return self._info

    def choices(self, category):
        kind, field = MODEL_INPUTS[category]
        info = self.information().get(kind, {}).get('input', {})
        spec = info.get('required', {}).get(field) or info.get('optional', {}).get(field)
        if not spec:
            return []
        return spec[0] if isinstance(spec[0], list) else spec[1].get('options', []) if spec[0] == 'COMBO' else []

    def model_name(self, category, filename):
        choices = self.choices(category)
        matches = [name for name in choices if name == filename or name.replace('\\', '/').rsplit('/', 1)[-1] == filename]
        if not matches:
            raise ValueError(f'ComfyUI cannot see {filename}. Check its model folders and the Creative Studio extension.')
        return matches[0]

    def upload(self, image, name):
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        result = self.request('POST', '/upload/image', files={'image': (name + '.png', buffer.getvalue(), 'image/png')},
                              data={'subfolder': 'creative_studio', 'overwrite': 'false'}).json()
        return '/'.join(part for part in (result.get('subfolder'), result['name']) if part)

    def image(self, media):
        response = self.request('GET', '/view', params=self._media(media))
        with Image.open(io.BytesIO(response.content)) as source:
            return source.convert('RGBA')

    def download(self, media, target):
        temporary = target.with_suffix('.part')
        try:
            with httpx.Client(timeout=120, trust_env=False) as client:
                with client.stream('GET', COMFY_URL + '/view', params=self._media(media)) as response:
                    response.raise_for_status()
                    with temporary.open('wb') as destination:
                        for chunk in response.iter_bytes(1024 * 1024):
                            destination.write(chunk)
            temporary.replace(target)
        except httpx.HTTPError as exc:
            raise ValueError('Could not retrieve the completed ComfyUI output. Its prompt id was retained.') from exc
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _media(media):
        return {key: media.get(key, 'output' if key == 'type' else '') for key in ('filename', 'subfolder', 'type')}

    def cancel(self, prompt_id):
        # Never send a global interrupt or queue clear: other interfaces share this engine.
        self.request('POST', '/queue', json={'delete': [prompt_id]})
        queue = self.request('GET', '/queue').json()
        if any(item[1] == prompt_id for item in queue.get('queue_running', [])):
            self.request('POST', '/interrupt', json={'prompt_id': prompt_id})

    def execute(self, graph, prompt_id, *, resume=False, check=lambda: None, update=lambda **values: None, submitted=lambda: None):
        if not resume:
            info = self.information()
            missing = sorted({node['class_type'] for node in graph.values()} - info.keys())
            if not info:
                raise ValueError('Connect the shared ComfyUI engine on port 8188 before generating.')
            if missing:
                raise ValueError('ComfyUI is missing nodes: ' + ', '.join(missing) + '. Load the required extension after your active render finishes.')
        check()
        socket = None
        try:
            try:
                socket = connect(COMFY_URL.replace('http:', 'ws:') + '/ws?clientId=creative_' + prompt_id,
                                 open_timeout=5, max_size=32 * 1024 * 1024, proxy=None)
            except (OSError, TimeoutError, ConnectionClosed, InvalidHandshake):
                pass  # History polling still completes the same submitted prompt.
            if not resume:
                # Persist the identity before sending, so a lost reply never causes an automatic second submission.
                submitted()
                try:
                    self.request('POST', '/prompt', json={'prompt_id': prompt_id, 'prompt': graph, 'client_id': 'creative_' + prompt_id,
                                                         'extra_data': {'creative_studio': True}})
                except ComfyUnavailable:
                    update(stage='Submission reply lost · checking the saved ComfyUI prompt id')
            checked_at = 0
            missing_count = 0
            while True:
                check()
                if time.monotonic() - checked_at >= 2:
                    checked_at = time.monotonic()
                    try:
                        history = self.request('GET', '/history/' + prompt_id).json().get(prompt_id)
                        queue = None if history else self.request('GET', '/queue').json()
                    except ValueError:
                        update(stage='Reconnecting to ComfyUI · the submitted job is retained')
                        time.sleep(1)
                        continue
                    if history:
                        status = history.get('status', {})
                        if status.get('status_str') == 'error':
                            messages = status.get('messages', [])
                            detail = next((data.get('exception_message') for kind, data in messages if kind == 'execution_error'), None)
                            interrupted = any(kind == 'execution_interrupted' for kind, data in messages)
                            if interrupted:
                                raise ValueError('This ComfyUI job was interrupted.')
                            raise ValueError('ComfyUI generation failed: ' + str(detail or messages)[-1200:])
                        if status.get('completed'):
                            return history
                    else:
                        running = any(item[1] == prompt_id for item in queue.get('queue_running', []))
                        pending = any(item[1] == prompt_id for item in queue.get('queue_pending', []))
                        missing_count = 0 if running or pending else missing_count + 1
                        if missing_count >= 3:
                            raise ValueError('The submitted prompt is absent from ComfyUI queue and history. It was not submitted again.')
                        if pending:
                            update(stage='Waiting in the shared ComfyUI queue')
                        elif running:
                            update(stage='ComfyUI is executing this workflow')
                if socket is None:
                    time.sleep(.5)
                    continue
                try:
                    raw = socket.recv(timeout=.5)
                except TimeoutError:
                    continue
                except ConnectionClosed:
                    socket.close()
                    socket = None
                    continue
                if not isinstance(raw, str):
                    continue
                message = json.loads(raw)
                data = message.get('data') or {}
                if data.get('prompt_id') != prompt_id:
                    continue
                if message['type'] == 'progress':
                    update(stage=f'ComfyUI sampling · {data["value"]} / {data["max"]}',
                           progress=min(94, 5 + 89 * data['value'] / max(1, data['max'])))
                elif message['type'] == 'executing' and data.get('node') in graph:
                    node = graph[data['node']]
                    update(stage=node.get('_meta', {}).get('title', node['class_type']))
        finally:
            if socket is not None:
                with suppress(ConnectionClosed, OSError):
                    socket.close()


comfy = ComfyClient()
