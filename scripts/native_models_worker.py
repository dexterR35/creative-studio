"""Isolated local inference; imports native libraries but never starts a web server."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import threading
import gc

parser = argparse.ArgumentParser()
parser.add_argument('--request', required=True)
args = parser.parse_args()
request = json.loads(Path(args.request).read_text(encoding='utf-8'))
status_path = Path(request['status_path'])
status_lock = threading.RLock()

def status(stage, progress=0, **extra):
    # Windows readers/antivirus can briefly hold the destination without delete sharing.
    with status_lock:
        temp = status_path.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(stage=stage, progress=progress, **extra)), encoding='utf-8')
        for attempt in range(50):
            try:
                temp.replace(status_path)
                return
            except PermissionError:
                if attempt == 49:
                    raise
                time.sleep(.02)

def main():
    status('Starting isolated model runtime')
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    runtime = Path(request['runtime'])
    sys.path.insert(0, str(runtime))
    sys.argv = [str(runtime/'main.py'), '--disable-all-custom-nodes', '--disable-partner-nodes', '--disable-auto-launch', '--preview-method', 'none', '--reserve-vram', '1']
    import comfy.options
    comfy.options.enable_args_parsing()
    import torch
    # This is an inference-only child process, including encoder and VAE operations.
    torch.set_grad_enabled(False)
    import numpy as np
    from PIL import Image
    import folder_paths
    import nodes
    import comfy.utils
    from comfy_extras.nodes_custom_sampler import BasicGuider, CFGGuider, RandomNoise, KSamplerSelect, BasicScheduler, SamplerCustomAdvanced
    for category, directory in request['model_roots'].items():
        # This mapping lives only in the child process; the source installation is unchanged.
        folder_paths.folder_names_and_paths[category] = (directory, folder_paths.supported_pt_extensions)
    p = request['payload']
    is_qwen = p['model'] in {'qwen21','qwen21-full'}
    is_flux = p['model']=='flux2-klein-4b'
    is_flux3 = p['model'] in {'flux3-klein','flux3-klein-base'}
    is_zimage = p['model']=='z-image-turbo'
    files = request['files']
    progress_stage = ['Sampling']
    def progress(value, total, preview=None, **kwargs):
        status(f'{progress_stage[0]} · {value} / {total}', 10+min(80,value/max(1,total)*80))
    comfy.utils.set_progress_bar_global_hook(progress)
    if request.get('probe'):
        from comfy_extras.nodes_qwen import TextEncodeQwenImage21
        from comfy_extras.nodes_minimax_h3 import MiniMaxH3ImageToVideo
        status('Runtime imports verified',100,done=True)
        return
    if request.get('adapter')=='ltx':
        from native_ltx import generate_video
        generate_video(request,status,progress_stage)
        return
    if request.get('adapter')=='seedvr':
        from native_seedvr import restore_image
        restore_image(request,status,progress_stage)
        return
    if p['model']=='realesrgan-x4' or request.get('adapter')=='spandrel':
        from comfy_extras.nodes_upscale_model import UpscaleModelLoader
        import comfy.model_management as mm
        from torch.nn import functional as F
        status('Loading '+request.get('model_name','upscaler'),2)
        source = Image.open(request['input_path']).convert('RGBA')
        factor = p['factor']
        if source.width*source.height*factor**2 > 40_000_000:
            raise ValueError('The enlarged image would exceed 40 megapixels. Choose 2× or a smaller source.')
        upscaler = UpscaleModelLoader.execute(files[0])[0]
        device = upscaler.patcher.load_device
        mm.load_models_gpu([upscaler.patcher],memory_required=1024**3,force_full_load=True)
        pixels = torch.from_numpy(np.array(source.convert('RGB')).astype(np.float32)/255).movedim(-1,0)[None].to(device)
        def enhance(tile):
            result = upscaler(tile.float())
            if factor != upscaler.scale:
                result = F.interpolate(result,size=(tile.shape[-2]*factor,tile.shape[-1]*factor),mode='bicubic',align_corners=False)
            return result
        progress_stage[0] = 'Enhancing image tiles'
        tile = 256
        while True:
            try:
                steps = comfy.utils.get_tiled_scale_steps(source.width,source.height,tile_x=tile,tile_y=tile,overlap=32)
                enhanced = comfy.utils.tiled_scale(pixels,enhance,tile_x=tile,tile_y=tile,overlap=32,upscale_amount=factor,pbar=comfy.utils.ProgressBar(steps),output_device=torch.device('cpu'))
                break
            except Exception as exc:
                mm.raise_non_oom(exc)
                tile //= 2
                if tile < 64: raise
        status('Saving enhanced image',95)
        array = (enhanced[0].movedim(0,-1).clamp(0,1).numpy()*255).round().astype(np.uint8)
        result = Image.fromarray(array).convert('RGBA')
        result.putalpha(source.getchannel('A').resize(result.size,Image.Resampling.LANCZOS))
        result.save(request['output_path'])
        status('Complete',100,done=True,width=result.width,height=result.height,frames=1,peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2))
        return
    status('Loading quantized transformer and encoder', 1)
    model = nodes.UNETLoader().load_unet(files[0], 'default')[0]
    clip = nodes.CLIPLoader().load_clip(files[1], 'qwen_image' if is_qwen else 'flux2' if is_flux else 'flux3' if is_flux3 else 'lumina2' if is_zimage else 'minimax')[0]
    vae = nodes.VAELoader().load_vae(files[2])[0]
    if is_qwen:
        from comfy_extras.nodes_qwen import TextEncodeQwenImage21, QwenImage21Cache
        status('Encoding Qwen prompt',4)
        from reference_conditioning import encode_qwen_references
        positive,negative,reference_latent=encode_qwen_references(request,p,clip,vae)
        latent=reference_latent if reference_latent is not None else {'samples': torch.zeros([1,64,p['height']//16,p['width']//16], device='cpu')}
        model = QwenImage21Cache.execute(model,'auto','default')[0]
        if p['model']=='qwen21':
            # Turbo is distilled for this fixed schedule; Full uses the requested step count.
            sigmas = torch.tensor([1.0,.978453,.95418,.926626,.89508,.845148,.704534,.414568,0],dtype=torch.float32)
        else:
            sigmas = BasicScheduler.execute(model,'simple',p['steps'],1)[0]
        sampler = KSamplerSelect.execute('euler')[0]
    elif is_flux:
        from comfy_extras.nodes_flux import EmptyFlux2LatentImage, Flux2Scheduler
        status('Understanding your prompt',4)
        positive=nodes.CLIPTextEncode().encode(clip,p['prompt'])[0]
        latent=EmptyFlux2LatentImage.execute(p['width'],p['height'],1)[0]
        sigmas=Flux2Scheduler.execute(4,p['width'],p['height'])[0]
        sampler=KSamplerSelect.execute('euler')[0]
    elif is_flux3:
        # Settings follow the official FLUX 3 Image Klein ComfyUI templates (euler / simple).
        from comfy_extras.nodes_flux import EmptyFlux2LatentImage
        status('Understanding your prompt',4)
        from reference_conditioning import encode_flux_references
        positive,negative=encode_flux_references(request,p,clip,vae)
        latent=EmptyFlux2LatentImage.execute(p['width'],p['height'],1)[0]
        sigmas=BasicScheduler.execute(model,'simple',p['steps'],1)[0]
        sampler=KSamplerSelect.execute('euler')[0]
    elif is_zimage:
        # Official Z-Image Turbo template: AuraFlow shift 3, res_multistep / simple, guidance 1.
        from comfy_extras.nodes_sd3 import EmptySD3LatentImage
        from comfy_extras.nodes_model_advanced import ModelSamplingAuraFlow
        status('Understanding your prompt',4)
        positive=nodes.CLIPTextEncode().encode(clip,p['prompt'])[0]
        latent=EmptySD3LatentImage.execute(p['width'],p['height'],1)[0]
        model=ModelSamplingAuraFlow().patch_aura(model,3)[0]
        sigmas=BasicScheduler.execute(model,'simple',p['steps'],1)[0]
        sampler=KSamplerSelect.execute('res_multistep')[0]
    else:
        from comfy_extras.nodes_minimax_h3 import MiniMaxH3ImageToVideo
        status('Loading H3 acceleration adapter',3)
        model = nodes.LoraLoaderModelOnly().load_lora_model_only(model,files[4],1)[0]
        image = None
        if request.get('input_path'):
            image = torch.from_numpy(np.array(Image.open(request['input_path']).convert('RGB')).astype(np.float32)/255)[None]
        last_frame = None
        if request.get('last_frame_path'):
            last_frame = torch.from_numpy(np.array(Image.open(request['last_frame_path']).convert('RGB')).astype(np.float32)/255)[None]
        status('Encoding H3 prompt and reference',5)
        positive, latent = MiniMaxH3ImageToVideo.execute(clip,vae,p['prompt'],p['width'],p['height'],max(5,round(p['duration']*24)),first_frame=image,last_frame=last_frame).result
        sigmas = BasicScheduler.execute(model,'simple',8,1)[0]
        sampler = KSamplerSelect.execute('res_multistep')[0]
    # Conditioning is materialized. Release the large encoder before loading the DiT on GPU.
    del clip
    import comfy.model_management
    comfy.model_management.unload_all_models()
    gc.collect()
    comfy.model_management.soft_empty_cache()
    status('Sampling',10)
    guider = CFGGuider.execute(model,positive,negative,p['guidance'])[0] if p['model'] in {'qwen21-full','flux3-klein-base'} else BasicGuider.execute(model,positive)[0]
    noise = RandomNoise.execute(p['seed'])[0]
    sampled = SamplerCustomAdvanced.execute(noise,guider,sampler,sigmas,latent)[1]
    status('Decoding image' if is_qwen or is_flux or is_flux3 or is_zimage else 'Decoding video',92)
    frames = nodes.VAEDecode().decode(vae,sampled)[0]
    output = Path(request['output_path'])
    if is_qwen or is_flux or is_flux3 or is_zimage:
        array = (frames[0].clamp(0,1).cpu().numpy()*255).round().astype(np.uint8)
        Image.fromarray(array).save(output)
    else:
        from comfy_extras.nodes_audio import VAEDecodeAudio
        from comfy_extras.nodes_video import CreateVideo
        audio = None
        if p.get('generate_audio', True):
            audio_vae = nodes.VAELoader().load_vae(files[3])[0]
            audio = VAEDecodeAudio.execute(audio_vae,sampled)[0]
        video = CreateVideo.execute(frames,24,audio=audio)[0]
        status('Encoding MP4',97)
        video.save_to(str(output), format='mp4', codec='h264')
    status('Complete',100,done=True,width=int(frames.shape[2]),height=int(frames.shape[1]),frames=int(frames.shape[0]),fps=24,generate_audio=p.get('generate_audio', True) if p['model']=='h3' else False,peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2))

try:
    main()
except Exception as exc:
    import traceback
    traceback.print_exc()
    status('Failed',error=f'{type(exc).__name__}: {exc}')
    sys.exit(1)
