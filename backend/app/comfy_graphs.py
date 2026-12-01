"""API workflows built from the same native nodes and schedules as Studio's former workers."""
import json
from pathlib import Path

from .comfy_client import comfy
from .model_catalog import CATALOG, model_artifacts

QWEN_TURBO = '1.0, .978453, .95418, .926626, .89508, .845148, .704534, .414568, 0'
LTX_DRAFT = '1.0, .99375, .9875, .98125, .975, .909375, .725, .421875, 0'
LTX_REFINE = '.85, .7250, .4219, 0'
LTX_NEGATIVE = 'pc game, console game, video game, cartoon, childish, ugly'


class Graph:
    def __init__(self):
        self.nodes = {}

    def add(self, kind, title=None, **inputs):
        id = str(len(self.nodes) + 1)
        self.nodes[id] = {'class_type': kind, 'inputs': inputs, '_meta': {'title': title or kind}}
        return [id, 0]

    def files(self, model):
        return [comfy.model_name('diffusion_models_gguf' if item.get('loader') == 'UnetLoaderGGUF' else item['path'].split('/')[0], Path(item['path']).name) for item in model_artifacts(model)]

    def loaders(self, model):
        files = self.files(model)
        loader = model_artifacts(model)[0].get('loader', 'UNETLoader')
        network = self.add(loader, 'Loading ' + CATALOG[model]['name'], unet_name=files[0], **({'weight_dtype': 'default'} if loader == 'UNETLoader' else {}))
        clip_type = 'qwen_image' if model.startswith('qwen21') else 'flux3' if model.startswith('flux3') else 'flux2' if model.startswith('flux2') else 'lumina2' if model == 'z-image-turbo' else 'ltxv' if model.startswith('ltx25') else 'wan' if model == 'wan22-5b' else 'minimax'
        clip = self.add('CLIPLoader', 'Encoding the prompt', clip_name=files[1], type=clip_type, device='default')
        vae = self.add('VAELoader', vae_name=files[2])
        return files, network, clip, vae

    def sample(self, model, positive, latent, seed, sigmas, sampler='euler', negative=None, guidance=1):
        guider = self.add('BasicGuider', model=model, conditioning=positive) if negative is None else self.add('CFGGuider', model=model, positive=positive, negative=negative, cfg=guidance)
        noise = self.add('RandomNoise', noise_seed=seed)
        sampling = self.add('KSamplerSelect', sampler_name=sampler)
        result = self.add('SamplerCustomAdvanced', 'Sampling', noise=noise, guider=guider, sampler=sampling, sigmas=sigmas, latent_image=latent)
        return [result[0], 1]

    def save_image(self, image, job_id):
        output = self.add('SaveImage', 'Saving the image', images=image, filename_prefix='Creative_Studio/' + job_id)
        return self.nodes, output[0]

    def save_video(self, frames, audio, fps, job_id):
        video = self.add('CreateVideo', 'Encoding video', images=frames, fps=fps, **({'audio': audio} if audio else {}))
        output = self.add('SaveVideo', 'Saving video', video=video, filename_prefix='Creative_Studio/' + job_id,
                          format='mp4', **{'format.codec': 'h264', 'format.codec.encoding': 'auto'})
        return self.nodes, output[0]


def moss_graph(p, images, job_id):
    g = Graph()
    network, encoder, vae_file, lora = g.files(p['model'])
    options = p['moss']
    model = g.add('UNETLoader', 'Loading MOSS-Image', unet_name=network, weight_dtype='default')
    if options['turbo']:
        model = g.add('LoraLoaderModelOnly', 'Applying MOSS Turbo LoRA', model=model, lora_name=lora,
                      strength_model=options['lora_strength'])
    clip = g.add('CLIPLoader', clip_name=encoder, type='moss_image', device='default')
    vae = g.add('VAELoader', vae_name=vae_file)
    prompt = p['prompt']
    layout = json.dumps({'boxes': options['boxes']}, ensure_ascii=False) if options['boxes'] else ''
    if options['enhance']:
        enhanced = g.add('MOSSPromptEnhancerLite_SatoDive', 'Enhancing the prompt', clip=clip, text=prompt,
                         enhance=True, output='auto (official choice)', detail='official (220-500 words)',
                         creativity=options['creativity'], variation=p['seed'], width=p['width'], height=p['height'],
                         layout=layout)
        prompt, layout = enhanced, [enhanced[0], 4]
    result = g.add('MOSSGenerateLite_SatoDive', 'Generating with MOSS-Image', model=model, clip=clip, vae=vae,
                   prompt=prompt, layout=layout, width=p['width'], height=p['height'], seed=p['seed'],
                   steps=p['steps'], cfg=p['guidance'], sampler_name='euler', scheduler='simple',
                   denoise=options['denoise'] if images else 1.0, negative=p['negative_prompt'],
                   slg=options['slg'] and p['guidance'] > 1, mask_grow=8, save=True,
                   filename_prefix='Creative_Studio/' + job_id,
                   **({'image': g.add('LoadImage', image=images[0])} if images else {}))
    return g.nodes, result[0]


def image_graph(p, images, job_id):
    if p['model'] == 'moss-image':
        return moss_graph(p, images, job_id)
    g = Graph()
    images = [g.add('LoadImage', image=name) for name in images]
    model_id = p['model']
    if model_id == 'sdxl':
        paths = comfy.choices('diffusers')
        path = next((name for name in paths if name.replace('\\', '/').rstrip('/').split('/')[-1] == 'sdxl'), None)
        if not path:
            raise ValueError('ComfyUI cannot see the SDXL Diffusers folder. Load the Creative Studio extension to register shared models.')
        bundle = g.add('DiffusersLoader', model_path=path)
        model, clip, vae = bundle, [bundle[0], 1], [bundle[0], 2]
    else:
        files, model, clip, vae = g.loaders(model_id)
    prompt = p['prompt']
    if p.get('mask_id'):
        prompt = 'Edit the first image only inside the white regions shown by the second image mask. Keep the black-masked surroundings unchanged. Additional images are visual references. ' + prompt
    if model_id.startswith('qwen21'):
        encoded = g.add('TextEncodeQwenImage21', clip=clip, prompt=prompt, negative_prompt=p.get('negative_prompt', ''),
                        resolution=0 if images else p['width'], **({'vae': vae} if images else {}),
                        **{f'images.image_{index + 1}': image for index, image in enumerate(images)})
        positive, negative = encoded, [encoded[0], 1]
        latent = [encoded[0], 2] if images else g.add('EmptySD3LatentImage', width=p['width'], height=p['height'], batch_size=1)
        model = g.add('QwenImage21Cache', model=model, device='auto', dtype='default')
    else:
        positive = g.add('CLIPTextEncode', clip=clip, text=prompt)
        negative = g.add('CLIPTextEncode', clip=clip, text=p.get('negative_prompt', ''))
        if model_id.startswith('flux3') and images:
            references = g.add('ReferenceMultiLatent', positive=positive, negative=negative, vae=vae,
                               resolution='keep resolution', **{f'images.image{index}': image for index, image in enumerate(images)})
            positive, negative = references, [references[0], 1]
        if model_id == 'sdxl' and p.get('asset_id'):
            if p.get('mask_id'):
                mask = g.add('ImageToMask', image=images[1], channel='red')
                latent = g.add('VAEEncodeForInpaint', pixels=images[0], vae=vae, mask=mask, grow_mask_by=6)
            else:
                latent = g.add('VAEEncode', pixels=images[0], vae=vae)
        else:
            kind = 'EmptyFlux2LatentImage' if model_id.startswith('flux') else 'EmptyLatentImage' if model_id == 'sdxl' else 'EmptySD3LatentImage'
            latent = g.add(kind, width=p['width'], height=p['height'], batch_size=1)
    if model_id == 'z-image-turbo':
        model = g.add('ModelSamplingAuraFlow', model=model, shift=3)
    if model_id == 'qwen21':
        sigmas = g.add('ManualSigmas', sigmas=QWEN_TURBO)
    elif model_id == 'flux2-klein-4b':
        sigmas = g.add('Flux2Scheduler', steps=4, width=p['width'], height=p['height'])
    else:
        sigmas = g.add('BasicScheduler', model=model, scheduler='normal' if model_id == 'sdxl' else 'simple',
                       steps=p['steps'], denoise=p.get('strength', 1) if model_id == 'sdxl' else 1)
    sampled = g.sample(model, positive, latent, p['seed'], sigmas, sampler='res_multistep' if model_id == 'z-image-turbo' else 'euler',
                       negative=negative if model_id in {'qwen21-full', 'flux3-klein-base', 'sdxl'} else None, guidance=p['guidance'])
    pixels = g.add('VAEDecode', samples=sampled, vae=vae)
    return g.save_image(pixels, job_id)


def upscale_graph(p, uploaded, width, height, job_id, *, protection_mask=None):
    g = Graph()
    files = g.files(p['model'])
    image = g.add('LoadImage', image=uploaded)
    adapter = CATALOG[p['model']].get('adapter')
    if adapter == 'kandinsky':
        options = p.get('kandinsky') or {}
        model = g.add('KandinskyImageSR2Loader', model_name=files[0], compute_dtype=options.get('precision', 'bfloat16'),
                      exact_mode=options.get('exact_mode', False), fast_gelu_fusion=False)
        attention = options.get('attention', 'default')
        if attention != 'default':
            model = g.add('ModelAttentionBackend', model=model, attention=attention)
        inputs = dict(model=model, vae=g.add('VAELoader', vae_name=files[1]), image=image,
                      overlap=options.get('overlap', .25), tile_batch_size=options.get('tile_batch_size', 1),
                      vae_decode_mode=options.get('decode', 'bf16_fused_pixel_blend'))
        creativity = options.get('creativity', 6 if protection_mask else 4)
        timestep = options.get('timestep', 'auto')
        if protection_mask:
            mask = g.add('LoadImageMask', image=protection_mask, channel='red')
            result = g.add('KandinskyImageSR2MaskedDualUpscale', 'Upscaling with protected details', **inputs,
                           upscale_factor=p['factor'], protect_mask=mask, creativity_base=creativity,
                           creativity_protect=options.get('creativity_protect', 2), feather_px=options.get('feather', 24),
                           one_step_t_override_base=timestep, one_step_t_override_protect=options.get('mask_timestep', 'auto'))
        else:
            result = g.add('KandinskyImageSR2Upscale', 'Restoring image detail', **inputs,
                           upscale_factor=str(p['factor']), creativity=creativity, one_step_t_override=timestep)
    elif adapter == 'seedvr':
        model = g.add('UNETLoader', unet_name=files[0], weight_dtype='default')
        vae = g.add('VAELoader', vae_name=files[1])
        padded = g.add('SeedVR2Preprocess', resized_images=image)
        latent = g.add('VAEEncodeTiled', pixels=padded, vae=vae, tile_size=512, overlap=128, temporal_size=4096, temporal_overlap=8)
        conditioning = g.add('SeedVR2Conditioning', model=model, vae_conditioning=latent)
        sampled = g.add('KSampler', 'Restoring image detail', model=model, seed=p['seed'], steps=1, cfg=1, sampler_name='euler', scheduler='simple',
                        positive=conditioning, negative=[conditioning[0], 1], latent_image=latent, denoise=1)
        decoded = g.add('VAEDecodeTiled', samples=sampled, vae=vae, tile_size=512, overlap=128, temporal_size=4096, temporal_overlap=8)
        result = g.add('SeedVR2PostProcessing', images=decoded, original_resized_images=image, color_correction_method=p['color_correction'])
    else:
        model = g.add('UpscaleModelLoader', model_name=files[0])
        enhanced = g.add('ImageUpscaleWithModel', 'Enhancing image tiles', image=image, upscale_model=model)
        result = g.add('ImageScale', image=enhanced, upscale_method='bicubic', width=width, height=height, crop='disabled')
    return g.save_image(result, job_id)


def wan_video_frames(duration):
    return max(1, round((duration * 24 - 1) / 4)) * 4 + 1


# Defaults from the JCisHERE/wan2-2-i2v-v3 Space (WAMU v3 Lightning, diffusers WanImageToVideoPipeline).
WAN_I2V_FPS = 16
WAN_I2V_BOUNDARY = 0.9
WAN_I2V_NEGATIVE = ('色调艳丽, 过曝, 静态, 细节模糊不清, 字幕, 风格, 作品, 画作, 画面, 静止, 整体发灰, 最差质量, 低质量, '
                    'JPEG压缩残留, 丑陋的, 残缺的, 多余的手指, 画得不好的手部, 画得不好的脸部, 畸形的, 毁容的, 形态畸形的肢体, '
                    '手指融合, 静止不动的画面, 杂乱的背景, 三条腿, 背景人很多, 倒着走')


def wan_i2v_frames(duration):
    """Space rule: frames = duration × 16, clamped to 8–321, snapped down to 4k+1."""
    raw = max(8, min(321, round(duration * WAN_I2V_FPS)))
    return (raw - 1) // 4 * 4 + 1


def wan_i2v_split(steps, shift):
    """Steps run by the high-noise expert: those whose shifted sigma is at or above the 0.9 boundary."""
    high = 0
    for index in range(steps):
        t = 1 - index / steps
        if shift * t / (1 + (shift - 1) * t) < WAN_I2V_BOUNDARY:
            break
        high += 1
    return max(1, min(steps - 1, high))


def wan_i2v_graph(g, p, images, job_id):
    high_file, encoder, vae_file, low_file = g.files(p['model'])
    shift = p.get('flow_shift', 3)
    steps = p.get('steps', 6)
    split = wan_i2v_split(steps, shift)
    high = g.add('UNETLoader', 'Loading Wan 2.2 high-noise expert', unet_name=high_file, weight_dtype='default')
    low = g.add('UNETLoader', 'Loading Wan 2.2 low-noise expert', unet_name=low_file, weight_dtype='default')
    high = g.add('ModelSamplingSD3', model=high, shift=shift)
    low = g.add('ModelSamplingSD3', model=low, shift=shift)
    clip = g.add('CLIPLoader', 'Encoding the prompt', clip_name=encoder, type='wan', device='default')
    vae = g.add('VAELoader', vae_name=vae_file)
    positive = g.add('CLIPTextEncode', clip=clip, text=p['prompt'])
    negative = g.add('CLIPTextEncode', clip=clip, text=p.get('negative_prompt') or WAN_I2V_NEGATIVE)
    size = dict(positive=positive, negative=negative, vae=vae, width=p['width'], height=p['height'],
                length=wan_i2v_frames(p['duration']), batch_size=1)
    if 'last_frame' in images:
        cond = g.add('WanFirstLastFrameToVideo', start_image=images['first_frame'], end_image=images['last_frame'], **size)
    else:
        cond = g.add('WanImageToVideo', start_image=images['first_frame'], **size)
    common = dict(noise_seed=p['seed'], steps=steps, sampler_name=p.get('sampler', 'uni_pc'), scheduler='simple')
    latent = g.add('KSamplerAdvanced', 'Generating motion (high noise)', model=high, add_noise='enable', cfg=p.get('guidance', 1),
                   positive=[cond[0], 0], negative=[cond[0], 1], latent_image=[cond[0], 2],
                   start_at_step=0, end_at_step=split, return_with_leftover_noise='enable', **common)
    latent = g.add('KSamplerAdvanced', 'Refining detail (low noise)', model=low, add_noise='disable', cfg=p.get('guidance_2', 1),
                   positive=[cond[0], 0], negative=[cond[0], 1], latent_image=latent,
                   start_at_step=split, end_at_step=10000, return_with_leftover_noise='disable', **common)
    frames = g.add('VAEDecode', samples=latent, vae=vae)
    return g.save_video(frames, None, WAN_I2V_FPS, job_id)


def video_graph(p, images, job_id):
    if p['model'] == 'fasth3':
        # Use the installed extension's FastH3 workflow, including its sparse attention and VAE settings.
        first_frame = images.get('first_frame')
        body = dict(engine='fasth3', h3_input='image' if first_frame else 'text', image=first_frame,
                    width=p['width'], height=p['height'], prompt=p['prompt'], duration=p['duration'], seed=p['seed'])
        graph = comfy.request('POST', '/camera-studio/animation/api/graph', json=body).json()['prompt']
        output = graph['60']['inputs']
        output['filename_prefix'] = 'Creative_Studio/' + job_id
        if not p.get('generate_audio', True):
            output.pop('audio', None)
        return graph, '60'
    g = Graph()
    images = {key: g.add('LoadImage', image=name) for key, name in images.items()}
    if p['model'] == 'wan22-i2v-lightning':
        return wan_i2v_graph(g, p, images, job_id)
    files, model, clip, vae = g.loaders(p['model'])
    if p['model'] == 'wan22-5b':
        model = g.add('ModelSamplingSD3', model=model, shift=8)
        positive = g.add('CLIPTextEncode', clip=clip, text=p['prompt'])
        negative = g.add('CLIPTextEncode', clip=clip, text=p.get('negative_prompt') or 'blur, compression artifacts, subtitles, watermark, frozen frames')
        start = {'start_image': images['first_frame']} if 'first_frame' in images else {}
        latent = g.add('Wan22ImageToVideoLatent', vae=vae, width=p['width'], height=p['height'],
                       length=wan_video_frames(p['duration']), batch_size=1, **start)
        sampled = g.add('KSampler', 'Generating Wan video', model=model, seed=p['seed'], steps=20, cfg=5,
                        sampler_name='uni_pc', scheduler='simple', positive=positive, negative=negative, latent_image=latent, denoise=1)
        frames = g.add('VAEDecode', samples=sampled, vae=vae)
        return g.save_video(frames, None, 24, job_id)
    if p['model'] == 'h3':
        model = g.add('LoraLoaderModelOnly', model=model, lora_name=files[4], strength_model=1)
        cond = g.add('MiniMaxH3ImageToVideo', clip=clip, vae=vae, prompt=p['prompt'], width=p['width'], height=p['height'],
                     length=max(5, round(p['duration'] * 24)), **images)
        sigmas = g.add('BasicScheduler', model=model, scheduler='simple', steps=8, denoise=1)
        sampled = g.sample(model, cond, [cond[0], 1], p['seed'], sigmas, sampler='res_multistep')
        frames = g.add('VAEDecode', samples=sampled, vae=vae)
        audio = None
        if p.get('generate_audio', True):
            audio_vae = g.add('VAELoader', vae_name=files[3])
            audio = g.add('VAEDecodeAudio', samples=sampled, vae=audio_vae)
        return g.save_video(frames, audio, 24, job_id)
    if p['model'] == 'ltx25-uncensored':
        fps = p.get('fps', 24)
        count = max(1, round(p['duration'] * fps / 8)) * 8 + 1
        positive = g.add('CLIPTextEncode', clip=clip, text=p['prompt'])
        negative = g.add('CLIPTextEncode', clip=clip, text=p.get('negative_prompt', ''))
        conditioning = g.add('LTXVConditioning', positive=positive, negative=negative, frame_rate=float(fps))
        video = g.add('EmptyLTXVLatentVideo', width=p['width'], height=p['height'], length=count, batch_size=1)
        if images.get('first_frame'):
            video = g.add('LTXVImgToVideoInplace', vae=vae, image=images['first_frame'], latent=video, strength=1.0, bypass=False)
        audio_vae = g.add('VAELoader', vae_name=files[3])
        audio = g.add('LTXVEmptyLatentAudio', frames_number=count, frame_rate=float(fps), batch_size=1, audio_vae=audio_vae)
        av = g.add('LTXVConcatAVLatent', video_latent=video, audio_latent=audio)
        sampled = g.add('KSampler', 'Generating video and sound', model=model, seed=p['seed'], steps=p.get('steps', 8), cfg=p.get('guidance', 1),
                        sampler_name='euler', scheduler='simple', positive=conditioning, negative=[conditioning[0], 1], latent_image=av, denoise=1.0)
        separated = g.add('LTXVSeparateAVLatent', av_latent=sampled)
        frames = g.add('VAEDecodeTiled', samples=separated, vae=vae, tile_size=512, overlap=64, temporal_size=64, temporal_overlap=16)
        sound = g.add('LTXVAudioVAEDecode', samples=[separated[0], 1], audio_vae=audio_vae) if p.get('generate_audio', True) else None
        return g.save_video(frames, sound, fps, job_id)
    fps = p.get('fps', 24)
    count = max(1, round(p['duration'] * fps / 8)) * 8 + 1
    positive = g.add('CLIPTextEncode', clip=clip, text=p['prompt'])
    negative = g.add('CLIPTextEncode', clip=clip, text=LTX_NEGATIVE)
    cond = g.add('LTXVConditioning', positive=positive, negative=negative, frame_rate=float(fps))
    guider = g.add('LTXVDualCFGGuider', model=model, positive=cond, negative=[cond[0], 1], video_cfg=1, audio_cfg=1)
    video = g.add('EmptyLTXVLatentVideo', width=p['width'] // 2, height=p['height'] // 2, length=count, batch_size=1)
    audio_vae = g.add('VAELoader', vae_name=files[3])
    audio = g.add('LTXVEmptyLatentAudio', frames_number=count, frame_rate=float(fps), batch_size=1, audio_vae=audio_vae)
    sampler = g.add('KSamplerSelect', sampler_name='euler_ancestral')
    for stage, seed in ((LTX_DRAFT, p['seed']), (LTX_REFINE, 42)):
        av = g.add('LTXVConcatAVLatent', video_latent=video, audio_latent=audio)
        noise = g.add('RandomNoise', noise_seed=seed)
        sigmas = g.add('ManualSigmas', sigmas=stage)
        sampled = g.add('SamplerCustomAdvanced', 'Drafting motion and sound' if stage == LTX_DRAFT else 'Refining full-resolution detail',
                        noise=noise, guider=guider, sampler=sampler, sigmas=sigmas, latent_image=av)
        separate = g.add('LTXVSeparateAVLatent', av_latent=sampled)
        video, audio = separate, [separate[0], 1]
        if stage == LTX_DRAFT:
            upscaler = g.add('LatentUpscaleModelLoader', model_name=files[4])
            video = g.add('LTXVLatentUpsampler', samples=video, upscale_model=upscaler, vae=vae)
    frames = g.add('VAEDecodeTiled', samples=video, vae=vae, tile_size=512, overlap=64, temporal_size=64, temporal_overlap=16)
    sound = g.add('LTXVAudioVAEDecode', samples=audio, audio_vae=audio_vae) if p.get('generate_audio', True) else None
    return g.save_video(frames, sound, fps, job_id)
