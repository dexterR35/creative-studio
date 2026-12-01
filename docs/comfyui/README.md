# Wan 2.2 I2V 14B Lightning (WAMU v3) — ComfyUI settings

The same model and defaults as the Hugging Face Space `JCisHERE/wan2-2-i2v-v3` (`thornmaze/WAMU_v3_WAN2.2_I2V_LIGHTNING`), as native ComfyUI files. Studio catalog id: `wan22-i2v-lightning`.

## Files (Models & downloads → Wan 2.2 I2V 14B Lightning)

| Folder | File | Size | Source (pinned) |
|---|---|---:|---|
| diffusion_models | wamu_v3_i2v_high_noise_14B_fp8_scaled.safetensors | 14.29 GB | asaishu/WAMU_v3_WAN2.2_I2V_ComfyUI_fp8 @ 1350774 |
| diffusion_models | wamu_v3_i2v_low_noise_14B_fp8_scaled.safetensors | 14.29 GB | same |
| text_encoders | wamu_v3_umt5_xxl_fp8_e4m3fn_scaled.safetensors | 6.74 GB | same |
| vae | wan_2.1_vae.safetensors | 0.25 GB | Comfy-Org/Wan-2.2 @ 5df3a4a |

Total 35.6 GB; each file is SHA-256 verified. Studio stores them in `AIStudioData/models/native` and needs that space plus 1 GB free.

## Settings

| Setting | Space | ComfyUI |
|---|---|---|
| Steps | 6 (4–8 typical) | `KSamplerAdvanced` steps 6, split across the two experts |
| Expert switch | boundary_ratio 0.9 | high-noise steps 0→2, low-noise 2→end (shift 3, 6 steps) |
| Flow shift | 3 | `ModelSamplingSD3` shift 3 on both models |
| Scheduler | UniPCMultistep | sampler `uni_pc`, scheduler `simple` |
| Guidance high / low | 1 / 1 | `cfg` 1 on each sampler (negative prompt has no effect at 1) |
| FPS | 16 | `CreateVideo` fps 16 |
| Frames | duration × 16, snapped to 4k+1 (8–321) | `WanImageToVideo` length, e.g. 5 s → 77, 5.9 s → 93 |
| Resolution | 480–832 per side, multiple of 16 | 832×480, 480×832, 640×640, 832×624 |
| Last image (optional) | yes | `WanFirstLastFrameToVideo` workflow |

The Space's RIFE frame interpolation (Fluidity > 16 fps), runtime LoRA picker and Safe Mode are not part of this workflow.

## Workflows

- `Wan22_I2V_14B_Lightning_WAMU_v3.json` — start image → video
- `Wan22_I2V_14B_Lightning_WAMU_v3_FirstLast.json` — start + end image → video
- `*_api.json` — the API-format graphs Studio submits

The two UI workflows are also copied to ComfyUI's Workflows sidebar (`ComfyUI/user/default/workflows`). Regenerate after changing the graph with:

```
.venv\Scripts\python scripts\export_wan_i2v_workflow.py
```
