"""Pinned, allowlisted artifacts. Existing native-runtime files are reused read-only."""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
import httpx
from .config import DATA, NATIVE_MODELS, NATIVE_RUNTIME

QWEN_REV = 'aacf31a6d48e707f352ecba714cee0680da3479b'
H3_REV = '912b6e38b2092ec4d2e86d24183e0d59ea059d48'
FLUX3_PUP_REV = 'a57899549f8f6f64c6c4d88db30827d496ff76d0'
LTX25_REV = '49b093a39c19169a8a81721dcc541e07e945232f'
FLUX3_PUP_HF_FILES = (
    ('config.json', 2903, '7d7fc026d8bcb9f1fc505af1004779330fe59bb3256fe0271ec2568e8dc89db1'),
    ('generation_config.json', 163, 'e92258e3c39afbaa73fd53a98640c56f6d42fb091e1664697bd5396a1dcbb761'),
    ('tokenizer.json', 19989325, '06b9509352d2af50381ab2247e083b80d32d5c0aba91c272ca9ff729b6a0e523'),
    ('tokenizer_config.json', 1164, '7488550a894dcf741616126e322ea31d66cf9457b59ec5825f4c7efdced421f8'),
    ('chat_template.jinja', 7756, 'a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715'),
    ('preprocessor_config.json', 443, '3a159dfec9978a186a72ba085e0ad6a050f3968d8b364218d7bd13f5c89381f2'),
    ('processor_config.json', 1191, 'd89ef49ce9cd37fbf510158e13c1ef063d9286411c1ec9049932dbe0487143b1'),
    ('video_preprocessor_config.json', 550, 'bd96830cce1312679aa1f2ea43ed17da20e8ebbcea2398cfa64e2d275a96fdd7'),
)

def artifact(repo, revision, path, size, sha256):
    return dict(repository=repo, revision=revision, path=path, size=size, sha256=sha256)

QWEN = [
    artifact('Comfy-Org/Qwen-Image-2.1', QWEN_REV, 'diffusion_models/qwen_image_2.1_turbo_int8_convrot.safetensors', 7256787829, '8144a0182964aa8403ad6dbc011db837304167d235161b9aabaa8532e967314c'),
    artifact('Comfy-Org/Qwen-Image-2.1', QWEN_REV, 'text_encoders/qwen3vl_8b_int8_convrot.safetensors', 9350798360, '8bfd0f6e12abf2d2d697ecc888e5e90b0d6741d6708f05799f53afa560452e8f'),
    artifact('Comfy-Org/Qwen-Image-2.1', QWEN_REV, 'vae/qwen_image_2.1_vae_bf16.safetensors', 675509688, 'bb21f7473051e1ac368515dd3f2e15cd44d7a11748ee8823e1ddca3e4876b7c9'),
]
QWEN_FULL = [
    artifact('Comfy-Org/Qwen-Image-2.1', QWEN_REV, 'diffusion_models/qwen_image_2.1_int8_convrot.safetensors', 7256783064, 'cb74113cb03faecd79611b01fd7fd642f0aa60d6f0b95086abee214d75eaa57d'),
    *QWEN[1:],
]
H3 = [
    artifact('Comfy-Org/MiniMax-H3', H3_REV, 'diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors', 20970379616, 'e889202c41dafb67b10d67b97f0d8541508036a6090af23425a5c2615d03c47a'),
    artifact('Comfy-Org/MiniMax-H3', H3_REV, 'text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors', 15687142551, '35a88d51044231fe332301d7a62aa81e3f2cba62febeb446e2c1e3e0ef76f2c6'),
    artifact('Comfy-Org/MiniMax-H3', H3_REV, 'vae/minimax_h3_video_vae_int8_convrot.safetensors', 2811065184, '52a2c8c73583c86e4f41cdcce3a6ad0ea562987bc0bf3d60a0cef5f5c8e60c0e'),
    artifact('Comfy-Org/MiniMax-H3', H3_REV, 'vae/minimax_h3_audio_vae_fp32.safetensors', 605254808, '8e505d95dd1561d47abd43d4238fd40d9bb1ae9e147ed0a4cba778d76ae4db48'),
    artifact('Comfy-Org/MiniMax-H3', H3_REV, 'loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors', 1956193000, '2339acdf19bfe123f46b971ea35d367a84adb85de43627e1eceafa5a5b2b111e'),
]
LTX25_VAES = [
    dict(**artifact('Lightricks/LTX-2.5', LTX25_REV, 'vae/ltx-2.5-video-vae-bf16.safetensors',
                    1472223346, '847e14ca7f3355debca0cea4eaa24ac0fbcdf0061da054ac89ca638a869ddba3'), requires_auth=True),
    dict(**artifact('Lightricks/LTX-2.5', LTX25_REV, 'vae/ltx-2.5-audio-vae-bf16.safetensors',
                    364866540, 'c52733d37f6a7fb7949c3dc0fb468c6cb2169e4d836983a73babb9f0d54837a5'), requires_auth=True),
]
CATALOG = {
    'flux3-prompt-upsampler': dict(
        name='Official FLUX 3 Prompt Upsampler · 9B', family='FLUX 3', task='prompt',
        adapter='flux3-prompt', precision='BF16 source / NF4 inference', license='Apache-2.0',
        license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-pup',
        description='BFL’s Qwen3.5-9B prompt rewriting model. Runs in NF4 with the optional local add-on, or BF16 with CPU offload.',
        artifacts=[
            dict(**artifact('black-forest-labs/flux-3-image-klein-pup', FLUX3_PUP_REV,
                            'text_encoders/qwen3.5_9b_flux3_prompt_upsampler_bf16.safetensors',
                            18819722392, 'f5062a1fba3e63afe5c88349a311903fec06c959b362f1247127e63d5c860ed4'),
                 remote_path='model.safetensors'),
            dict(**artifact('black-forest-labs/flux-3-image-klein-pup', FLUX3_PUP_REV,
                            'prompt_upsamplers/flux3/system_prompts.json',
                            12602, 'b5da3ed8bc04ab59dbdb747930f7dbff847e868903fed8028f85ee1a4ac82fb4'),
                 remote_path='system_prompts.json'),
            *[dict(**artifact('black-forest-labs/flux-3-image-klein-pup', FLUX3_PUP_REV,
                              f'prompt_upsamplers/flux3/hf/{name}', size, digest), remote_path=name)
              for name, size, digest in FLUX3_PUP_HF_FILES],
        ]),
    'realesrgan-x4': dict(name='RealESRGAN x4 Plus', family='RealESRGAN', task='upscale', precision='FP32', license='BSD-3-Clause', license_url='https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE', artifacts=[dict(path='upscale_models/RealESRGAN_x4plus.safetensors', size=66857836)]),
    'ultrasharp-v2': dict(name='UltraSharp V2', family='ESRGAN', task='upscale', adapter='spandrel', precision='FP32', description='Crisp edges for illustration, graphics, and product images.', artifacts=[dict(path='upscale_models/4x-UltraSharpV2.safetensors', size=139792588)]),
    'nomos8k-dat': dict(name='Nomos8k DAT', family='DAT', task='upscale', adapter='spandrel', precision='FP32', description='Texture-focused enhancement for photography.', artifacts=[dict(path='upscale_models/4xNomos8kDAT.safetensors', size=154152604)]),
    'seedvr2-3b': dict(name='SeedVR2 · 3B', family='SeedVR2', task='upscale', adapter='seedvr', precision='INT8 / FP16', license='Apache-2.0', license_url='https://github.com/ByteDance-Seed/SeedVR', description='Diffusion restoration for natural detail. Slower than RealESRGAN.', max_output_pixels=40_000_000, artifacts=[dict(path='diffusion_models/seedvr2_3b_int8_convrot.safetensors',size=3458259704),dict(path='vae/seedvr2_ema_vae_fp16.safetensors',size=501324814)]),
    'seedvr2-7b': dict(name='SeedVR2 · 7B', family='SeedVR2', task='upscale', adapter='seedvr', precision='INT8 / FP16', license='Apache-2.0', license_url='https://github.com/ByteDance-Seed/SeedVR', description='Larger restoration model. Uses more memory and takes longer.', max_output_pixels=40_000_000, artifacts=[dict(path='diffusion_models/seedvr2_7b_int8_convrot.safetensors',size=8334897976),dict(path='vae/seedvr2_ema_vae_fp16.safetensors',size=501324814)]),
    'flux2-klein-4b': dict(name='FLUX.2 Klein · 4B', family='FLUX.2', task='image', adapter='flux2', precision='BF16', license='Apache-2.0', license_url='https://huggingface.co/black-forest-labs/FLUX.2-klein-4B', artifacts=[dict(**artifact('Comfy-Org/flux2-klein','5b3abca5c0dc1ecd4eaf3340868d09063fc1c965','diffusion_models/flux-2-klein-4b.safetensors',7751105712,'ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343'),remote_path='split_files/diffusion_models/flux-2-klein-4b.safetensors'),dict(path='text_encoders/qwen_3_4b.safetensors',size=8044982048),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    # FLUX 3 Image Klein reuses existing local INT8 files; the official repository is gated, so these are not downloadable here.
    'flux3-klein': dict(name='FLUX 3 Image Klein', family='FLUX 3', task='image', adapter='flux3', precision='INT8 / FP8', license='FLUX Kommunity License', license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy', description='Newest FLUX. Fast step-distilled model, 16 steps.', artifacts=[dict(path='diffusion_models/flux3_image_klein_sd_int8_convrot.safetensors',size=5827874779),dict(path='text_encoders/qwen3vl_4b_fp8_scaled.safetensors',size=5242467968),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    'flux3-klein-base': dict(name='FLUX 3 Image Klein · Base', family='FLUX 3', task='image', adapter='flux3', precision='INT8 / FP8', license='FLUX Kommunity License', license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy', description='Undistilled FLUX 3. 50 steps with guidance and negative prompts. Slower.', artifacts=[dict(path='diffusion_models/flux3-image-klein-base-int8-convrot.safetensors',size=5807427339),dict(path='text_encoders/qwen3vl_4b_fp8_scaled.safetensors',size=5242467968),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    'z-image-turbo': dict(name='Z-Image Turbo', family='Z-Image', task='image', adapter='zimage', precision='BF16', license='Apache-2.0', license_url='https://huggingface.co/Tongyi-MAI/Z-Image-Turbo', description='Fast photoreal 6B model from Alibaba Tongyi. 8 steps.', artifacts=[dict(path='diffusion_models/z_image_turbo_bf16.safetensors',size=12309866400),dict(path='text_encoders/qwen_3_4b.safetensors',size=8044982048),dict(path='vae/ae.safetensors',size=335304388)]),
    'qwen21-full': dict(name='Qwen-Image 2.1 · Full', family='Qwen-Image 2.1', task='image', precision='INT8 / BF16', license='Qwen Research License', license_url='https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE', artifacts=QWEN_FULL),
    'qwen21': dict(name='Qwen-Image 2.1 Turbo', family='Qwen-Image 2.1', task='image', precision='INT8 / BF16', license='Qwen Research License', license_url='https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE', artifacts=QWEN),
    # Reuse the local INT8 transformer/encoder/upscaler; download VAEs from the pinned official source with authorized HF access.
    'ltx25': dict(name='LTX-2.5 · 22B video', family='LTX-2.5', task='video', adapter='ltx', precision='INT8 / BF16', license='LTX-2 Community License', license_url='https://huggingface.co/Lightricks/LTX-2.5', description='Newest local video model from Lightricks. Up to 1280 × 720 with sound.', artifacts=[dict(path='diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors',size=21504034224),dict(path='text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors',size=15372969374),*LTX25_VAES,dict(path='latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors',size=995778752)]),
    'h3': dict(name='MiniMax H3 · 8-step video', family='MiniMax H3', task='video', precision='INT8 / NVFP4', license='MiniMax H3 Community License', license_url='https://huggingface.co/MiniMaxAI/MiniMax-H3', artifacts=H3),
}

def model_summary(model, *, hardware=True):
    """Presentation metadata: filenames only; installation paths/hashes stay internal."""
    keys = {'id', 'name', 'family', 'task', 'precision', 'license', 'license_url', 'description',
            'max_output_pixels', 'installed', 'loaded', 'runtime_available', 'runnable', 'validated',
            'status', 'missing_bytes', 'reused_bytes'}
    result = {key: value for key, value in model.items() if key in keys}
    if hardware and model.get('download_blocked_reason'):
        result['download_blocked_reason'] = model['download_blocked_reason']
    if hardware and model.get('validation'):
        result['validation'] = model['validation']
    if 'components' in model:
        result['components'] = [dict(path=Path(item['path'].replace('\\', '/')).name,
                                     **{key: item[key] for key in ('size', 'present', 'downloadable') if key in item})
                                for item in model['components']]
    return result


def locate(item):
    for root in (NATIVE_MODELS, NATIVE_RUNTIME / 'models'):
        path = root / item['path']
        if path.is_file() and path.stat().st_size == item['size']:
            return path
    if item.get('shared_path'):
        path = Path(item['shared_path'])
        if path.is_file() and path.stat().st_size == item['size']:
            return path
    return None


def huggingface_token():
    # Read existing credentials only; do not save tokens or expose them in model metadata.
    if os.environ.get('HF_TOKEN'):
        return os.environ['HF_TOKEN']
    try:
        from huggingface_hub import get_token
        return get_token()
    except ImportError:
        return None


def installation_blocker(model_id):
    missing = [item for item in CATALOG[model_id]['artifacts'] if not locate(item)]
    if any('repository' not in item for item in missing):
        return 'Some required files need manual setup. Get them from the model page, then Refresh.'
    if any(item.get('requires_auth') for item in missing) and not huggingface_token():
        return 'Hugging Face access is required. Accept access on the model page and sign in locally, then Refresh.'
    return None

def native_catalog(store):
    interpreter = (NATIVE_RUNTIME / 'venv/Scripts/python.exe').is_file()
    image_runtime = interpreter and (NATIVE_RUNTIME / 'comfy/text_encoders/qwen_image21.py').is_file()
    prompt_runtime = interpreter and all((NATIVE_RUNTIME / path).is_file() for path in
                                        ('comfy/text_encoders/qwen35.py', 'comfy_extras/nodes_textgen.py'))
    result = []
    for id, spec in CATALOG.items():
        available = prompt_runtime if spec.get('task') == 'prompt' else image_runtime
        components = [{**item, 'present': locate(item) is not None, 'local_path': str(locate(item)) if locate(item) else None, 'downloadable': 'repository' in item} for item in spec['artifacts']]
        installed = all(c['present'] for c in components)
        validation = store.get('model_validation', id)
        result.append({k:v for k,v in spec.items() if k!='artifacts'} | dict(id=id, installed=installed, loaded=False, runtime_available=available, runnable=installed and available, validated=bool(validation), validation=validation, download_blocked_reason=installation_blocker(id), components=components, missing_bytes=sum(c['size'] for c in components if not c['present']), reused_bytes=sum(c['size'] for c in components if c['present'] and not str(c['local_path']).startswith(str(NATIVE_MODELS))), status='Validated' if validation and installed else 'Ready to test' if installed and available else 'Runtime unavailable' if not available else 'Missing model files'))
    return result

def install_model(model_id, update, check):
    metrics = {'network_bytes': 0, 'download_metrics_version': 1}
    try:
        return _install_model(model_id, update, check, metrics)
    finally:
        # Persist measured traffic even for failed or cancelled/resumed attempts.
        update(metrics=metrics)


def _install_model(model_id, update, check, metrics):
    if model_id not in CATALOG:
        raise ValueError('Unknown downloadable model.')
    files = CATALOG[model_id]['artifacts']
    missing = [f for f in files if not locate(f)]
    blocker = installation_blocker(model_id)
    if blocker:
        raise ValueError(blocker)
    NATIVE_MODELS.mkdir(parents=True, exist_ok=True)
    needed = sum(f['size'] for f in missing)
    remaining = needed
    for item in missing:
        partial = (NATIVE_MODELS / item['path']).with_suffix('.part')
        offset = partial.stat().st_size if partial.exists() else 0
        if offset > item['size']:
            raise ValueError('Partial download exceeds expected size. Remove that partial file before retrying.')
        remaining -= offset
    # Existing partial files already occupy disk space; only the unfinished bytes need room.
    if remaining and shutil.disk_usage(NATIVE_MODELS).free < remaining + 1024**3:
        raise ValueError('Not enough free storage for the missing model files plus 1 GB reserve.')
    done = 0
    for item in missing:
        check()
        target = NATIVE_MODELS / item['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix('.part')
        offset = partial.stat().st_size if partial.exists() else 0
        if offset > item['size']:
            raise ValueError('Partial download exceeds expected size. Remove that partial file before retrying.')
        url = f'https://huggingface.co/{item["repository"]}/resolve/{item["revision"]}/{item.get("remote_path",item["path"])}'
        if offset < item['size']:
            headers = {'Range': f'bytes={offset}-'} if offset else {}
            if item.get('requires_auth'):
                headers['Authorization'] = 'Bearer ' + huggingface_token()
            with httpx.Client(follow_redirects=True, timeout=60) as client:
                with client.stream('GET', url, headers=headers) as response:
                    if item.get('requires_auth') and response.status_code in {401, 403}:
                        raise ValueError('Hugging Face access was denied. Check your token and accept access on the official model page before retrying.')
                    response.raise_for_status()
                    if offset and response.status_code != 206:
                        offset = 0
                    elif offset and not response.headers.get('content-range','').startswith(f'bytes {offset}-'):
                        raise ValueError('Download server returned an unexpected byte range.')
                    last = 0
                    with partial.open('ab' if offset else 'wb') as out:
                        for chunk in response.iter_bytes(4*1024*1024):
                            metrics['network_bytes'] += len(chunk)
                            check()
                            if offset + len(chunk) > item['size']:
                                raise ValueError('Download exceeds expected artifact size.')
                            out.write(chunk); offset += len(chunk)
                            if time.monotonic()-last > .5:
                                update(stage=f'Downloading {target.name} · {offset/1024**3:.2f} / {item["size"]/1024**3:.2f} GB', progress=round((done+offset)/max(needed,1)*90,1))
                                last = time.monotonic()
        if partial.stat().st_size != item['size']:
            raise ValueError('Incomplete download. Retry to resume.')
        update(stage=f'Verifying SHA-256: {target.name}')
        digest = hashlib.sha256()
        with partial.open('rb') as source:
            for block in iter(lambda:source.read(8*1024*1024),b''):
                check(); digest.update(block)
        if digest.hexdigest() != item['sha256']:
            partial.unlink()
            raise ValueError('Model checksum mismatch. The invalid partial file was removed; retry the download.')
        partial.replace(target)
        done += item['size']
    manifest = NATIVE_MODELS / f'{model_id}-manifest.json'
    temporary = manifest.with_suffix('.tmp')
    temporary.write_text(json.dumps(CATALOG[model_id], indent=2), encoding='utf-8')
    temporary.replace(manifest)
    return {'model_id':model_id, 'installed':True, 'downloaded_bytes':done, 'network_bytes':metrics['network_bytes'], 'reused_components':sum(locate(f) is not None and NATIVE_MODELS not in locate(f).parents for f in files)}
