"""Studio job coordination; all AI inference is owned by the shared ComfyUI server."""
import queue
import random
import threading
import time

from PIL import Image, ImageDraw

from .assets import asset_path
from .comfy_adapter import run_background, run_image, run_upscale, run_video, save_result
from .comfy_client import comfy
from .model_catalog import install_model, server_catalog
from .schemas import uid
from .storage import now
from .telemetry import current_submitter


class Cancelled(Exception):
    pass


class Detached(Exception):
    pass


class Runtime:
    def __init__(self, store):
        self.store = store
        self.queue = queue.Queue(maxsize=32)
        self.stop = threading.Event()
        self.cancelled = set()
        self.loaded = None
        self.worker = None
        self.current_job_id = None

    def start(self):
        pending = []
        for job in reversed(self.store.all('jobs')):
            if job['status'] not in {'queued', 'running', 'cancelling'}:
                continue
            if job['type'] == 'install' or job['status'] != 'queued' and not job.get('comfy_runs'):
                self.store.update('jobs', job['id'], status='failed', stage='Interrupted by previous shutdown',
                                  error='This previous local operation cannot be resumed.', completed_at=now())
                continue
            if job['status'] == 'cancelling':
                self.cancelled.add(job['id'])
            pending.append(job)
        # Recovery can contain more jobs than a new submission burst allows.
        self.queue = queue.Queue(maxsize=max(32, len(pending)))
        for job in sorted(pending, key=lambda item: (not bool(item.get('comfy_runs')), item.get('created_at', ''))):
            self.queue.put_nowait(job['id'])
        for event in self.store.all('analytics_events'):
            if event['status'] in {'queued', 'running', 'cancelling'}:
                self.store.update('analytics_events', event['id'], status='failed', stage='Interrupted by previous shutdown',
                                  error='Prompt expansion interrupted by Studio shutdown; its ComfyUI prompt was left untouched.', completed_at=now())
        self.worker = threading.Thread(target=self.run, daemon=True, name='studio-comfy-coordinator')
        self.worker.start()

    def close(self):
        self.stop.set()
        if self.worker:
            self.worker.join(timeout=10)

    def submit(self, payload, kind='generation'):
        id = uid()
        if payload.get('seed') == -1:
            payload['seed'] = random.SystemRandom().randrange(4294967296)
        job = {'id': id, 'type': kind, 'status': 'queued', 'stage': 'Waiting to submit to ComfyUI', 'progress': 0,
               'payload': payload, 'submitter': current_submitter(), 'result': None, 'error': None,
               'created_at': now(), 'started_at': None, 'completed_at': None, 'metrics': {}}
        self.store.put('jobs', job)
        try:
            self.queue.put_nowait(id)
        except queue.Full:
            self.store.delete('jobs', id)
            raise ValueError('Queue is full. Wait for existing jobs to finish.')
        return job

    def cancel(self, id):
        job = self.store.get('jobs', id)
        if job is None:
            raise ValueError('Job not found.')
        if job['status'] in {'queued', 'running', 'cancelling'}:
            self.cancelled.add(id)
            return self.store.update('jobs', id, status='cancelling', stage='Cancelling this Studio job')
        return job

    def check(self, id):
        if self.stop.is_set():
            raise Detached()
        if id in self.cancelled:
            raise Cancelled()

    def cancel_remote(self, id):
        runs = self.store.get('jobs', id).get('comfy_runs', {})
        while runs and not self.stop.is_set():
            try:
                for prompt_id in runs.values():
                    comfy.cancel(prompt_id)
                state = comfy.request('GET', '/queue').json()
            except ValueError:
                self.store.update('jobs', id, stage='Waiting for ComfyUI to confirm cancellation')
                time.sleep(1)
                continue
            if not any(item[1] in runs.values() for item in state.get('queue_running', []) + state.get('queue_pending', [])):
                return
            time.sleep(.5)
        if self.stop.is_set():
            raise Detached()

    def run(self):
        while not self.stop.is_set():
            try:
                id = self.queue.get(timeout=.3)
            except queue.Empty:
                continue
            self.current_job_id = id
            started = time.perf_counter()
            try:
                self.check(id)
                job = self.store.get('jobs', id)
                p = job['payload']
                self.store.update('jobs', id, status='running', started_at=job.get('started_at') or now(), stage='Connecting to ComfyUI')
                result = job.get('comfy_result')
                if result is None:
                    if job['type'] == 'install':
                        result = install_model(p['model_id'], lambda **values: self.store.update('jobs', id, **values), lambda: self.check(id))
                        comfy.information(refresh=True)
                    elif job['type'] == 'background':
                        result = run_background(self, id, p)
                    elif job['type'] == 'video':
                        result = run_video(self, id, p)
                    elif job['type'] == 'upscale':
                        result = run_upscale(self, id, p)
                    elif p.get('operation') == 'upscale':
                        with Image.open(asset_path(self.store, p['asset_id'])) as source:
                            image = source.convert('RGBA')
                        size = (image.width * p['factor'], image.height * p['factor'])
                        if size[0] * size[1] > 40_000_000:
                            raise ValueError('Upscale output exceeds 40 megapixels.')
                        result = save_result(self, id, {**p, 'mask_id': None}, image.resize(size, Image.Resampling.LANCZOS))
                    elif p.get('model') == 'diagnostic':
                        result = save_result(self, id, p, self.diagnostic(id, p))
                    else:
                        result = run_image(self, id, p)
                self.check(id)
                metrics = {**self.store.get('jobs', id)['metrics'], 'processing_seconds': round(time.perf_counter() - started, 3)}
                self.store.update('jobs', id, status='completed', stage='Complete', progress=100, completed_at=now(), result=result, metrics=metrics)
            except Detached:
                break
            except Cancelled:
                try:
                    self.cancel_remote(id)
                except Detached:
                    break
                self.store.update('jobs', id, status='cancelled', stage='Cancelled', completed_at=now())
            except Exception as exc:
                self.store.update('jobs', id, status='failed', stage='Failed', error=f'{type(exc).__name__}: {str(exc)[:1600]}', completed_at=now())
            finally:
                self.cancelled.discard(id)
                self.current_job_id = None
                self.queue.task_done()

    def diagnostic(self, id, p):
        image = Image.new('RGB', (p['width'], p['height']), '#151a23')
        draw = ImageDraw.Draw(image)
        rng = random.Random(p['seed'])
        for _ in range(70):
            self.check(id)
            x, y = rng.randrange(image.width), rng.randrange(image.height)
            radius = rng.randrange(10, 100)
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=(rng.randrange(150, 240), 155, 75), width=3)
        draw.rectangle((20, 20, min(image.width-20, 500), 85), fill='#151a23')
        draw.text((30, 35), 'DIAGNOSTIC / NOT AN AI GENERATION', fill='#ead7a1')
        draw.text((30, 55), f'Seed {p["seed"]}', fill='white')
        return image

    def models(self):
        return server_catalog(self.store)
