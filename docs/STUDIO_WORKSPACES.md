# Creative workspaces

Updated 3 November 2026. The studio is general-purpose; its branding, default prompts, and built-in style suggestions are no longer tied to a single industry. Existing user projects, presets, and artwork remain unchanged.

## Home and Analytics

Studio opens on **Home**. The welcome screen contains search across existing projects, images and tools, shortcuts to the real Studio workspaces, project creation/import, recent creations with a read-only preview, and creative starting points. **Ctrl K** focuses search. A search can also be transferred into the image generator as a prompt; doing so does not submit a generation.

**Analytics** is a separate page linked at the bottom of navigation. It shows creation counts, recorded processing time, success rate, activity by day, model usage, live system GPU information and current workspace totals. Period choices are seven days, thirty days and available job history. Counts come from the current saved history and therefore reflect removed jobs. GPU measurements describe the system GPU shared by all applications. Dates use Europe/Bucharest. Home contains no statistics or GPU widgets.

## Workspace navigation and controls

The left navigation switches between a full sidebar and an icon rail, with its preference saved locally. Generation workspaces have independently scrolling controls and results. The tool catalog opens inside the control pane; its six entries navigate to existing image generation, editing, upscaling, video, presets and library features. Video's tool tabs use the same navigation as Image and Upscale.

Model selection opens a wider panel above the workspace with search, family/availability filters, sampling defaults, precision and setup status. Escape or clicking outside closes it, keyboard focus returns to the selector, and the panel stays inside small viewports. Image prompts keep Expand, the AI-prompt switch and Undo together. Style/Character tiles use actual saved text presets. Advanced sampling settings retain the recommendations and bounds described below.

Creation cards default to wide rows; a layout control switches to a grid and remembers that preference. Preview, editing, upscaling, downloads and Trash still use the existing handlers. Video has reference-frame tiles and compact duration/size/sound controls; custom durations, FPS and seed remain available. Upscaling retains 2×/4× choices. These interface changes activate with a page refresh.

Screenshots: [Home](screenshots/studio-home-expanded.png), [mobile Home](screenshots/studio-home-mobile.png), [Analytics](screenshots/studio-analytics.png), [model browser](screenshots/studio-model-browser.png), [tool catalog](screenshots/studio-tools.png), [video](screenshots/studio-redesign-video.png), [collapsed navigation](screenshots/studio-collapsed.png).

## Image and video results

- Image Generator, Video Generator, and Upscaler have responsive result-card grids instead of small history strips.
- Image cards provide preview, edit, upscale, download, reuse settings, and recoverable removal. Image results can be searched and filtered by completion state.
- Video cards provide playback, download, and recoverable removal. **Edit frame** and **Upscale frame** extract a still frame into the corresponding image tool; they do not edit or upscale the whole video.
- Image generation settings survive browser reloads through a local draft. Results, assets, and jobs remain stored by the backend.
- The Image Generator heading opens an image-tool menu. Image Upscaler also has its own navigation entry and top-level tab.

## Image generation settings

Every visible image model shows its recommended settings, whether each control is editable, and the bounds accepted by Studio. **Use recommended** restores the selected model's steps and guidance without replacing the prompt, dimensions or seed.

| Model | Recommended steps | Steps control | Guidance |
|---|---|---|---|
| FLUX 3 Klein | 16 | Editable, 1–80 | Not used; disabled |
| FLUX 3 Klein Base | 50 | Editable, 1–80 | Recommended 3.5; editable, 0–20 |
| Z-Image Turbo | 8 | Editable, 1–80 | Not used; disabled |
| Qwen Image 2.1 Full | 40 | Editable, 1–80 | Recommended 1; editable, 0–20 |
| Qwen Image 2.1 Turbo | 8 | Fixed at 8 | Not used; disabled |

These min/max values are application limits, not claims about the models' theoretical limits. Editable guidance uses increments of 0.5; the seed accepts −1 (random) through 4294967295. The native adapter uses no classifier-free guidance for the models marked **Not used**. FLUX saved drafts receive the recommended defaults once after this update, retaining prompt, dimensions and seed; subsequent custom settings persist after refresh.

Sampling references: [FLUX 3](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy), [Qwen Full](https://huggingface.co/Qwen/Qwen-Image-2.1), [Qwen Turbo](https://huggingface.co/Qwen/Qwen-Image-2.1-Turbo). Z-Image uses the existing ComfyUI adapter's eight-forward default; its [Diffusers example](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) uses nine scheduler steps to obtain eight transformer forwards.

## Upscaler

Drop or browse for PNG/JPEG/WebP/TIFF images, choose from the asset library, or send a result card directly to the Upscaler. The **Scale** dropdown selects 2× or 4× and shows the resulting dimensions. Comparisons, progress and selected results match the source image, enhancement model and scale together; choosing 4× no longer displays a 2× result. Scale is also shown in result history and download filenames. The original image remains intact.

| Model | Intended use | Configured output limit |
|---|---|---|
| RealESRGAN x4 Plus | Balanced, fast enhancement | 40 MP |
| UltraSharp V2 | Crisp edges, illustration and product imagery | 40 MP |
| Nomos8k DAT | Photographic texture detail | 40 MP |
| SeedVR2 3B INT8 | Diffusion restoration of natural details | 40 MP (tiled above 4.2 MP) |
| SeedVR2 7B INT8 | Larger diffusion restoration model | 40 MP (tiled above 4.2 MP) |

SeedVR runs locally through the existing native image runtime, independently of Ollama. Its controls include a restoration seed and LAB, wavelet, AdaIN, or no color correction. It may change fine textures. Outputs up to 4.2 MP are restored in one pass. Larger outputs are restored in overlapping 1536 px tiles (256 px blended overlap), each colour-matched to the enlarged source, so memory stays bounded and only the run time grows.

Enhancement uses the selected model rather than a UI-only resize. Spandrel models run on overlapping tiles with smaller-tile retries after GPU-memory errors. SeedVR uses its native one-step restoration workflow and tiled VAE processing. Alpha is resized separately and reattached to the output. At 2×, x4 Spandrel models produce each tile at their native scale and reduce it to the requested scale before tile assembly.

The before/after images share a viewport, zoom level, and aspect ratio. Drag the divider, or focus it and use the arrow keys. A separate 100–300% zoom slider allows inspection of fine detail. Enhanced results can be downloaded, opened as editable image layers, or sent for another enhancement.

## Video settings

Duration uses a preset dropdown with a custom duration option; the old five-second app limit has been removed. H3 allows requests up to 15 seconds at 24 fps, with optional first and last frames. LTX-2.5 allows requests up to 20 seconds at 24 or 25 fps and remains prompt-only. One-to-three-second choices are labelled short tests; the advertised H3 range starts at four seconds. Model switching clears incompatible reference frames, resets H3 to 24 fps and clamps durations to the new model's limit.

Both models offer **With audio** or **Silent video**. Silent output omits the soundtrack and skips audio decoding; the underlying joint audio/video model still runs. H3 has additional landscape and portrait resolution choices within its existing output limits. Sampling schedules remain fixed for the installed distilled models.

Requested duration is adjusted to the model's supported frame grid. New video records and preview details retain the actual frame count, frame rate, duration and audio choice. The new API fields and validation require a Studio restart; an older running service produces a restart notice instead of accepting incompatible settings. LTX still needs its two VAE files. Longer clips have not been GPU-benchmarked on this computer.

References: [MiniMax H3 model specifications](https://huggingface.co/MiniMaxAI/MiniMax-H3), [LTX-2.5 duration and frame rates](https://docs.ltx.io/models/ltx-2-5). Control previews: [duration settings](screenshots/video-duration-settings.jpg), [upscale scale dropdown](screenshots/upscale-scale-dropdown.jpg).

## Motion and processing

Image, video, and upscale processing display an animated 3D cube field with the actual job stage and progress. A persistent activity bar follows the running job across workspaces and provides open/cancel actions. Queued jobs wait for the studio's single GPU worker. Reduced-motion preferences disable the animation.

## Trash

Removing a result moves the job and associated output assets to Trash. An immediate Undo action and a persistent Trash workspace restore them. Removing a generated output from the asset library also removes its generation card. Original files are retained, so existing document references continue to render. Active jobs must stop before they can be moved to Trash.

**Empty Trash** permanently deletes everything in Trash after a confirmation, including the image and video files on disk. Any image still mentioned by a project, its undo history, an autosave, a campaign, or a job outside Trash is kept on disk and stays in Trash as a standalone image, so projects keep rendering. This cannot be undone.

## Large collections

Grids (results, library, Trash, recent projects) load small cached WebP previews (up to 640 px, about 25 KB) instead of the full PNG, created on first view in `AIStudioData/assets/thumbs`. Originals are unchanged and are still used for preview, editing, upscaling and download. Grids render 24 cards at a time and add more as you scroll. The backend list endpoints still return at most the 500 most recently updated records of each kind.

## Verification

- Backend suite: **33 passing tests**, including all upscale-model payloads, image/model separation, source limits, native routing, pinned downloads with distinct remote/local layouts, and Trash/restore behavior.
- Production TypeScript/Vite build passed.
- RealESRGAN: 1024×1024 → 2048×2048 in **26.554 s**, and → 4096×4096 in **28.900 s**, both with **1,100 MiB** child-reported peak allocated VRAM.
- Alpha check: 256×256 RGBA → 1024×1024 RGBA, alpha 128 preserved across the output.
- UltraSharp V2: 256×256 → 512×512 in **22.126 s**, **1,206 MiB** peak allocated VRAM.
- Nomos8k DAT: the same input/output sizes in **19.140 s**, **1,219 MiB** peak allocated VRAM.
- SeedVR2 3B: the same input/output sizes with LAB color preservation in **45.301 s**, **4,162 MiB** peak allocated VRAM. Pixels visually inspected.
- SeedVR2 7B: 256×256 → 512×512 with LAB color preservation in **54.998 s**, **8,883 MiB** peak allocated VRAM.
- FLUX.2 Klein 4B: real 512×512 teapot image, 4 steps, seed 42, **60.266 s**, **7,925 MiB** peak allocated VRAM. Compatible transformer downloaded with pinned revision and SHA-256; existing encoder and VAE reused.
- FLUX 3 Image Klein (step-distilled INT8): 1024×1024, 16 steps, seed 42, about **31 s** end to end (sampling 7 s), **6,525 MiB** peak allocated VRAM. A 512×512 run took 57 s including a cold start.
- FLUX 3 Image Klein Base (INT8): 1024×1024, 50 steps, guidance 3.5 with a negative prompt, about **76 s** end to end (sampling 41 s), **6,505 MiB** peak allocated VRAM.
- Browser checks: image-tool switching, library source selection, file-picker upload, real upscale submission, comparison divider, 180% inspection zoom, PNG download, Trash and Undo, result search/settings reuse, and video-frame transfer to Upscaler.

Measurements include cold process/model loading and describe individual runs on this machine. Larger images need separate performance measurements.

Screenshots: [cube animation](screenshots/generation-cubes.png), [image grid](screenshots/image-result-grid.png), [video grid](screenshots/video-result-grid.png), [upscaler model picker and before/after](screenshots/upscaler-models.png).

## Prompt expansion

The Image Generator's **Expand** button writes a detailed, editable caption with **Undo**. For FLUX 3, **Auto-expand short prompts** is on by default and expands prompts under 60 words before generation. Only the official FLUX 3 prompt upsampler is supported; Studio never connects to Ollama. Expansion preserves the requested canvas ratio through a `TARGET CANVAS: W:H` line.

The dedicated official provider uses [BFL's FLUX 3 Image Klein Prompt Upsampler](https://huggingface.co/black-forest-labs/flux-3-image-klein-pup), a Qwen3.5-9B finetune, in an isolated worker launched with the existing ComfyUI Python. Its `t2i` instructions come from the model's own pinned `system_prompts.json`. The catalog entry is **Official FLUX 3 Prompt Upsampler · 9B**. The public BF16 checkpoint is 18,819,722,392 bytes and is downloaded with a pinned revision and SHA-256 verification; it contains the same checkpoint bytes as the official BF16 ComfyUI variant. The catalog also installs eight pinned Hugging Face configuration, tokenizer and processor files. The compact official W4A8 and INT8 variants are in BFL's gated ComfyUI repository, which returned HTTP 401 without Hugging Face authentication during this setup; the public BF16 source avoids that access requirement.

`AICS_FLUX_PUP_ENGINE=auto` uses pre-existing W4A8 or INT8 weights through ComfyUI when available. With the public BF16 checkpoint, complete Hugging Face metadata and the isolated add-ons installed, it prefers **Transformers NF4**: weights are quantized to four bits while loading, with BF16 computation. `transformers` requires that engine; `comfy` selects the ComfyUI loader and its CPU-offload path for BF16. The source checkpoint is downloaded once; temporary hardlinks stage it for Transformers without duplicating the 18.8 GB file.

Both engines completed the same real square-canvas lighthouse prompt test:

| Engine | End-to-end time | Caption | Peak allocated VRAM |
|---|---|---|---|
| Transformers NF4 | **67.7 s** | 219 words / 1,311 characters | **7,819 MiB** |
| ComfyUI BF16 / CPU offload | 337.8 s | 247 words / 1,540 characters | 12,436 MiB |

Times include process startup and model loading, one sample per engine; they are not performance guarantees. NF4 was approximately five times faster in this test and is the default for the installed public checkpoint. The process exited and GPU memory returned to its desktop baseline after each test. Transformers currently uses reference PyTorch implementations for causal convolution and gated linear attention because their optional optimized kernels are not installed. Ollama's earlier 7–8 s measurement uses a different general chat model, so it does not establish equal caption quality.

After Studio was restarted, the live expansion API also completed successfully with the official NF4 engine in **61.7 s**, returning the same 219-word caption and recording model validation. The interface displays **Official FLUX 3 · 4-bit NF4**. The existing public tunnel remains available.

The optional worker add-ons are **bitsandbytes 0.50.2** and **Accelerate 1.15.0**, installed only under `AIStudioData/runtimes/flux-pup-python`. Their official wheel hashes are pinned in `backend/requirements-prompt.txt`. The worker puts this directory first on its package search path and obtains Torch/Transformers from ComfyUI. CPU-only import checks confirmed both packages, Transformers' Accelerate availability check and all required dependency versions. To reproduce the add-on setup from the project root:

```powershell
& 'D:\ComfyUI\venv\Scripts\python.exe' -m pip install --no-deps --only-binary=:all: --target AIStudioData/runtimes/flux-pup-python -r backend/requirements-prompt.txt
```

If the official model files or runtime are missing, expansion is unavailable with a setup message. Turn off Auto-expand to generate with your original prompt, or complete the official model setup. Studio never substitutes an Ollama model, including after an inference error. The obsolete `AICS_PROMPT_PROVIDER`, `AICS_PROMPT_MODEL` and `AICS_OLLAMA_URL` settings have no effect. The API accepts only `flux3` as an expected provider. The interface checks the backend's `official_only` status marker and requests a Studio restart while an older service is still running.

## Prompt runtime compatibility review

Reviewed 3 November 2026 for native Windows, Python 3.12 and this RTX 5060 Ti 16 GB (compute capability 12.0, driver 617.42). Both existing PyTorch builds include `sm_120` and detect CUDA: myGpt uses **Torch 2.8.0+cu128 / Transformers 4.56.2**; ComfyUI uses **Torch 2.14.1+cu130 / Transformers 5.21.1**. The ComfyUI environment contains Qwen3.5 support; the older myGpt Transformers installation does not. The Transformers NF4 worker and isolated add-ons passed real GPU validation above. llama.cpp, ExLlamaV3, SGLang and TensorRT-LLM remain research-only alternatives without local installation or benchmarks. No WSL distributions were registered at inspection time.

| Runtime | Windows and Blackwell assessment | Integration status and remaining work |
|---|---|---|
| llama.cpp | Native Windows and CUDA supported. Current CUDA build configuration includes `sm120a` with CUDA 12.8 or later. | Convert the PUP finetune to GGUF and preserve its tokenizer, chat template and stopping rules. The supported Qwen3.5 architecture does not make a stock Qwen3.5 checkpoint equivalent to BFL's finetune. A separate executable avoids changing Studio's Python packages. [Build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md), [CUDA targets](https://github.com/ggml-org/llama.cpp/blob/master/ggml/src/ggml-cuda/CMakeLists.txt), [project/model support](https://github.com/ggml-org/llama.cpp). |
| ExLlamaV3 | Native Windows and Qwen3.5 supported. Release 1.6.6 includes a Python 3.12 / Torch 2.8.0 / CUDA 12.8 Windows wheel matching myGpt's existing ABI; a Torch upgrade is not inherently required. | Use an isolated environment for additional dependencies, including `triton-windows`; obtain or create PUP EXL3 weights and validate generation. A matching wheel is evidence of platform compatibility, not a measured PUP result. [Supported models and installation](https://github.com/turboderp-org/exllamav3), [release assets](https://github.com/turboderp-org/exllamav3/releases/tag/v1.6.6), [Windows dependencies](https://github.com/turboderp-org/exllamav3/blob/master/pyproject.toml). |
| Hugging Face Transformers | Implemented with ComfyUI's Transformers 5.21.1 / Torch 2.14.1+cu130 and project-owned bitsandbytes 0.50.2 / Accelerate 1.15.0. Official bitsandbytes builds include Windows CUDA 13.x / `sm120`. | **Tested:** NF4 loading with BF16 computation completed in 67.7 s with 7,819 MiB peak allocated VRAM. It fits entirely on the GPU; CPU/disk model placement is rejected. [Qwen3.5 support](https://huggingface.co/docs/transformers/main/en/model_doc/qwen3_5), [bitsandbytes 0.50.2 platform support](https://github.com/bitsandbytes-foundation/bitsandbytes/blob/0.50.2/docs/source/installation.mdx), [official Accelerate release](https://pypi.org/project/accelerate/1.15.0/). |
| SGLang | Official installation targets Linux; a separate Linux/WSL2 environment is the practical Windows route. Current instructions require Python 3.11 or later and CUDA 13. | Qwen3.5-9B is documented, but PUP, its quantization format and the consumer `sm120` kernel path need validation. B200/SM100 recipes do not establish RTX 5060 Ti compatibility. Adds a separate serving environment. [Installation](https://docs.sglang.io/docs/get-started/install), [Qwen3.5 cookbook](https://github.com/sgl-project/sglang/blob/main/docs/cookbook/autoregressive/Qwen/Qwen3.5.mdx). |
| TensorRT-LLM | The current support matrix requires Linux; Linux/WSL2 is the route to evaluate, rather than a drop-in native Windows package. Upstream lists Qwen3.5. | Verify the exact release, PUP architecture, quantization and `sm120` kernel combination before choosing it. General Blackwell support does not establish this model on this consumer GPU. Requires a separate deployment; no local speed or compatibility result has been measured. [OS/hardware matrix](https://nvidia.github.io/TensorRT-LLM/reference/support-matrix.html), [upstream model matrix](https://github.com/NVIDIA/TensorRT-LLM/blob/main/docs/source/models/supported-models.md). |

The installed default for the public BF16 checkpoint is **Transformers NF4**, the faster of the two tested engines above. The native ComfyUI worker remains available for existing W4A8/INT8 checkpoints and BF16 offload. llama.cpp and ExLlamaV3 remain plausible later comparison targets; neither has been benchmarked here with the PUP finetune. SGLang and TensorRT-LLM would add a separate Linux/WSL deployment.

## Local dependencies

Prompt expansion and the GPU job worker share exclusive access to the GPU. Expansion waits for active inference to finish, unloads any resident SDXL pipeline, and releases its model after the caption is written; another studio GPU job waits until expansion finishes. Downloads can continue independently.

Background removal (BiRefNet HR and Matting) runs in this checkout's own `.venv` (`timm`, `kornia`, `einops` added) with weights in `AIStudioData/models/birefnet`. UltraSharp V2 and Nomos8k weights live in `AIStudioData/models/native/upscale_models`. Nothing is read from `D:\Studio` any more. Native generation, upscaling and the official prompt upsampler use the runtime in `D:\ComfyUI`. Official upsampler files are owned by myGpt under `AIStudioData/models/native`. Studio has no Ollama integration. Ollama and its shared `qwen3:8b`, `gemma3:12b` and `nomic-embed-text` models belong to the separate AgeOfAI setup and must be retained for that project.

The dependency audit on 3 November 2026 found no active myGpt references, package links or model junctions into `D:\Studio` or the lluna projects. The BiRefNet and upscaler copies are ordinary local files, rather than links back to the previous installation.

## Z-Image Turbo

Alibaba Tongyi's 6B photoreal model, reusing `z_image_turbo_bf16`, `qwen_3_4b` (text encoder) and `ae.safetensors` (VAE) from `D:\ComfyUI\models`. Official template settings: AuraFlow shift 3, `res_multistep` / simple, 8 steps, guidance 1. Measured 1024×1024: 96 s cold start (20 s sampling), 49 s warm, **12,368 MiB** peak allocated VRAM. Renders short text in images reliably.

## LTX-2.5 video

Lightricks' 22B text-to-video model with sound, following the official two-pass template: 8 steps at half resolution, 2× latent upscale, 3 refining steps, tiled decode, 24 fps (8k + 1 frames). Reuses the local INT8 transformer, Gemma 4 12B encoder and latent upscaler. The video and audio VAEs must be added from the gated `Lightricks/LTX-2.5` repository into `AIStudioData/models/native/vae`. Sizes are multiples of 64 up to 1280 × 704. Prompt-only for now; H3 remains the first-frame option. Prompt enhancement (Gemma 4 E2B) is not used. Not yet measured on this computer.

## FLUX 3 Image Klein

Two image models use the existing local files in `D:\ComfyUI\models` without copying them: `flux3_image_klein_sd_int8_convrot` (fast, step-distilled; same size as BFL's `flux3-image-klein-int8-convrot`) and `flux3-image-klein-base-int8-convrot`, with the `qwen3vl_4b_fp8_scaled` text encoder and `flux2-vae`. Settings follow the official ComfyUI templates: euler / simple, 16 steps with fixed guidance for the fast model; 50 steps, guidance 3.5 and negative prompts for Base. The dedicated 9B prompt upsampler has a separate integration and public download source, described above. The image checkpoint repository remains gated, so the studio cannot download missing image-model files from it without access. Licence: FLUX Kommunity License (free commercial use below USD 5M annual revenue).

Native references: [FLUX.2 Klein workflow](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_flux2_klein_text_to_image.json), [SeedVR2 image workflow](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/utility_seedvr2_3b_int8_upscale_image.json).
