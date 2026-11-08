"""LTX-2.5 text-to-video with audio, following the official ComfyUI LTX-2.5 template.

Two passes: 8 steps at half resolution, then a 2x latent upscale and 3 refining
steps at full resolution. Prompt enhancement (Gemma 4 E2B) is not used.
"""
STAGE_ONE = '1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0'
STAGE_TWO = '0.85, 0.7250, 0.4219, 0.0'
NEGATIVE = 'pc game, console game, video game, cartoon, childish, ugly'
FPS = 24


def frame_count(duration, fps=FPS):
    # LTX needs 8k + 1 frames.
    return max(1, round(duration * fps / 8)) * 8 + 1


def generate_video(request, status, progress_stage):
    import gc
    from pathlib import Path
    import torch
    import nodes
    import comfy.model_management as mm
    from comfy_extras.nodes_lt import EmptyLTXVLatentVideo, LTXVConcatAVLatent, LTXVSeparateAVLatent, LTXVConditioning, LTXVDualCFGGuider
    from comfy_extras.nodes_lt_audio import LTXVEmptyLatentAudio, LTXVAudioVAEDecode
    from comfy_extras.nodes_lt_upsampler import LTXVLatentUpsampler
    from comfy_extras.nodes_hunyuan import LatentUpscaleModelLoader
    from comfy_extras.nodes_custom_sampler import KSamplerSelect, ManualSigmas, RandomNoise, SamplerCustomAdvanced
    from comfy_extras.nodes_video import CreateVideo

    p = request['payload']
    unet, encoder, video_vae_name, audio_vae_name, upscaler_name = request['files']
    fps = p.get('fps', FPS)
    generate_audio = p.get('generate_audio', True)
    frames = frame_count(p['duration'], fps)

    status('Loading LTX-2.5 text encoder', 2)
    clip = nodes.CLIPLoader().load_clip(encoder, 'ltxv')[0]
    status('Understanding your prompt', 5)
    positive = nodes.CLIPTextEncode().encode(clip, p['prompt'])[0]
    negative = nodes.CLIPTextEncode().encode(clip, NEGATIVE)[0]
    positive, negative = LTXVConditioning.execute(positive, negative, float(fps)).result
    # Conditioning is ready; free the 12B encoder before the 22B transformer loads.
    del clip
    mm.unload_all_models(); gc.collect(); mm.soft_empty_cache()

    status('Loading LTX-2.5 video model', 10)
    model = nodes.UNETLoader().load_unet(unet, 'default')[0]
    video_vae = nodes.VAELoader().load_vae(video_vae_name)[0]
    audio_vae = nodes.VAELoader().load_vae(audio_vae_name)[0]
    upscaler = LatentUpscaleModelLoader.execute(upscaler_name)[0]

    video = EmptyLTXVLatentVideo.execute(p['width'] // 2, p['height'] // 2, frames, 1)[0]
    audio = LTXVEmptyLatentAudio.execute(frames, float(fps), 1, audio_vae)[0]
    guider = LTXVDualCFGGuider.execute(model, positive, negative, 1, 1)[0]
    sampler = KSamplerSelect.execute('euler_ancestral')[0]

    progress_stage[0] = 'Drafting motion and sound'
    status(progress_stage[0], 15)
    draft = SamplerCustomAdvanced.execute(RandomNoise.execute(p['seed'])[0], guider, sampler, ManualSigmas.execute(STAGE_ONE)[0], LTXVConcatAVLatent.execute(video, audio)[0])[0]
    video, audio = LTXVSeparateAVLatent.execute(draft).result

    status('Upscaling to full resolution', 55)
    video = LTXVLatentUpsampler.execute(video, upscaler, video_vae)[0]
    progress_stage[0] = 'Refining full-resolution detail'
    status(progress_stage[0], 60)
    refined = SamplerCustomAdvanced.execute(RandomNoise.execute(42)[0], guider, sampler, ManualSigmas.execute(STAGE_TWO)[0], LTXVConcatAVLatent.execute(video, audio)[0])[0]
    video, audio = LTXVSeparateAVLatent.execute(refined).result

    del model
    mm.unload_all_models(); gc.collect(); mm.soft_empty_cache()
    status('Decoding video', 88)
    images = nodes.VAEDecodeTiled().decode(video_vae, video, 512, 64, 64, 16)[0]
    sound = None
    if generate_audio:
        status('Decoding sound', 94)
        sound = LTXVAudioVAEDecode.execute(audio, audio_vae)[0]
    status('Encoding MP4', 97)
    CreateVideo.execute(images, fps, audio=sound)[0].save_to(str(Path(request['output_path'])), format='mp4', codec='h264')
    status('Complete', 100, done=True, width=int(images.shape[2]), height=int(images.shape[1]), frames=int(images.shape[0]), fps=fps, generate_audio=generate_audio, peak_vram_mb=round(torch.cuda.max_memory_allocated() / 1024 ** 2))
