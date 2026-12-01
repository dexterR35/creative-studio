# Qwen 2.1 and MiniMax H3 integration

The 29 November 2026 source migration submits all AI inference to the existing ComfyUI server on port 8188. The separate image/video/upscale, BiRefNet and prompt workers have been removed. The measurements below describe the previous implementation tested on 2 November; they do not validate the migrated workflows. Model validation now requires a successful shared-server result.

## What runs

| Model | Studio workspace | Observed result |
|---|---|---|
| Qwen-Image 2.1 Turbo INT8 | Image | Generated a real 512×512 image, persisted its asset and seed, opened it as an image layer in the editor |
| MiniMax H3 FL2VA INT8 + NVFP4 encoder | Video | Generated a 256×256, five-frame smoke-test clip with audio; saved H.264 video/AAC audio in MP4 and downloaded it through the browser |

Full Qwen-Image 2.1 is now the default image model; Turbo remains available for faster previews. SDXL and the diagnostic image remain selectable. H3 is kept in the video workspace rather than offered as an image model. H3 supports text input and an optional first-frame asset; only text-to-video was exercised in this smoke test.

## Shared files and downloads

- Reused the Qwen3-VL 8B encoder from `D:\ComfyUI\models` (8.71 GiB).
- Reused H3’s existing FL2VA transformer, NVFP4 encoder, video/audio VAEs and 8-step LoRA (39.14 GiB total).
- Downloaded only Qwen’s missing Turbo INT8 transformer and BF16 VAE into `AIStudioData/models/native` (7.39 GiB total).
- Added the undistilled Full INT8 transformer (6.76 GiB), reusing the same encoder and VAE. Full and Turbo use separate transformer checkpoints and catalog IDs (`qwen21-full` / `qwen21`).
- Existing shared files are not copied or modified. Presence checks include expected filename and byte size. Downloaded artifacts are additionally verified against pinned SHA-256 hashes.
- The model catalog pins Comfy-Org/Qwen-Image-2.1 at `aacf31a6d48e707f352ecba714cee0680da3479b` and Comfy-Org/MiniMax-H3 at `912b6e38b2092ec4d2e86d24183e0d59ea059d48`.
- Models & downloads can queue missing-file downloads, display progress, cancel and resume partial downloads. Source repositories and filenames are allowlisted; downloaded code is never executed.

## Runtime boundary

Studio owns settings, job records, history, assets, downloads and output handling. `backend/app/comfy_graphs.py` builds native API workflows; `comfy_client.py` submits and monitors them through the shared ComfyUI queue; `comfy_adapter.py` imports saved outputs and preserves masks, alpha and tiled SeedVR blending. `runtime.py` coordinates these requests without importing Torch or running models.

Qwen, FLUX, Z-Image, SDXL, H3, LTX, upscalers, background removal, prompt expansion, camera, motion and scene operations use **127.0.0.1:8188**. CPU diagnostics, image compositing and ordinary editor operations remain local CPU work. No second ComfyUI server, automatic ComfyUI startup, global queue clear or model-free request is issued.

ComfyUI owns model loading, offloading and inference scheduling alongside OpenJutsu. Prompt ids are persisted before submission. Reopening Studio reconnects to saved image/video/upscale prompts; a lost response does not automatically submit a second workflow. Cancellation deletes only that Studio job's pending ids and sends a targeted interrupt if one is running. Closing Studio leaves submitted ComfyUI work running. Model files stay in place; `ComfyUI-Creative-Studio` registers Studio's model directories and executes the existing BiRefNet architecture inside ComfyUI. Prompt expansion uses native `CLIPLoader`, `TextGenerateV2` and `SaveText`, with no Transformers subprocess fallback.

Activation on 29 November 2026: rendering finished; Studio's Python 3.12 environment and frontend dependencies were installed. ComfyUI's existing Torch stack was retained; its missing `timm` dependency was installed. The frontend production build and submission tests pass, and the updated backend suite covers the shared transport, recovery, targeted cancellation and native graphs. Studio listens on 8000 and the single ComfyUI server on 8188; the old scene service on 8190 was retired. Only the main Git branch exists. Current live inference results are recorded in docs/VALIDATION.md.

The installed Qwen-Image 2.1 Full Q8 GGUF is reused through `UnetLoaderGGUF` when the canonical INT8 Full transformer is absent. The same Qwen 2.1 encoder and VAE are retained, and Models reports the selected precision. The Full checkpoint never substitutes for Qwen Turbo. Other absent catalog weights remain unavailable until installed; historical inventory entries refer to the previous machine layout.

## Measurements and checks

| Test | Total processing | Child-reported peak allocated VRAM |
|---|---:|---:|
| Qwen 512×512, fixed Turbo 8-step schedule, seed 42 | 52.183 s | 9,206 MiB |
| H3 256×256, 5 frames, 8-step acceleration, seed 42 | 113.584 s | 13,744 MiB |

These include cold process/model setup and are individual smoke-test measurements. They are not promises for larger images or longer videos. H3’s default UI resolutions and longer durations still need their own memory, speed and quality benchmarks.

The H3 MP4 was opened with PyAV: H.264 and AAC streams were found; five video frames and seven decoded audio frames were readable. The browser video preview and MP4 download worked. Qwen’s generated pixels were visually inspected and its Open in Editor action was verified.

Automated suite: **33 tests passed** after editor and Full-model additions. Full-model checks cover default/custom sampling, editor acceptance, distinct transformer artifacts with shared components, and native-worker routing. New checks cover shared-file reuse without network requests, resumable range downloads, pinned revision URLs, checksum rejection, cancellation preserving partial files, allowlist rejection, and distinct image/video/editor model schemas. TypeScript/Vite build passed; the frontend audit reported zero known vulnerabilities.

Validation exposed and corrected Windows progress-file replacement contention and gradient-enabled VAE output conversion. Native child-process VRAM measurements are retained instead of being overwritten by the parent runtime’s empty CUDA allocation counters.

## Reference implementations

- [Qwen-Image 2.1 official repository](https://github.com/QwenLM/Qwen-Image-2.1)
- [Qwen-compatible quantized files and Turbo workflows](https://huggingface.co/Comfy-Org/Qwen-Image-2.1)
- [MiniMax H3 official model](https://huggingface.co/MiniMaxAI/MiniMax-H3)
- [H3-compatible model components](https://huggingface.co/Comfy-Org/MiniMax-H3)

Qwen single-reference editing and masked fill are available through the editor. This integration does not yet add multiple-reference controls, H3 Ref2VA controls, a video timeline, or standalone packaging of the native runtime.

## General-purpose studio and Full checkpoint

The product is named **AI Creative Studio**. The UI has neutral branding, a reading-room image prompt, a forest video prompt, and photography/illustration/product/cinematic inspiration. Saved projects, assets, and custom presets are preserved. The architecture document now describes a general-purpose creative tool.

Full uses the official undistilled 7B checkpoint in INT8 form (not the Turbo weights with extra steps). Downloads pin SHA-256 `cb74113cb03faecd79611b01fd7fd642f0aa60d6f0b95086abee214d75eaa57d`. Sampling uses Euler with the runtime's simple scheduler and the requested step count. The UI/API defaults are 40 steps, guidance 1. Guidance above 1 enables negative conditioning through CFG; Turbo retains its fixed 8-step schedule with guidance 1. Both preserve the same asset, seed, mask, and job-history contracts.

Sampling references: [official Full example (40 steps)](https://github.com/QwenLM/Qwen-Image-2.1), [native Full workflow (Euler/simple)](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_qwen_image_2_1_t2i.json).

Full validation: job `dbdd73a600374ec89c515fccb30a65cc`, 1024×1024 reading room, 40 Euler/simple steps, guidance 1, seed 42: **58.08 seconds**, **9,207 MiB** peak allocated VRAM. Saved asset `4467835ebe0b4b909883eb3a09655392`.

Further integration: FLUX.2 Klein 4B image generation and four additional upscalers are described in [STUDIO_WORKSPACES.md](STUDIO_WORKSPACES.md). FLUX uses a compatible transformer snapshot from `Comfy-Org/flux2-klein`, revision `5b3abca5c0dc1ecd4eaf3340868d09063fc1c965`, SHA-256 `ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343`; its existing encoder and VAE are reused.
