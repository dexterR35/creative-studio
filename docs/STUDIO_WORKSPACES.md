# Creative workspaces

Updated 3 November 2026. The studio is general-purpose; its branding, default prompts, and built-in style suggestions are no longer tied to a single industry. Existing user projects, presets, and artwork remain unchanged.

## Shared ComfyUI inference — 29 November 2026

All AI image generation, editing, upscaling, H3/LTX video, background removal and prompt expansion now submit native workflows to the existing ComfyUI engine on **8188**, alongside the camera, motion and scene workspaces. The previous inference subprocesses and their launch paths are removed. Studio retains its UI, assets, projects, history, progress and targeted cancellation; ComfyUI owns GPU inference, memory management and scheduling with other interfaces. The existing vendored BiRefNet model is used by `ComfyUI-Creative-Studio` inside the server, which also registers Studio's model folders without copying weights.

Activated after rendering finished on 29 November 2026. Dependencies are installed, the production build passes, and Studio and the single ComfyUI server are running. Current readiness comes from the server node registry and visible models; historical worker measurements do not validate this runtime.

## Home and Analytics

**Video Generator** offers FastH3 V2 for video and optional audio from text or a start image. Wan 2.2 5B produces silent video from the same input types and is available under **Models → Installed & downloads**. Motion Studio hosts the driving-video and music-based Wan workflows.

### LTX-2.5 Uncensored Turbo v1.1

Video Generator includes the requested [FP8 variant](https://huggingface.co/frtertaer/LTX-2.5-uncensored-v1.1-FP8). Four exact files are pinned to revision `66cfb26ed3639ccf9fb1360b37a523ed4f9c5c54` with byte sizes and SHA-256 checks: FP8 scaled transformer, INT8 encoder, video VAE and audio VAE (36,468,259,016 bytes total). Downloads reuse the existing model directories and resume partial files. The adapters are merged into the transformer; no additional LoRAs are applied.

The workflow uses native ComfyUI nodes for text or a start image, Euler/simple sampling, 4–16 steps (8 minimum with a start image), guidance 1–4, optional negative prompt, 24/25 fps and optional generated sound. Prompts can use `[VISUAL]`, `[SPEECH]` and `[SOUNDS]`. It samples once at output size, independently of the stock LTX two-stage schedule. End-frame, reference-video and audio-input modes are not exposed for this variant. Dimensions align to the VAE grid; the landscape preset is 1280 × 704.

Studio opens on **Home**. The welcome screen contains search across existing projects, images and tools, shortcuts to the real Studio workspaces, project creation/import, recent creations with a read-only preview, and creative starting points. **Ctrl K** focuses search. A search can also be transferred into the image generator as a prompt; doing so does not submit a generation.

**Analytics** is a separate page linked at the bottom of navigation. It shows creation counts, recorded processing time, success rate, activity by day, model usage, live system GPU information and current workspace totals. Period choices are seven days, thirty days and available job history. Counts come from the current saved history and therefore reflect removed jobs. GPU measurements describe the system GPU shared by all applications. Dates use Europe/Bucharest. Home contains no statistics or GPU widgets.

## Workspace navigation and controls

**Camera Angles**, **Motion Studio**, and **Scene Studio** open directly from the sidebar. Scene composition is in Scene Studio. **Remove background** in the sidebar opens a source image in Image Editor for BiRefNet subject isolation. The MoGe 2 and Depth Anything 3 configurations are planning entries. Motion includes SCAIL-2 replacement, Wan 2.2 Animate, Wan Animate 2 and Wan-Dancer. The Character swap and Motion transfer entries open these connected tools. **Models → Camera, motion & scene** reads their installed-file status from ComfyUI.

The tool workspaces use the same controls pane and preview area. In Camera Angles, **Move camera** selects the render angle. **Orbit preview**, the axis views, and preview zoom adjust how you inspect the rig. Entering a shot position in X, Y, and Z snaps to the closest of the 96 supported render poses.

These workspaces host the existing extension controllers in same-origin documents with Creative Studio's shared palette, controls and outer navigation. The extension's templates, scripts, Three.js and inference graphs remain a single source under `ComfyUI/custom_nodes/ComfyUI-Camera-Studio`; weights and controllers are not copied. The bridge is `backend/app/workbenches.py`; the React host is `frontend/src/ComfyStudios.tsx`. `AICS_COMFY_PORTABLE_DIR` can select another portable installation. **Start Studio.cmd** starts only Creative Studio and opens its browser. Camera, motion, swapping and scene tools connect to the same existing ComfyUI engine on port 8188; Creative Studio does not start or restart ComfyUI or launch a separate scene service. The separate camera, motion and scene batch files and their PowerShell launcher scripts have been removed.

Opened workspaces stay mounted when navigating, preserving connected chunks and shot lists. The library can supply source images; camera and scene PNG results offer **Save to Library**. Workspace project JSON preserves settings and media references; opening an imported project clears its active render so it cannot submit work automatically. Original Scene Studio project JSON is also accepted. Keep the existing ComfyUI input/output assets with these projects. Videos remain in the motion gallery and ComfyUI output directory. Cancelling through the bridge requires a prompt recorded as submitted by Creative Studio.

The production browser check covers the integrated Scene and Motion workspaces and the new LTX model controls. Standalone page chrome stays hidden but retains controller IDs; stripping those IDs broke initialization and was corrected.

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

SeedVR runs through the shared ComfyUI queue. Its controls include a restoration seed and LAB, wavelet, AdaIN, or no color correction. It may change fine textures. Outputs up to 4.2 MP are restored in one pass. Larger outputs are restored in overlapping 1536 px tiles (256 px blended overlap), each colour-matched to the enlarged source, so memory stays bounded and only the run time grows.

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

The dedicated provider uses BFL's FLUX 3 Image Klein Prompt Upsampler through the existing ComfyUI server's `CLIPLoader`, `TextGenerateV2` and `SaveText` nodes. It reads the pinned `t2i` instructions from `system_prompts.json`, prefers an available W4A8 or INT8 checkpoint, and otherwise uses BF16 with ComfyUI memory management. Studio does not launch a Transformers, bitsandbytes or other model subprocess. Missing model files or nodes make expansion unavailable; there is no alternate-provider fallback.

## Local dependencies

Studio's backend uses HTTP/WebSocket clients and CPU image/file processing. ComfyUI owns Torch, CUDA, model loading and inference. Its `ComfyUI-Creative-Studio` extension needs the existing vendored BiRefNet architecture and the dependency listed in that extension's `requirements.txt`. BiRefNet HR/Matting weights stay in `AIStudioData/models/birefnet`; shared generation and upscaler weights remain in the existing model folders.

The former native and Transformers workers, GPU dependency bundle and prompt-worker add-on requirements have been removed. Previously downloaded weights and optional packages are left on disk. The previous prompt benchmarks do not validate this migration. Ollama and any unrelated applications remain outside this Studio runtime.
