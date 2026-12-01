"""Pinned artifacts and readiness reported by the shared ComfyUI engine."""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
import httpx
from .config import DATA, MODEL, NATIVE_MODELS, SHARED_MODELS
from .comfy_client import comfy

QWEN_REV = 'aacf31a6d48e707f352ecba714cee0680da3479b'
MOSS_REV = '2929efe3cdd506c0a430bcfca70a9a8d805cc095'
H3_REV = '912b6e38b2092ec4d2e86d24183e0d59ea059d48'
FLUX3_PUP_REV = 'a57899549f8f6f64c6c4d88db30827d496ff76d0'
LTX25_REV = '49b093a39c19169a8a81721dcc541e07e945232f'
PROMPT_WEIGHTS = (
    ('qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors', 'W4A8'),
    ('qwen3.5_9b_flux3_prompt_upsampler_int8_convrot.safetensors', 'INT8'),
    ('qwen3.5_9b_flux3_prompt_upsampler_bf16.safetensors', 'BF16 / ComfyUI offload'),
)

def artifact(repo, revision, path, size, sha256):
    return dict(repository=repo, revision=revision, path=path, size=size, sha256=sha256)

MOSS = [
    artifact('Comfy-Org/MOSS-Image', MOSS_REV, 'diffusion_models/moss_image_sft_int8_convrot.safetensors',
             5413698958, 'b4d1475bc7eeffd7b809e82ea13a1fba1fb85c4e18365af3813722faa5c0fe4f'),
    artifact('Comfy-Org/MOSS-Image', MOSS_REV, 'text_encoders/qwen3.5_9b_int8_convrot.safetensors',
             9748121532, '32e3787472f708fa5f83624acbf5ef23f7fc89c439e05065ea57cfe5a97f025a'),
    artifact('Comfy-Org/MOSS-Image', MOSS_REV, 'vae/flux2-vae.safetensors',
             336211292, '868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3'),
    dict(**artifact('lodestones/MOSS-Image-SFT-8-steps-dmd', 'f95df83b5e90ae91ea412434b3f9b7f1c8c6314f',
         'loras/MOSS-Image-SFT-8-steps-dmd_lodestones.safetensors', 1189176800,
         '4abb14e39c1a59018907581e609f43616ec6810126144ec2b1d2e6f8969628fe'), remote_path='lora.safetensors'),
]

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
WAN_22 = 'Comfy-Org/Wan-2.2'
WAN_22_REV = '5df3a4a3ed0628002308022198249dbbbd045d09'
WAN_5B = [
    dict(**artifact(repo, revision, path, size, digest), remote_path='split_files/' + path)
    for repo, revision, path, size, digest in (
        (WAN_22, WAN_22_REV, 'diffusion_models/wan2.2_ti2v_5B_fp16.safetensors', 9999658848, '456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e'),
        ('Comfy-Org/Wan-2.1', 'd6258323e18f14c60d37899da97ca555f3118259', 'text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors', 6735906897, 'c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68'),
        (WAN_22, WAN_22_REV, 'vae/wan2.2_vae.safetensors', 1409400960, 'e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156'),
    )
]
# Wan 2.2 I2V 14B Lightning (WAMU v3): the model behind the JCisHERE/wan2-2-i2v-v3 Space
# (thornmaze/WAMU_v3_WAN2.2_I2V_LIGHTNING), as ComfyUI FP8-scaled single files.
# Order matters: high-noise transformer, encoder, VAE (Graph.loaders), then the low-noise transformer.
WAMU_V3 = 'asaishu/WAMU_v3_WAN2.2_I2V_ComfyUI_fp8'
WAMU_V3_REV = '135077402feec43e05cb9be40e683523bb61830c'
WAN_I2V_LIGHTNING = [
    artifact(WAMU_V3, WAMU_V3_REV, 'diffusion_models/wamu_v3_i2v_high_noise_14B_fp8_scaled.safetensors',
             14294715976, 'e20f1983e131bb2b96c888108612705a537932e354361400355104c66d5c8ce2'),
    artifact(WAMU_V3, WAMU_V3_REV, 'text_encoders/wamu_v3_umt5_xxl_fp8_e4m3fn_scaled.safetensors',
             6735909793, 'fda8ab2fbcf1c9043e20be444cf33096b6949c8b313ee515211c4a21d564dc23'),
    dict(**artifact(WAN_22, WAN_22_REV, 'vae/wan_2.1_vae.safetensors',
                    253815318, '2fc39d31359a4b0a64f55876d8ff7fa8d780956ae2cb13463b0223e15148976b'),
         remote_path='split_files/vae/wan_2.1_vae.safetensors'),
    artifact(WAMU_V3, WAMU_V3_REV, 'diffusion_models/wamu_v3_i2v_low_noise_14B_fp8_scaled.safetensors',
             14294715976, '6c7f201072bd3a2829a93072addbb612c3a3eb1197e83eb03890ab069f2e7428'),
]
# Pinned download sources for the upscalers (official or original-author repositories, safetensors only).
SEEDVR2 = 'Comfy-Org/SeedVR2'
SEEDVR2_REV = 'a31b4bb015e3c4c5e0f518cfbe071c808e3929ce'
SEEDVR2_VAE = dict(**artifact(SEEDVR2, SEEDVR2_REV, 'vae/seedvr2_ema_vae_fp16.safetensors',
                              501324814, '20678548f420d98d26f11442d3528f8b8c94e57ee046ef93dbb7633da8612ca1'))


def root_file(repo, revision, path, size, sha256):
    return dict(**artifact(repo, revision, path, size, sha256), remote_path=path.split('/', 1)[1])


CATALOG = {
    'wan22-i2v-lightning': dict(
        name='Wan 2.2 I2V 14B Lightning', family='Wan 2.2', task='video', adapter='wan-i2v-lightning',
        precision='FP8 scaled', license='See model page',
        license_url='https://huggingface.co/thornmaze/WAMU_v3_WAN2.2_I2V_LIGHTNING',
        description='Image to video in 4–8 steps (WAMU v3 Lightning merge). High/low-noise 14B pair at 16 fps, optional end frame.',
        artifacts=WAN_I2V_LIGHTNING),
    'fasth3': dict(name='FastH3 V2 · NVFP4', family='MiniMax H3', task='video', precision='NVFP4 / INT4', license='See model files',
                   description='Text or start image to video. Eight steps at 24 fps with optional generated audio.', artifacts=[
                       dict(path='diffusion_models/fastvideo_fasth3_8step_v2_pruned_nvfp4.safetensors', size=13612462670),
                       dict(path='text_encoders/qwen3vl_32b_minimax_h3_int4_convrot.safetensors', size=14952506624),
                       *H3[2:4],
                   ]),
    'wan22-5b': dict(name='Wan 2.2 · 5B Text / Image to Video', family='Wan 2.2', task='video', precision='FP16 / FP8', license='Apache-2.0',
                     license_url='https://huggingface.co/Comfy-Org/Wan-2.2', description='Generate silent video from text or an optional start image. Up to five seconds at 24 fps.', artifacts=WAN_5B),
    'ltx25-uncensored': dict(
        name='LTX-2.5 Uncensored Turbo v1.1', family='LTX-2.5', task='video', adapter='ltx-turbo',
        precision='FP8 scaled / INT8', license='See model page',
        license_url='https://huggingface.co/frtertaer/LTX-2.5-uncensored-v1.1-FP8',
        description='Pre-merged Turbo v1.1. Text or image to video with optional sound; 4–16 steps.',
        artifacts=[dict(**artifact('frtertaer/LTX-2.5-uncensored-v1.1-FP8', '66cfb26ed3639ccf9fb1360b37a523ed4f9c5c54', path, size, digest), remote_path='split/' + path) for path, size, digest in (
            ('diffusion_models/ltx25_uncensored_v1.1-fp8_scaled.safetensors', 21473651432, '25a62cfdbcf7337c5c610447ce446330d21ccde44c8d31a4ae725bab0a9e9de9'),
            ('text_encoders/gemma4_12b_ltx25_uncensored-int8.safetensors', 13157517698, '61e0ada28e8e016e5c5bbd7a830b0c4ed4a574a203e0d7d347db6474b77d00c9'),
            ('vae/ltx25_uncensored_video_vae.safetensors', 1472223346, '847e14ca7f3355debca0cea4eaa24ac0fbcdf0061da054ac89ca638a869ddba3'),
            ('vae/ltx25_uncensored_audio_vae.safetensors', 364866540, 'c52733d37f6a7fb7949c3dc0fb468c6cb2169e4d836983a73babb9f0d54837a5'),
        )]),
    'flux3-prompt-upsampler': dict(
        name='Official FLUX 3 Prompt Upsampler · 9B', family='FLUX 3', task='prompt',
        adapter='flux3-prompt', precision='ComfyUI-selected weights', license='Apache-2.0',
        license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-pup',
        description='BFL’s Qwen3.5-9B prompt rewriting model, running through the shared ComfyUI queue.',
        artifacts=[
            dict(**artifact('black-forest-labs/flux-3-image-klein-pup', FLUX3_PUP_REV,
                            'text_encoders/qwen3.5_9b_flux3_prompt_upsampler_bf16.safetensors',
                            18819722392, 'f5062a1fba3e63afe5c88349a311903fec06c959b362f1247127e63d5c860ed4'),
                 remote_path='model.safetensors'),
            dict(**artifact('black-forest-labs/flux-3-image-klein-pup', FLUX3_PUP_REV,
                            'prompt_upsamplers/flux3/system_prompts.json',
                            12602, 'b5da3ed8bc04ab59dbdb747930f7dbff847e868903fed8028f85ee1a4ac82fb4'),
                 remote_path='system_prompts.json'),
        ]),
    'realesrgan-x4': dict(name='RealESRGAN x4 Plus', family='RealESRGAN', task='upscale', precision='FP32', license='BSD-3-Clause', license_url='https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE', artifacts=[root_file('Comfy-Org/Real-ESRGAN', '5fd49b7b278836f48af63ecd314d0f98ab336105', 'upscale_models/RealESRGAN_x4plus.safetensors', 66857836, '37f9a931c215f040aa6d50f711f2cb115f713c46df1d0d6469a8bd7bfe9a60bb')]),
    'ultrasharp-v2': dict(name='UltraSharp V2', family='ESRGAN', task='upscale', adapter='spandrel', precision='FP32', description='Crisp edges for illustration, graphics, and product images.', artifacts=[root_file('Kim2091/UltraSharpV2', '2d1db39ff692c111da92112d49f833e4ad7035ae', 'upscale_models/4x-UltraSharpV2.safetensors', 139792588, '2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7')]),
    'nomos8k-dat': dict(name='Nomos8k DAT', family='DAT', task='upscale', adapter='spandrel', precision='FP32', description='Texture-focused enhancement for photography.', artifacts=[root_file('Phips/4xNomos8kDAT', 'b727ff61e956d7c170b0a00f6c5f86efb75ea190', 'upscale_models/4xNomos8kDAT.safetensors', 154152604, '1ddb1be06180daae8d583ef387c1020abed32085a0448bca624f4f4310949868')]),
    'kandinsky-imagesr': dict(name='Kandinsky ImageSR 2.0', family='Kandinsky', task='upscale', adapter='kandinsky', precision='BF16', license='MIT', license_url='https://huggingface.co/NidAll/Kandinsky-ImageSR-2.0-ComfyUI', description='Same-size enhancement or 2× / 4× upscaling with adjustable detail and protection masks.', max_output_pixels=40_000_000, artifacts=[dict(path='diffusion_models/kandinsky-imagesr-2.0-bf16.safetensors', size=7959813424), dict(path='vae/ae.safetensors', size=335304388)]),
    'seedvr2-3b': dict(name='SeedVR2 · 3B', family='SeedVR2', task='upscale', adapter='seedvr', precision='INT8 / FP16', license='Apache-2.0', license_url='https://github.com/ByteDance-Seed/SeedVR', description='Diffusion restoration for natural detail. Slower than RealESRGAN.', max_output_pixels=40_000_000, artifacts=[artifact(SEEDVR2, SEEDVR2_REV, 'diffusion_models/seedvr2_3b_int8_convrot.safetensors', 3458259704, 'c3dec8bcc5916843a8a858572970597462e1f2dc598d6dfd818f6cd40f53a157'), SEEDVR2_VAE]),
    'seedvr2-7b': dict(name='SeedVR2 · 7B', family='SeedVR2', task='upscale', adapter='seedvr', precision='INT8 / FP16', license='Apache-2.0', license_url='https://github.com/ByteDance-Seed/SeedVR', description='Larger restoration model. Uses more memory and takes longer.', max_output_pixels=40_000_000, artifacts=[artifact(SEEDVR2, SEEDVR2_REV, 'diffusion_models/seedvr2_7b_int8_convrot.safetensors', 8334897976, '5aa0d25fc9d35e449b659d0c9a5dcb22e2a4fa04032101b95a39da42b32c1be6'), SEEDVR2_VAE]),
    'flux2-klein-4b': dict(name='FLUX.2 Klein · 4B', family='FLUX.2', task='image', adapter='flux2', precision='BF16', license='Apache-2.0', license_url='https://huggingface.co/black-forest-labs/FLUX.2-klein-4B', artifacts=[dict(**artifact('Comfy-Org/flux2-klein','5b3abca5c0dc1ecd4eaf3340868d09063fc1c965','diffusion_models/flux-2-klein-4b.safetensors',7751105712,'ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343'),remote_path='split_files/diffusion_models/flux-2-klein-4b.safetensors'),dict(path='text_encoders/qwen_3_4b.safetensors',size=8044982048),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    # FLUX 3 Image Klein reuses existing local INT8 files; the official repository is gated, so these are not downloadable here.
    'flux3-klein': dict(name='FLUX 3 Image Klein', family='FLUX 3', task='image', adapter='flux3', precision='INT8 / FP8', license='FLUX Kommunity License', license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy', description='Newest FLUX. Fast step-distilled model, 16 steps.', artifacts=[dict(path='diffusion_models/flux3_image_klein_sd_int8_convrot.safetensors',size=5827874779),dict(path='text_encoders/qwen3vl_4b_fp8_scaled.safetensors',size=5242467968),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    'flux3-klein-base': dict(name='FLUX 3 Image Klein · Base', family='FLUX 3', task='image', adapter='flux3', precision='INT8 / FP8', license='FLUX Kommunity License', license_url='https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy', description='Undistilled FLUX 3. 50 steps with guidance and negative prompts. Slower.', artifacts=[dict(path='diffusion_models/flux3-image-klein-base-int8-convrot.safetensors',size=5807427339),dict(path='text_encoders/qwen3vl_4b_fp8_scaled.safetensors',size=5242467968),dict(path='vae/flux2-vae.safetensors',size=336211292)]),
    'moss-image': dict(name='MOSS-Image · 5B', family='MOSS-Image', task='image', adapter='moss',
        precision='INT8 / BF16', license_url='https://huggingface.co/Comfy-Org/MOSS-Image',
        description='Text-to-image with positioned regions, character sheets, and local prompt enhancement.',
        artifacts=MOSS),
    'z-image-turbo': dict(name='Z-Image Turbo', family='Z-Image', task='image', adapter='zimage', precision='BF16', license='Apache-2.0', license_url='https://huggingface.co/Tongyi-MAI/Z-Image-Turbo', description='Fast photoreal 6B model from Alibaba Tongyi. 8 steps.', artifacts=[dict(path='diffusion_models/z_image_turbo_bf16.safetensors',size=12309866400),dict(path='text_encoders/qwen_3_4b.safetensors',size=8044982048),dict(path='vae/ae.safetensors',size=335304388)]),
    'qwen21-full': dict(name='Qwen-Image 2.1 · Full', family='Qwen-Image 2.1', task='image', precision='INT8 / BF16', license='Qwen Research License', license_url='https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE', artifacts=QWEN_FULL),
    'qwen21': dict(name='Qwen-Image 2.1 Turbo', family='Qwen-Image 2.1', task='image', precision='INT8 / BF16', license='Qwen Research License', license_url='https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE', artifacts=QWEN),
    # Reuse the local INT8 transformer/encoder/upscaler; download VAEs from the pinned official source with authorized HF access.
    'ltx25': dict(name='LTX-2.5 · 22B video', family='LTX-2.5', task='video', adapter='ltx', precision='INT8 / BF16', license='LTX-2 Community License', license_url='https://huggingface.co/Lightricks/LTX-2.5', description='Newest local video model from Lightricks. Up to 1280 × 720 with sound.', artifacts=[dict(path='diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors',size=21504034224),dict(path='text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors',size=15372969374),*LTX25_VAES,dict(path='latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors',size=995778752)]),
    'h3': dict(name='MiniMax H3 · 8-step video', family='MiniMax H3', task='video', precision='INT8 / NVFP4', license='MiniMax H3 Community License', license_url='https://huggingface.co/MiniMaxAI/MiniMax-H3', artifacts=H3),
}

def model_artifacts(model_id):
    artifacts = CATALOG[model_id]['artifacts']
    # This is the same undistilled Qwen 2.1 model in the already-installed GGUF format.
    # Never substitute it for the separate eight-step Turbo model.
    if model_id == 'qwen21-full':
        filename = 'qwen-image-2.1-step90000-Q8_0.gguf'
        native = comfy.choices('diffusion_models')
        if not any(name.replace('\\', '/').rsplit('/', 1)[-1] == Path(artifacts[0]['path']).name for name in native):
            for name in comfy.choices('diffusion_models_gguf'):
                if name.replace('\\', '/').rsplit('/', 1)[-1] == filename:
                    for root in (NATIVE_MODELS, SHARED_MODELS):
                        path = (root / 'diffusion_models' / name).resolve()
                        if path.is_relative_to((root / 'diffusion_models').resolve()) and path.is_file():
                            return [dict(path='diffusion_models/' + name, size=path.stat().st_size, loader='UnetLoaderGGUF'), *artifacts[1:]]
    return artifacts


def model_summary(model, *, hardware=True):
    """Presentation metadata: filenames only; installation paths/hashes stay internal."""
    keys = {'id', 'name', 'family', 'task', 'precision', 'license', 'license_url', 'description',
            'max_output_pixels', 'installed', 'loaded', 'runtime_available', 'runnable', 'validated',
            'status', 'missing_bytes', 'reused_bytes', 'upscale_options'}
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
    category, filename = item['path'].split('/', 1)
    for root in (NATIVE_MODELS, SHARED_MODELS):
        path = root / item['path']
        if path.is_file() and path.stat().st_size == item['size']:
            return path
        if category in {'diffusion_models', 'text_encoders', 'vae', 'loras', 'upscale_models', 'latent_upscale_models'}:
            category_root = (root / category).resolve()
            for name in comfy.choices(category):
                if name.replace('\\', '/').rsplit('/', 1)[-1] != Path(filename).name:
                    continue
                candidate = (category_root / name).resolve()
                if candidate.is_relative_to(category_root) and candidate.is_file() and candidate.stat().st_size == item['size']:
                    return candidate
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
    missing = [item for item in model_artifacts(model_id) if not locate(item)]
    if any('repository' not in item for item in missing):
        return 'Some required files need manual setup. Get them from the model page, then Refresh.'
    if any(item.get('requires_auth') for item in missing) and not huggingface_token():
        return 'Hugging Face access is required. Accept access on the model page and sign in locally, then Refresh.'
    return None

def required_nodes(model_id):
    common = {'UNETLoader', 'CLIPLoader', 'VAELoader', 'SamplerCustomAdvanced', 'KSamplerSelect', 'RandomNoise'}
    if model_id == 'flux3-prompt-upsampler':
        return {'CLIPLoader', 'TextGenerateV2', 'SaveText'}
    spec = CATALOG[model_id]
    if model_artifacts(model_id)[0].get('loader') == 'UnetLoaderGGUF':
        common.remove('UNETLoader')
        common.add('UnetLoaderGGUF')
    if model_id == 'moss-image':
        return {'UNETLoader', 'CLIPLoader', 'VAELoader', 'LoraLoaderModelOnly', 'LoadImage',
                'MOSSGenerateLite_SatoDive', 'MOSSPromptEnhancerLite_SatoDive'}
    if model_id == 'kandinsky-imagesr':
        return {'LoadImage', 'LoadImageMask', 'SaveImage', 'VAELoader', 'KandinskyImageSR2Loader',
                'KandinskyImageSR2Upscale', 'KandinskyImageSR2MaskedDualUpscale'}
    if spec['task'] == 'upscale':
        return {'LoadImage', 'SaveImage', 'UNETLoader', 'VAELoader', 'SeedVR2Preprocess', 'SeedVR2Conditioning', 'SeedVR2PostProcessing', 'VAEEncodeTiled', 'VAEDecodeTiled', 'KSampler'} if spec.get('adapter') == 'seedvr' else {'LoadImage', 'UpscaleModelLoader', 'ImageUpscaleWithModel', 'ImageScale', 'SaveImage'}
    if model_id == 'h3':
        return common | {'MiniMaxH3ImageToVideo', 'LoraLoaderModelOnly', 'BasicGuider', 'BasicScheduler', 'VAEDecodeAudio', 'VAEDecode', 'CreateVideo', 'SaveVideo'}
    if model_id == 'fasth3':
        return common | {'MiniMaxH3ImageToVideo', 'BlockSparseAttention', 'MiniMaxH3SigmaShift', 'BasicGuider', 'BasicScheduler', 'VAEDecodeAudio', 'VAEDecodeTiled', 'VHS_VideoCombine', 'LoadImage'}
    if model_id == 'wan22-5b':
        return {'UNETLoader', 'CLIPLoader', 'VAELoader', 'CLIPTextEncode', 'ModelSamplingSD3', 'Wan22ImageToVideoLatent', 'KSampler', 'VAEDecode', 'CreateVideo', 'SaveVideo', 'LoadImage'}
    if model_id == 'wan22-i2v-lightning':
        return {'UNETLoader', 'CLIPLoader', 'VAELoader', 'CLIPTextEncode', 'ModelSamplingSD3', 'WanImageToVideo',
                'WanFirstLastFrameToVideo', 'KSamplerAdvanced', 'VAEDecode', 'CreateVideo', 'SaveVideo', 'LoadImage'}
    if model_id == 'ltx25-uncensored':
        return {'UNETLoader', 'CLIPLoader', 'VAELoader', 'CLIPTextEncode', 'LTXVConditioning', 'EmptyLTXVLatentVideo', 'LTXVEmptyLatentAudio', 'LTXVConcatAVLatent', 'LTXVSeparateAVLatent', 'LTXVImgToVideoInplace', 'KSampler', 'VAEDecodeTiled', 'LTXVAudioVAEDecode', 'CreateVideo', 'SaveVideo', 'LoadImage'}
    if model_id == 'ltx25':
        return common | {'CLIPTextEncode', 'LTXVConditioning', 'LTXVDualCFGGuider', 'EmptyLTXVLatentVideo', 'LTXVEmptyLatentAudio', 'LTXVConcatAVLatent', 'LTXVSeparateAVLatent', 'LTXVLatentUpsampler', 'LatentUpscaleModelLoader', 'ManualSigmas', 'VAEDecodeTiled', 'LTXVAudioVAEDecode', 'CreateVideo', 'SaveVideo'}
    common |= {'SaveImage', 'VAEDecode', 'BasicGuider', 'CFGGuider'}
    if model_id.startswith('qwen21'):
        return common | {'TextEncodeQwenImage21', 'QwenImage21Cache', 'EmptySD3LatentImage', 'ManualSigmas' if model_id == 'qwen21' else 'BasicScheduler'}
    return common | {'CLIPTextEncode', 'EmptyFlux2LatentImage' if model_id.startswith('flux') else 'EmptySD3LatentImage',
                     'Flux2Scheduler' if model_id.startswith('flux2') else 'BasicScheduler'} | ({'ReferenceMultiLatent'} if model_id.startswith('flux3') else {'ModelSamplingAuraFlow'} if model_id == 'z-image-turbo' else set())


def server_catalog(store):
    info = comfy.information()
    paths = comfy.choices('diffusers')
    sdxl = any(path.replace('\\', '/').rstrip('/').split('/')[-1] == 'sdxl' for path in paths)
    result = [dict(id='sdxl', name='Stable Diffusion XL 1.0', task='image', family='SDXL', installed=sdxl or (MODEL/'model_index.json').is_file(),
                   loaded=False, runnable=sdxl, runtime_available=bool(info), precision='FP16', license='CreativeML Open RAIL++-M'),
              dict(id='diagnostic', name='Diagnostic image (CPU, not AI)', task='image', family='diagnostic', installed=True,
                   loaded=False, runnable=True, runtime_available=True, precision='CPU')]
    for id, spec in CATALOG.items():
        components = []
        for item in model_artifacts(id):
            category, filename = item['path'].split('/', 1)
            visible = category in {'diffusion_models', 'text_encoders', 'vae', 'loras', 'upscale_models', 'latent_upscale_models'} and any(name.replace('\\', '/').rsplit('/', 1)[-1] == Path(filename).name for name in comfy.choices(category))
            if item.get('loader') == 'UnetLoaderGGUF':
                visible = item['path'].split('/', 1)[1] in comfy.choices('diffusion_models_gguf')
            local = locate(item)
            components.append({**item, 'present': bool(local or visible), 'visible': visible, 'local_path': str(local) if local else None, 'downloadable': 'repository' in item})
        installed = all(component['present'] for component in components)
        if id == 'flux3-prompt-upsampler' and any(name.replace('\\', '/').rsplit('/', 1)[-1] in {filename for filename, precision in PROMPT_WEIGHTS} for name in comfy.choices('text_encoders')):
            components[0].update(present=True, visible=True)
            installed = all(component['present'] for component in components)
        upscale_options = {}
        if id == 'kandinsky-imagesr':
            inputs = info.get('ModelAttentionBackend', {}).get('input', {}).get('required', {})
            attention = inputs['attention'][1].get('options', []) if 'attention' in inputs else []
            upscale_options = {'upscale_options': {'attention': attention}}
        missing_nodes = sorted(required_nodes(id) - info.keys())
        visible = all(component['visible'] or component['path'].startswith('prompt_upsamplers/') and component['present'] for component in components)
        validation = store.get('model_validation', id)
        validation = validation if validation and validation.get('runtime') == 'comfy-server' else None
        runnable = installed and visible and not missing_nodes
        result.append({k: v for k, v in spec.items() if k != 'artifacts'} | upscale_options | ({'precision': 'GGUF Q8 / INT8 / BF16'} if components[0].get('loader') == 'UnetLoaderGGUF' else {}) | dict(id=id, installed=installed, loaded=False, runtime_available=bool(info) and not missing_nodes,
            runnable=runnable, validated=bool(validation), validation=validation, components=components,
            missing_bytes=sum(c['size'] for c in components if not c['present']), reused_bytes=sum(c['size'] for c in components if c['present'] and not str(c['local_path'] or '').startswith(str(NATIVE_MODELS))),
            download_blocked_reason=installation_blocker(id) if not installed else None,
            status='ComfyUI disconnected' if not info else 'Missing ComfyUI nodes: '+', '.join(missing_nodes) if missing_nodes else 'Missing model files' if not installed else 'Register model folders in ComfyUI' if not visible else 'Validated' if validation else 'Ready through ComfyUI'))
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
    files = model_artifacts(model_id)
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
