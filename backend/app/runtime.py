"""One coordinated GPU worker. Adapters do not depend on HTTP or documents."""
import gc
import hashlib
import json
import queue
import random
import threading
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from .config import MODEL
from .schemas import uid
from .storage import now
from .assets import asset_path, save_image
from .model_catalog import CATALOG, install_model, native_catalog
from .native_adapter import run_native
from .background import remove_background
from .telemetry import current_submitter

class Cancelled(Exception):
    pass

class Runtime:
    def __init__(self, store):
        self.store = store
        self.queue = queue.Queue(maxsize=32)
        # Official prompt expansion shares the card with this worker.
        self.gpu_lock = threading.Lock()
        self.stop = threading.Event()
        self.cancelled = set()
        self.pipe = None
        self.loaded = None
        self.worker = None
        self.current_job_id = None

    def start(self):
        for kind in ('jobs', 'analytics_events'):
            for job in self.store.all(kind):
                if job['status'] in {'queued', 'running', 'cancelling'}:
                    self.store.update(kind, job['id'], status='failed', stage='Interrupted by previous shutdown', error='The application stopped before this job completed.', completed_at=now())
        self.worker = threading.Thread(target=self.run, daemon=True, name='aics-gpu-worker')
        self.worker.start()

    def close(self):
        self.stop.set()
        if self.worker:
            self.worker.join(timeout=10)

    def submit(self, payload, kind='generation'):
        id = uid()
        if payload.get('seed') == -1:
            payload['seed'] = random.SystemRandom().randrange(4294967296)
        job = {'id': id, 'type': kind, 'status': 'queued', 'stage': 'Waiting for worker', 'progress': 0, 'payload': payload, 'submitter': current_submitter(), 'result': None, 'error': None, 'created_at': now(), 'started_at': None, 'completed_at': None, 'metrics': {}}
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
            return self.store.update('jobs', id, status='cancelling', stage='Cancellation requested')
        return job

    def check(self, id):
        if id in self.cancelled or self.stop.is_set():
            raise Cancelled()

    def unload(self):
        self.pipe = None
        self.loaded = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass

    def load_sdxl(self):
        if self.pipe is not None:
            return
        if not (MODEL / 'model_index.json').exists():
            raise ValueError('SDXL is not installed. Run scripts/install-model.ps1 first, or choose Diagnostic to test the app.')
        import torch
        from diffusers import StableDiffusionXLPipeline
        if not torch.cuda.is_available():
            raise ValueError('CUDA is unavailable. Install the GPU dependencies and verify the NVIDIA driver.')
        # No Hub access or downloaded Python is allowed at inference time.
        pipe = StableDiffusionXLPipeline.from_pretrained(str(MODEL), torch_dtype=torch.float16, use_safetensors=True, variant='fp16', local_files_only=True)
        pipe.enable_model_cpu_offload()
        pipe.enable_vae_tiling()
        self.pipe = pipe
        self.loaded = 'sdxl'

    def generate(self, id, p):
        self.check(id)
        if p['model'] == 'diagnostic':
            # An explicitly labelled deterministic CPU image, never presented as AI.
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
        self.store.update('jobs', id, stage='Loading SDXL (first run takes longer)')
        before = time.perf_counter()
        self.load_sdxl()
        import torch
        torch.cuda.reset_peak_memory_stats()
        self.store.update('jobs', id, metrics={'model_load_seconds': round(time.perf_counter()-before, 3)})
        def callback(pipe, step, timestep, kwargs):
            self.check(id)
            self.store.update('jobs', id, progress=round((step + 1) / p['steps'] * 95, 1), stage=f'Diffusion step {step+1} / {p["steps"]}')
            return kwargs
        # CPU generator avoids device-specific RNG differences; exact cross-platform identity is not promised.
        return self.pipe(prompt=p['prompt'], negative_prompt=p['negative_prompt'], width=p['width'], height=p['height'], num_inference_steps=p['steps'], guidance_scale=p['guidance'], generator=torch.Generator(device='cpu').manual_seed(p['seed']), callback_on_step_end=callback).images[0]

    def run(self):
        while not self.stop.is_set():
            try:
                id = self.queue.get(timeout=.3)
            except queue.Empty:
                continue
            self.current_job_id = id
            started = time.perf_counter()
            gpu_locked = False
            try:
                self.check(id)
                job = self.store.get('jobs', id)
                if job['type'] != 'install':
                    self.gpu_lock.acquire()
                    gpu_locked = True
                    self.check(id)
                    started = time.perf_counter()
                self.store.update('jobs', id, status='running', started_at=now(), stage='Starting')
                if job['type'] == 'unload':
                    self.unload()
                    result = {'unloaded': True}
                elif job['type'] == 'install':
                    result = install_model(job['payload']['model_id'],lambda **values:self.store.update('jobs',id,**values),lambda:self.check(id))
                elif job['type'] == 'background':
                    result = remove_background(self,id,job['payload'])
                elif job['type'] in {'video','upscale'} or job['payload'].get('model') in {'qwen21','qwen21-full','flux2-klein-4b','flux3-klein','flux3-klein-base','z-image-turbo'}:
                    result = run_native(self,id,job['payload'])
                else:
                    image = self.edit(id, job['payload']) if job['type'] == 'editing' else self.generate(id, job['payload'])
                    self.check(id)
                    self.store.update('jobs', id, stage='Saving asset', progress=97)
                    source_asset=mask_asset=None
                    if isinstance(image,tuple):
                        source,mask=image
                        source_asset=save_image(self.store,source,name='AI fill source',generation_id=id)
                        mask_asset=save_image(self.store,mask,name='AI fill mask',generation_id=id)
                        image=source.convert('RGBA');image.putalpha(mask)
                    asset = save_image(self.store, image, name=job['payload']['prompt'][:80], generation_id=id)
                    result = {'asset_id': asset['id'], 'url': asset['url']}
                    if source_asset and mask_asset:
                        result.update(source_asset_id=source_asset['id'],mask_id=mask_asset['id'])
                job = self.store.get('jobs', id)
                metrics = {**job['metrics'], 'processing_seconds': round(time.perf_counter()-started, 3)}
                try:
                    import torch
                    if torch.cuda.is_available() and 'peak_vram_mb' not in metrics:
                        metrics['peak_vram_mb'] = round(torch.cuda.max_memory_allocated()/1024**2)
                except ImportError:
                    pass
                self.store.update('jobs', id, status='completed', stage='Complete', progress=100, completed_at=now(), result=result, metrics=metrics)
            except Cancelled:
                self.store.update('jobs', id, status='cancelled', stage='Cancelled', completed_at=now())
            except Exception as exc:
                if gpu_locked:
                    self.unload()
                self.store.update('jobs', id, status='failed', stage='Failed', error=f'{type(exc).__name__}: {str(exc)[:1200]}', completed_at=now())
            finally:
                if gpu_locked:
                    self.gpu_lock.release()
                self.cancelled.discard(id)
                self.current_job_id = None
                self.queue.task_done()

    def edit(self, id, p):
        self.check(id)
        with Image.open(asset_path(self.store, p['asset_id'])) as source:
            original = source.convert('RGB')
        if p['operation'] == 'upscale':
            size = (original.width*p['factor'], original.height*p['factor'])
            if size[0]*size[1] > 40_000_000:
                raise ValueError('Upscale output exceeds 40 megapixels.')
            self.store.update('jobs', id, stage='Resizing with Lanczos (not AI)')
            return original.resize(size, Image.Resampling.LANCZOS)
        self.load_sdxl()
        import torch
        from diffusers import AutoPipelineForImage2Image, AutoPipelineForInpainting
        torch.cuda.reset_peak_memory_stats()
        size = (p['width'], p['height'])
        # Runtime adapters share the SDXL components and the same single worker.
        pipe = (AutoPipelineForInpainting if p['operation']=='inpaint' else AutoPipelineForImage2Image).from_pipe(self.pipe)
        args = dict(prompt=p['prompt'], negative_prompt=p['negative_prompt'], image=original.resize(size, Image.Resampling.LANCZOS), strength=p['strength'], num_inference_steps=p['steps'], guidance_scale=p['guidance'], generator=torch.Generator(device='cpu').manual_seed(p['seed']))
        mask = None
        if p['operation']=='inpaint':
            if not p['mask_id']:
                raise ValueError('Inpainting requires a mask. White selects the area to generate.')
            with Image.open(asset_path(self.store, p['mask_id'])) as im:
                mask = im.convert('L').resize(original.size, Image.Resampling.LANCZOS)
            if p['feather']:
                mask = mask.filter(ImageFilter.GaussianBlur(p['feather']))
            args.update(mask_image=mask.resize(size), width=p['width'], height=p['height'])
        count = max(1, int(p['steps']*p['strength']))
        def callback(pipe, step, timestep, kwargs):
            self.check(id)
            self.store.update('jobs', id, progress=min(95,round((step+1)/count*95,1)), stage=f'Editing diffusion step {step+1}')
            return kwargs
        generated = pipe(**args, callback_on_step_end=callback).images[0].resize(original.size, Image.Resampling.LANCZOS)
        self.check(id)
        if mask is not None:
            # Only selected pixels have alpha. Unselected original pixels stay untouched underneath.
            return generated.convert('RGBA'),mask
        return generated

    def models(self):
        manifest = MODEL / 'aics-model.json'
        metadata = json.loads(manifest.read_text()) if manifest.exists() else {}
        return [{'id': 'sdxl', 'name': 'Stable Diffusion XL 1.0', 'task':'image', 'runnable':(MODEL / 'model_index.json').exists(), 'family': 'SDXL', 'installed': (MODEL / 'model_index.json').exists(), 'loaded': self.loaded == 'sdxl', 'precision': 'FP16', 'license': 'CreativeML Open RAIL++-M', **metadata}, {'id': 'diagnostic', 'name': 'Diagnostic image (CPU, not AI)', 'task':'image', 'runnable':True, 'family': 'diagnostic', 'installed': True, 'loaded': False, 'precision': 'CPU'}] + native_catalog(self.store)
