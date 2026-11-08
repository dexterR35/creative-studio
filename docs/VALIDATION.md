# Validation record

## Local startup and live job console — 3 November 2026

- **199 backend tests passed**. Focused console/provider tests passed after the final formatter update. Python compilation and PowerShell syntax checks passed. No additional Python packages, inference frameworks or model weights were installed.
- `Start Studio.cmd` now starts or attaches to the service and displays an event-stream CLI. `Monitor Studio.cmd` attaches independently; closing the monitor does not stop the service or its jobs. The launcher verifies an existing server's data folder, serializes startup with a file lock, checks occupied ports, and starts new loopback-only servers without an attached console. Server logs go to the existing data/logs folder. Restart attaches the console after restoring the caller's environment; tunnel startup opens a separate visible monitor because the user requested it.
- Accepted requests receive a signed, HttpOnly browser-session identifier. New generation/edit/video/upscale/install jobs and prompt-expansion events persist local/tunnel channel, browser ID and validated client IP. Tests cover stable IDs, rejected forged cookies, concurrent request/thread context isolation, persistence and blocked client-supplied attribution. These are browser sessions under the shared login, not named accounts; older jobs remain explicitly unattributed.
- The localhost-only console API reads the complete saved history for counters, reports the actual worker queue/reserved slot and GPU-lock waiters, running model/stage, settings, start/end/processing/wait times, recent outcomes and measured token totals. Tunnel access to the API is denied; submitter metadata is stripped from remote HTTP and WebSocket job responses. Prompt-expansion events now retain the actual input/output token counts reported by the Transformers worker; legacy output-token reports are retained, and unavailable counts are never inferred from words or diffusion steps.
- The CLI sanitizes terminal control characters, reports all queued entries, logs live lifecycle/progress changes and final success/failure/cancellation, supports one-shot/JSON output, and reconnects after service interruption. Queue numbering excludes the currently running slot. Tests include more than 1,200 saved records, zero/unknown token distinctions, time formatting in Bucharest, URL restrictions, safe reuse/cold-launch orchestration and error rendering.
- A separate temporary HTTP server with synthetic records and an idle worker received real generation requests, assigned stable local browser IDs, and exposed the console API to the actual CLI process. One-shot output showed two queued jobs, a running model, a token-reporting prompt result and a failed job. The first smoke assertion exposed missing queued-job detail in one-shot output; queued detail was added and the test rerun successfully. See [synthetic output](console-preview.txt). No GPU inference or production jobs were started or stopped.
- Restart preflight additionally checks the full-history active count so separately recorded prompt expansion also prevents interruption. The current service and tunnel were left untouched. The user must load the updated backend at the next safe Studio restart for source attribution, token telemetry and the console API.

## Complete Analytics tables with pagination — 3 November 2026

- **185 backend tests passed**, Python compilation and the production frontend build passed. Removed the 30-configuration, 50-activity and 10-download display caps. Server-side pagination now applies independently to models, configurations, activity and downloads. Each defaults to 20 rows, with 50/100 choices and first/previous/next/last/direct-page controls. All history is the default period; there is no total-record cap of 1,000.
- Totals, timing statistics, configuration group counts and seed metrics are calculated from every matching saved record before slicing table pages. Sorting uses deterministic tie breakers; empty/final/out-of-range pages return correct metadata. Model/period filters reset pages. Remote reports omit download rows and their pagination counts.
- New tests enumerate all 1,007 jobs across 51 pages without duplicates or omissions, verify more than 2,000 records and distinct configurations, independent sizes/pages, unchanged totals, partial and empty pages, and invalid query bounds. A separate SQLite database with 1,001 jobs was disposed and reopened, then queried through the real API; every job and recorded seed remained available. The ordinary list endpoint's 500-row limit does not limit Analytics or database storage.
- Browser checks used synthetic records in a temporary workspace. Each table initially showed up to 20 rows; configuration page 2 showed 21–40 of 1,007, activity page 51 showed 1,001–1,007, a 100-row selection reset to page 1, a direct jump reached the last filtered page, and filter changes reset independent pages while preserving full totals. Desktop/mobile checks passed without root or pagination overflow. User-triggered page changes scroll to the relevant table; background polling does not scroll the page. Console checks were clean.
- Screenshots: [20-row table with pagination, test data](screenshots/studio-analytics-pagination.png), [mobile final page](screenshots/studio-analytics-pagination-mobile.png). Old running backends retain totals and show a restart notice instead of pretending their truncated rows are a complete paginated dataset. No production jobs or stored user data were modified.

## Full-width creation rows — 3 November 2026

- Row cards stretch to the full results container width. This fixes inherited start alignment shrinking short-prompt cards to their content width. Tile layout is unchanged.
- Frontend build passed. Browser checks on real saved results measured matching 1,256px row/card widths at 1920×1080, including short and long prompts. At 390×844, cards matched the 263px container and the page had no horizontal overflow. No jobs were submitted. [Screenshot](screenshots/studio-full-width-cards.png).

## Reference library and expanded analytics — 3 November 2026

- Production frontend build, **180 backend tests**, Python compilation and dependency checks passed. New analytics tests cover 650-job histories, missing timings, medians/P95, cancelled/active denominators, model/period filters, Bucharest winter/summer midnight boundaries, seed identity by model, separate prompt events, interrupted-event recovery, partial/resumed downloads, and tunnel privacy. The existing third-party Starlette/AnyIO warning remains.
- Reference inputs use an icon-only **+** button and a searchable image-library dialog. The dropdown and its options are removed. The dialog and library thumbnails unmount when closed; only selected references remain in the input. Browser checks verified zero library nodes/images before opening, search and selection, Escape with focus restoration, the four-reference limit and removal, and a video start-frame choice.
- Analytics reads all saved jobs rather than the list endpoint's 500-record limit, plus new prompt-expansion events. Reports provide per-model completions/failures and timing statistics, queue waits, submitted image configurations, repeated seeds, error categories, local download traffic/reuse, recent settings, and full asset/project counts. Trash and CPU diagnostics are excluded. No prompt text or filesystem paths enter report responses. New prompt events retain word counts and timings without prompt text.
- Installer tracking preserves its legacy completed-file byte field and additionally measures actual received network bytes, including interrupted attempts. Resumed bytes already on disk are excluded from traffic. Older downloads without this measurement are explicitly marked unmeasured. Timing totals use completed jobs; success rates exclude cancellations and active work. Measurements describe use/speed and do not score image quality.
- UI testing used synthetic records in a separate temporary workspace. All-history/model filters, FLUX Base 50/3.5, fast-model unused guidance, recorded seed details, browser console, and 390×844 / desktop layouts passed. Root width stayed within the mobile viewport; tables scroll inside their cards. The library dialog fit with 16px side margins. Remote Analytics hid downloads, GPU statistics and system controls; authenticated API tests verify the corresponding private data is omitted server-side too.
- Screenshots: [image library](screenshots/studio-reference-library.png), [expanded analytics with test data](screenshots/studio-analytics-expanded.png), [mobile analytics](screenshots/studio-analytics-mobile.png). No production jobs, model weights, tunnel processes or user projects were changed. UI updates load on refresh. A final read-only production check found the new analytics endpoint already responding with full-history, configuration and download data, and model responses without local paths. The latest workspace-count and interrupted-event refinements still require the next Studio restart. Old backends receive a restart notice. Added pinned timezone data to Studio's own environment for Bucharest date grouping.

## Tunnel privacy and simpler model files — 3 November 2026

- **166 backend tests passed**, including signed-in tunnel HTTP and WebSocket checks. The production frontend build passed. The user selected remote generation/editing with model downloads, PC details and system controls restricted to localhost; the user will restart later.
- Model summaries now return only component filenames, sizes and readiness. Absolute paths, repositories, revisions and SHA values are excluded from model responses. The interface no longer renders full paths, path tooltips or the revision/SHA caption in either local or remote views. Download verification still uses the original pinned revisions and hashes internally.
- Authenticated tunnel sessions receive 403 for model installation/unloading, system GPU/storage information, permanent Trash emptying, API documentation, and installation-job access/cancellation. Install/unload jobs are omitted from remote history; local paths in error/status messages and machine metadata are removed from remote JSON and WebSocket messages. Uploading references and submitting generation remain allowed. Local administration was checked separately.
- Browser verification used an isolated local server and a non-loopback hostname to exercise the remote interface. Both model views showed `RealESRGAN_x4plus.safetensors` without path or verification captions. Remote model downloads, GPU/VRAM information and System & models controls were absent; Analytics hid System GPU. Browser console checks were clean. This was a simulated remote-interface check; the access rules themselves were tested through authenticated tunnel headers/cookies in the backend tests.
- Screenshots: [local filenames](screenshots/studio-model-files-clean.png), [remote model view](screenshots/studio-tunnel-models.png). Production jobs and the tunnel process were left running. Interface cleanup loads on refresh; server-side restrictions and the reference/fill backend require the user's later `Restart Studio.cmd` run.

## Uploaded references and generative-fill choices — 3 November 2026

- **155 backend tests passed**; TypeScript/Vite production build and Python compilation passed. New tests cover reference limits and asset validation, distinct and wrapping seeds, mask requirements, cancelled partial batches when the queue fills, actual Qwen/FLUX conditioning arguments, transparency handling, and zero alpha outside the selected region after feathering.
- Browser checks used a separate temporary data directory and localhost test server. Inference was synthetic: these checks verify interface, HTTP requests, storage and layer behavior, not GPU image quality. Production projects, model weights and jobs were untouched.
- Uploaded two external PNGs through the image generator, checked their thumbnails and automatic 768×512 reference sizing, then submitted the reference IDs and unexpanded edit instructions. Uploaded start/end frames independently for H3 and verified Generate was enabled once both uploads finished. Duration remained selectable.
- Drew a rectangular selection, uploaded an additional editing reference, selected FLUX 3, and generated three choices. Choosing another result kept exactly one result layer above the original. Removing the result, Undo/Redo, choosing after Undo and the selected-choice indicator were verified; an Undo synchronization issue found during testing was fixed. Cancel all cancelled all three jobs. Browser console checks found no warnings or errors.
- New batches appear at the top of AI Tools. Failures show the job error, unavailable engines disable generation, and the old production backend is guarded by capability checks until the user runs `Restart Studio.cmd`.
- Native GPU inference with the new reference wiring remains unverified. The adapters use the installed Qwen Image 2.1 and FLUX 3 reference-conditioning nodes, not a dedicated inpainting checkpoint. Selection compositing constrains the applied result; generated content and boundary quality still depend on the model and prompt.
- Screenshots: [uploaded image references](screenshots/studio-image-references.png), [uploaded video frames](screenshots/studio-video-upload.png), [three masked choices](screenshots/studio-fill-variations.png).

## Studio layout, Home and Analytics — 3 November 2026

- Production TypeScript/Vite build passed. The changes use existing React, icon and browser libraries; no serving engines, model files or GPU-generation settings were changed.
- Real-browser checks covered expanded/collapsed navigation and reload persistence; model search, family/readiness filters, selection, Escape and focus return; FLUX Base's 50/3.5 values and retained bounds; row/grid switching; the tool catalog and navigation into Video/Upscale; H3 reference frames and custom-duration validation; LTX's 20-second maximum and 24/25 FPS; and upscale 2×/4× selection. Generate remained visible at the bottom of desktop controls. No GPU jobs were submitted.
- Home is the initial page. Search found existing build-gothic assets and opened/closed their preview; Ctrl K focused search, the tool directory opened/closed, and the new-project dialog opened/closed without creating a project. Analytics is separate from Home, with real history and GPU data; its 7/30-day filters, per-model labels and history-derived counts were checked. Home has no statistics or GPU widgets.
- Layouts were checked at 390×844, 1280×720 and 1920×1080. A narrow-screen intrinsic-width issue was fixed. Model panels remained inside the viewport, no root horizontal overflow remained, and the browser reported no console errors. Temporary viewport overrides were reset and Studio was left on Home with expanded navigation.
- Screenshots are linked in the [workspace documentation](STUDIO_WORKSPACES.md#home-and-analytics). The interface is served by the existing backend immediately after refresh; this does not activate the separate pending backend change for official-only prompt expansion.

## Image settings recommendations and limits — 3 November 2026

- Production frontend build and **33 existing model tests** passed. No backend inference logic was changed.
- Real-browser checks covered all five visible image models: Klein 16 steps, Base 50/3.5, Z-Image 8, Qwen Full 40/1 and Qwen Turbo's fixed 8. Unsupported guidance is explicitly disabled as **Not used**. Numeric limits match the API: editable steps 1–80, guidance 0–20 and seed −1–4294967295.
- Base guidance 3.5 passes browser form validation. Custom 35/4.5 settings survived refresh, out-of-range 81/20.5 settings failed validation, and **Use recommended** restored 50/3.5. Model changes preserved the prompt, canvas and seed. No GPU jobs were submitted. Screenshot: [recommended image settings](screenshots/image-recommended-settings.png).
- These frontend changes activate on page refresh. The separate official-only prompt provider change still requires the Studio restart described below.

## Official-only prompt expansion — 3 November 2026

- **143 backend tests passed** and the production frontend build passed. Removed the Ollama client, provider selection, generic-model instructions and fallback UI from Studio. Missing official files/runtime and inference failures never substitute another model; obsolete provider settings cannot restore the integration, and API requests specifying Ollama are rejected.
- Provider tests forbid HTTP GET/POST calls and cover both ready and unavailable official engines. API tests cover official captions and canvas dimensions, unavailable setup messages, rejected providers and GPU locking. No additional GPU generations were needed for this provider removal.
- The new code detects the installed official Transformers/NF4 upsampler as ready. The browser displays the expected restart notice and disables expansion against the old live service. Activation requires the user to run `Restart Studio.cmd`; the helper's read-only preflight passed with no active jobs and one tunnel process retained.
- Ollama remains installed for AgeOfAI. Its `qwen3:8b`, `gemma3:12b` and `nomic-embed-text:latest` models were verified present. Studio's source has no remaining Ollama integration.

## Official FLUX 3 prompt upsampler — 3 November 2026

- **141 backend tests passed** and the production frontend build passed. New coverage includes verified public model installation, runtime/engine selection, provider changes, explicit fallback labels, malformed/oversized output, GPU exclusion and timeout/process-tree cleanup, native worker orchestration, NF4 staging and presence penalties. A timestamp tie in the large-history test fixture was made deterministic.
- Installed the public BFL Qwen3.5-9B PUP checkpoint and its instructions/tokenizer resources from immutable revisions, all SHA-256 verified. bitsandbytes 0.50.2 and Accelerate 1.15.0 are isolated under the project data folder; the Studio and ComfyUI package environments were not upgraded.
- Real direct-worker tests completed while Studio had no active jobs. Prompt: `a lighthouse on a cliff during a storm`, target canvas 1:1. ComfyUI BF16/CPU offload: **337.8 s, 247 words, 12,436 MiB peak allocated VRAM**. Transformers NF4: **67.7 s, 219 words, 7,819 MiB peak allocated VRAM**. Both captions fit the 4,000-character prompt limit. GPU memory returned to the desktop baseline after the workers exited.
- Transformers NF4 is preferred for the installed public checkpoint; official W4A8/INT8 files, if already present, use ComfyUI. General Ollama expansion remains explicitly labelled as a fallback. Official inference errors stop generation instead of silently changing providers.
- Seventeen focused ImageStudio flows and a legacy-service recovery check passed, covering provider labels, unavailable/loading states, readiness polling, provider mismatch, preservation of edits and Undo, and explicit disabling of Auto-expand. Model filtering/install UI and schema validation passed.
- The separate serving engines were researched from primary documentation. llama.cpp and ExLlamaV3 are Windows-compatible alternatives requiring converted PUP weights and separate testing. SGLang and TensorRT-LLM require a Linux/WSL deployment in this setup. See the [runtime comparison and setup](STUDIO_WORKSPACES.md#prompt-runtime-compatibility-review).
- After the user restarted Studio, the live provider reported `flux3` / `transformers` / `NF4 / BF16 compute`; the interface displayed **Official FLUX 3 · 4-bit NF4** with Expand enabled. A real `/prompts/expand` request completed in **61.7 s**, returning 219 words with 7,819 MiB peak allocated VRAM and recording the model validation. The original public tunnel sign-in page still returned HTTP 200. Legacy responses remain guarded by the restart notice.
- A PowerShell collection-wrapping issue was also corrected in the manual restart helper: active-job checks now enumerate individual API job records. A synthetic running/completed pair reproduced the old missed-active-job behavior and verified the corrected filter.

## Upscale and video controls — 3 November 2026

- **80 backend tests passed** and the production frontend build passed.
- Upscale checks covered factor-specific comparisons/progress, source and model changes, history selection, submitted scale and existing output size limits. The browser showed 2×/4× choices with computed dimensions and no console errors.
- Fifteen video UI scenarios passed, including model-specific durations, custom boundaries, first/last frames, audio selection, frame-rate resets, duplicate submission protection, and old/offline service recovery.
- Native-worker tests executed the actual H3 and LTX orchestration against fake inference nodes. They verify reference images, soundtrack omission, frame counts, consistent FPS across conditioning/audio/export, legacy defaults, API reference checks and stored output metadata. No new GPU generations were run.
- The existing live backend still needs a restart to load the new video schema. The video UI detects this and blocks incompatible submissions with a clear restart notice. LTX rendering remains unverified because its two VAE files are missing.

## Maintenance audit — 3 November 2026

- **64 backend tests passed**, including regressions for resumed-download storage accounting, Undo/Redo recovery snapshots, maintenance beyond 500 records, and mutual exclusion between prompt expansion and the GPU worker. Concurrency tests use blocking fake models rather than real GPU inference.
- TypeScript/Vite production build passed; the frontend dependency audit reported zero known vulnerabilities; Python dependency consistency passed.
- Seven focused frontend event-flow scenarios passed: prompt/model/canvas changes during expansion preserve the latest draft, other generation settings survive, busy and duplicate requests are suppressed, and leaving the page prevents late generation. The generator also loaded in the browser with no console errors and working Expand availability.
- Read-only live-data checks passed: SQLite quick check, all 149 JSON records, all 71 image assets and 3 video files, asset references, 9 recovery snapshots, and both saved project archives. Personal projects were not changed by these checks.
- No active myGpt dependency or model link points into lluna's `D:\Studio`. That folder still contains lluna projects, media, exports and its database; independence from myGpt does not mean those files are disposable. See [local dependencies](STUDIO_WORKSPACES.md#local-dependencies).
- LTX-2.5 still lacks its video and audio VAE files, totaling 1,837,089,886 bytes. Other catalog models have their expected components. Ollama prompt expansion remains an optional external service alongside the native runtime in `D:\ComfyUI`.

The older results below record earlier implementation stages.

**Later editor expansion:** the Photoshop-style editor, editable BiRefNet cutouts, mask painting/refinement, artboards, adjustments and Qwen composited fill were added. The suite had **21 passing checks** at that stage. See [EDITOR.md](EDITOR.md) for browser and real-model validation details.

**Later model integration:** Qwen-Image 2.1 Turbo and MiniMax H3 were subsequently integrated and validated. The expanded suite had **17 passing tests** at that stage. See [MODEL_INTEGRATION.md](MODEL_INTEGRATION.md) for model downloads, native runtime dependencies, exact smoke-test measurements and remaining limitations. The original SDXL/editor validation record below is retained for context.

Validated locally on 2 November 2026, on NVIDIA GeForce RTX 5060 Ti 16 GB, Python 3.12, PyTorch 2.8.0+cu128, Diffusers 0.35.1 and Transformers 4.56.2.

## Automated checks

- Backend: **10 tests passed**. These cover project ZIP round-trips with sources/masks, editable text and opacity/blend preservation, undo/redo branching, persistence across database reopening, deterministic CPU diagnostics, failed-job recovery, queued cancellation, input validation, local origin/host checks, safe archive import, image export formats/alpha, non-destructive resize and campaign document references.
- Frontend: TypeScript and Vite production build passed.
- Frontend dependency audit: zero known vulnerabilities at verification time.
- Python dependency consistency check passed.

The backend test run emits a third-party Starlette/AnyIO deprecation warning; it does not affect test results. Tests use an isolated temporary data directory and do not load the production model or modify personal projects.

## Real GPU checks

SDXL snapshot: `stabilityai/stable-diffusion-xl-base-1.0`, revision `462165984030d82259a11f4367a4eed129e94a7b`.

| Check | Observed result |
|---|---|
| CUDA tensor allocation and reduction | Passed on RTX 5060 Ti |
| SDXL, 1024×1024, 25 steps, guidance 7, seed 42 | Completed and stored an asset plus job parameters |
| First measured generation | 40.656 s total processing, 7.045 s model load, 5,334 MB peak allocated VRAM |
| Warm repeat after image editing | 16.302 s processing, no model reload, 5,504 MB peak allocated VRAM |
| Same-settings pixel comparison | Identical pixels on this environment |
| Initial SDXL-base inpaint smoke test | Completed; alpha 0 outside the selection, alpha 255 at its center |

These are individual measurements, not performance guarantees. Dedicated inpainting models, complex masks, prolonged GPU stress, out-of-memory recovery and model-family switching have not been validated.

## Browser checks

- Opened the local generator in the Codex browser and reviewed the Magnific-inspired layout.
- Opened a real generated image in the editor, creating a persisted document.
- Added and edited a text layer; exercised undo and redo.
- Downloaded a native editable project and an exported PNG from the UI.
- Inspected the PNG to verify image/text composition and native dimensions.
- Recorded the workspace preview at [screenshots/studio-magnific.png](screenshots/studio-magnific.png).

## Still unverified

Full browser automation of every blend mode, rotated masks, touch controls, responsive breakpoints, very large documents and cross-browser rendering is outstanding. The live AI editor result attachment was implemented but its complete UI selection-to-layer workflow has not yet been browser-tested; backend inpainting was tested separately. The UI’s in-memory undo stack resets on reload; persistent backend save checkpoints remain available through the API.
