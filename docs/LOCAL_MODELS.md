# Local model inventory — D: drive

Current runtime, 29 November 2026: all AI inference now targets the existing ComfyUI server on port 8188. The subprocess adapters described in this historical inventory have been removed. See [the current runtime boundary](MODEL_INTEGRATION.md#runtime-boundary).

Inspected on 2 November 2026. Requested model priorities: **Qwen-Image 2.1 for images** and **MiniMax H3 for video**. Following this inventory, native-process adapters and in-app downloads were implemented. Qwen’s Turbo INT8 transformer and VAE were downloaded to the studio folder; its existing encoder is reused from D:. H3’s existing FL2VA weights, NVFP4 encoder, VAEs and 8-step LoRA are reused from D:. The inventory below records what was present before those downloads. Model cards show current installation and validation state.

## MiniMax H3

Found in `D:\ComfyUI\models`:

| Component | Relative file | Size (GiB) |
|---|---|---:|
| First/last-frame video model | diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors | 19.53 |
| Reference-conditioned video model | diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors | 19.53 |
| Text encoder | text_encoders/qwen3vl_32b_minimax_h3_int4_convrot.safetensors | 13.93 |
| Alternate text encoder | text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors | 14.61 |
| Video VAE | vae/minimax_h3_video_vae_int8_convrot.safetensors | 2.62 |
| Audio VAE | vae/minimax_h3_audio_vae_fp32.safetensors | 0.56 |
| 8-step LoRA | loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors | 1.82 |
| 4-step LoRA | loras/minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16.safetensors | 0.34 |

The installed ComfyUI source contains native MiniMax H3 audio/video latent creation, image-to-video, reference-to-video, guide conditioning and sampling support. H3 is a video/audio model family, not a direct replacement for a still-image generator. Checkpoint sizes exceed the target GPU's VRAM individually; the specific quantized formats and offload behavior require validation before claiming studio compatibility.

## Qwen-Image 2.1

Found:

- Native model support in `D:\ComfyUI\comfy\supported_models.py` (`QwenImage21`).
- Encoder implementation in `D:\ComfyUI\comfy\text_encoders\qwen_image21.py`.
- `D:\ComfyUI\models\text_encoders\qwen3vl_8b_int8_convrot.safetensors` (8.71 GiB), matching the encoder family referenced by the installed QwenImage21 code. Exact quantization compatibility still requires testing.

Not found in the inspected model locations:

- A Qwen-Image 2.1 diffusion checkpoint.
- A clearly identified Qwen-Image 2.1 VAE.

Code support and a text encoder do not constitute a complete installed generation pipeline. No model download, conversion, or inference validation was performed during this inventory.

## Other useful installed components

Under `D:\ComfyUI\models`:

- Two FLUX3 Klein image checkpoints (5.41–5.43 GiB).
- Z-Image Turbo BF16 (11.46 GiB).
- SeedVR2 3B and 7B quantized restoration checkpoints and a SeedVR2 VAE.
- RealESRGAN x4plus upscaler.
- SAM 3.1 multiplex FP16 and SAM ViT-B segmentation checkpoints.
- LTX 2.5 video transformer, encoder and latent spatial upscaler.
- Face/person detection and InsightFace files.

`D:\Studio\models` also contains model directories for FLUX Klein, BiRefNet, LaMa, SAM2, depth estimation and several upscalers. Directory presence alone has not been treated as proof that those installations are complete or compatible.

## Search coverage and integration boundary

Inspected `D:\ComfyUI\models`, its model path configuration/source, saved workflow locations, and relevant filenames under `D:\aaa`, `D:\ssss`, `D:\Studio\models` and `D:\Studio\hf-cache`. No active extra model path YAML was present at `D:\ComfyUI\extra_model_paths.yaml`; the launch script uses the default ComfyUI model root.

Existing weights should be referenced in place rather than duplicated. The studio architecture requires its own production runtime, so using the ComfyUI HTTP server as its required backend would be an architectural change. Quantized `convrot` and NVFP4/AWQ artifacts must not be assumed to load through the current SDXL Diffusers adapter.

Next implementation work: identify and obtain the missing Qwen-Image 2.1 checkpoint/VAE, validate its quantized runtime against the installed encoder, then build a separate adapter. H3 belongs in the separate video workflow and requires memory/offload and encoder/VAE compatibility checks.
