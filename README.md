<div align="center">

# Creative Studio

**A local workspace for AI images, video, upscaling, and layered editing.**

![Local inference](https://img.shields.io/badge/Inference-Local-af1c7a?style=flat-square)
![Windows](https://img.shields.io/badge/Platform-Windows-252525?style=flat-square&logo=windows)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)

[Get started](#get-started) · [Models](#models) · [Tool catalog](#tool-catalog) · [Screenshots](#screenshots)

</div>

![Image Generator with a gallery of Creative Studio results](docs/screenshots/showcase/image-generator.png)

Generate a still or clip, send an image to the layer editor or upscaler, and keep finished assets alongside editable projects. Creative Studio runs inference on your machine and stores project data locally. Its charcoal interface uses a shared magenta accent (#AF1C7A).

## What you can do

| Workspace | Features |
| --- | --- |
| Home | Search projects, creations, and tools. Start a composition, import an editable project, or reopen recent work. |
| Image Generator | Generate from a prompt or condition supported models on up to four reference images. Adjust aspect ratio, steps, guidance, and seed where supported. Reuse settings or apply style and character presets. |
| Video Generator | Generate MP4 clips with supported sound settings. MiniMax H3 supports first and last frame references. Download a clip or send a still frame to the editor or upscaler. |
| Image Editor | Compose image, text, and shape layers. Use masks, brush tools, selections, blend modes, artboards, adjustments, and undo/redo. Apply AI fill or BiRefNet background removal on editable layers. |
| Image Upscaler | Enlarge images by 2× or 4×. Compare the original and output with a draggable divider and detail zoom. |
| Cinema Studio | Plan up to 12 shots using framing, lens, camera movement, lighting, color, and tempo. Export the shot plan as JSON or send a composed prompt to a generator. |
| Asset Library and Trash | Browse imported and generated media, switch between rows and grid, download assets, and recover items from Trash. |
| Style & Character and Campaign Studio | Save reusable creative directions and group compositions into campaigns with editable format variants. |
| Models and Analytics | Filter models and workflow setups by family or readiness. Inspect job counts, failures, queue times, seed reuse, processing time, and recorded peak VRAM. |

Editable projects use the .aics format and can contain source images and masks. Finished compositions export to PNG, JPEG, WebP, or TIFF. A single GPU queue coordinates inference, with progress, cancellation, request validation, and duplicate submission protection. Editor fill creates one result by default, with an explicit option for three variations.

## Models

These integrations require compatible local weights and runtimes. The Models screen reports readiness for your machine. Some components require manual setup. See the [local model guide](docs/LOCAL_MODELS.md) and [runtime notes](docs/MODEL_INTEGRATION.md).

| Task | Integrated models | Notes |
| --- | --- | --- |
| Image generation | FLUX 3 Image Klein, FLUX 3 Image Klein Base, Z-Image Turbo, Qwen-Image 2.1 Full, Qwen-Image 2.1 Turbo | Recommended sampling starts at 16, 50, 8, 40, and 8 steps respectively. Qwen and FLUX 3 accept reference images. |
| AI editing | Qwen-Image 2.1 Full and Turbo, FLUX 3 Image Klein and Base | Reference-conditioned edits and masked fill. |
| Video generation | MiniMax H3 (8-step), LTX-2.5 22B | H3 accepts text and optional frame references, up to 15 seconds at 24 fps. LTX is prompt-only in Studio, up to 20 seconds at 24 or 25 fps. |
| Image upscaling | RealESRGAN x4 Plus, UltraSharp V2, Nomos8k DAT, SeedVR2 3B, SeedVR2 7B | Choose sharpening or diffusion restoration. Large SeedVR outputs use tiles. |
| Background removal | BiRefNet HR, BiRefNet Matting | Produces a subject layer and editable mask. |
| Prompt expansion | Official FLUX 3 Prompt Upsampler (Qwen3.5-9B) | Optional local prompt expansion. Disable Auto-expand to use the original prompt. |
| Backend and diagnostics | SDXL, FLUX.2 Klein 4B, CPU Diagnostic | Available through the backend. Hidden from the main model picker. |

**Planned runtimes** include TripoSR, Hunyuan3D, TRELLIS.2, MoGe, Depth Anything 3, dedicated relighting, FILM interpolation, and several video and audio pipelines. Planning pages expose setup controls and model references. Model memory figures shown there are upstream references and should be checked against your hardware.

## Tool catalog

The sidebar groups **110 entries** into 66 Image apps, 42 Video apps, and 2 Audio apps. **Existing tool handoff** passes a brief or asset into a working Studio tool for review. **Adapter planned** identifies a setup that needs a compatible runtime before it can execute. LTX and H3 generation are in Video Generator. The catalog includes [Freefield metadata and source attribution](frontend/src/catalog-source/README.md).

<details>
<summary>Image apps (66)</summary>

**Open in an existing tool** — Image upscale, Remove background, Product placement, Character (one or three references), Moodboard, Photodump, AI Influencer (Your Photo and standalone), Billboard, Breakdown, Brick Toy, Burning Sunset, 60s Cafe, Character Swap, Color Grade, Comic Book, Commercial Faces, Edit Text, Fashion Factory, 3D Figure, Fridge Ad, Game Styles, Giallo Horror, Giant Product, Glitter Sticker, Graffiti Ad, Studio Headshot, Image Effects, J-Magazine, J-Poster, Japanese Show, Macro Product, Macro Scene, Mascot, Meme Generator, Micro-Beasts, Street Mural, Outfit Shot, Outfit Swap, Outfit Vending, Packshot, Pixel Game, Plushie, Poster, Renaissance, 3D Render, Sketch to Real, Skin Enhancer, Style Snap, Virtual Try-On, UGC Shot, and Victory Card.

**Planning** — Relight, Depth & normal maps, Depth Anything 3, Angles, Expand Image, Face Swap, Layout Image, Paint App, Shots, Style Reference, Styles, What's Next, and Zooms.

</details>

<details>
<summary>Video apps (42) and Audio apps (2)</summary>

**Video planning** — Video upscale, Video background remover, Slow motion / smoothing, Extend video, VFX (Clean plate, Day to night, Water), Transitions, Camera controls, Copy camera movement, Genjutsu, Reframe video, SDR to HDR, Mixed media, Transformations, Dub / lip-sync, Effects, Character swap, Motion transfer, Reshoot / camera angles, Speak, Talking, ASMR Host, ASMR Product, ASMR Whisper, Behind the Scenes, Bullet Time Scene, Bullet Time Splash, Bullet Time White, Chameleon, Cinema Studio Video, Cloud Surf, Idol, Kick Ad, Magic Button, Melting Doodle, Mukbang, Rap Video, Roller Coaster, Storm Creature, Truck Ad, and Volcano Ad.

**Audio planning** — Music and Sound effects.

</details>

## Get started

Use Windows with Python 3.12 and Node.js 22.12 or newer. GPU inference also needs a compatible NVIDIA driver, enough RAM and VRAM for the selected model, and disk space for its weights.

~~~powershell
git clone https://github.com/dexterR35/creative-studio.git
cd creative-studio
.\scripts\setup.ps1
.\scripts\start.ps1
~~~

Open **http://127.0.0.1:8000/**. Once installed, **Start Studio.cmd** also starts the local server and monitoring console. **Monitor Studio.cmd** attaches to a running server, and **Restart Studio.cmd** checks for active jobs before restarting.

For local GPU packages, run setup with -GPU. The optional -Model switch downloads legacy SDXL. For the native Qwen, FLUX, and video adapters, point AICS_NATIVE_RUNTIME_DIR at a compatible ComfyUI Python installation before starting. The default is D:\ComfyUI. Studio uses those libraries in a separate worker process and does not require the ComfyUI web server.

Models can reuse matching local files or fetch supported artifacts through the Models screen. Your data lives in AIStudioData/ by default. Set AICS_DATA_DIR before startup to move it. The API binds to localhost by default. The optional password-protected tunnel has separate controls, and model installation and permanent Trash deletion require local access.

## Screenshots

| Layer editor | Image upscaler |
| --- | --- |
| [![Layer editor with the canvas, toolbar, and layer inspector](docs/screenshots/showcase/image-editor.png)](docs/screenshots/showcase/image-editor.png) | [![Upscaler before-and-after comparison](docs/screenshots/showcase/image-upscaler.png)](docs/screenshots/showcase/image-upscaler.png) |

| Cinema Studio art director | Analytics |
| --- | --- |
| [![Cinema Studio framing, lens, and lighting controls](docs/screenshots/showcase/cinema-art-director.png)](docs/screenshots/showcase/cinema-art-director.png) | [![Local job and model performance analytics](docs/screenshots/showcase/analytics.png)](docs/screenshots/showcase/analytics.png) |

| Image model picker | Video model picker |
| --- | --- |
| [![Image model picker and setup options](docs/screenshots/showcase/image-model-picker.png)](docs/screenshots/showcase/image-model-picker.png) | [![LTX and MiniMax H3 video model picker](docs/screenshots/showcase/video-model-picker.png)](docs/screenshots/showcase/video-model-picker.png) |

| Product placement | Image to 3D planning |
| --- | --- |
| [![Product placement setup and composed creative brief](docs/screenshots/showcase/product-placement.png)](docs/screenshots/showcase/product-placement.png) | [![Image to 3D planned workspace and model selector](docs/screenshots/showcase/image-to-3d.png)](docs/screenshots/showcase/image-to-3d.png) |

| Image apps | Video apps |
| --- | --- |
| [![Image apps in the sidebar](docs/screenshots/showcase/image-apps.png)](docs/screenshots/showcase/image-apps.png) | [![Video apps and sidebar search](docs/screenshots/showcase/video-apps.png)](docs/screenshots/showcase/video-apps.png) |

[![Creative Studio tool launcher](docs/screenshots/showcase/tool-launcher.png)](docs/screenshots/showcase/tool-launcher.png)

Screenshots show one local workspace. Model availability and performance figures depend on the machine, models, and job settings.

## Development

The frontend uses React, TypeScript, Vite, and Konva. FastAPI serves the app and job API, SQLAlchemy stores records in SQLite, and a local worker coordinates inference and reports progress.

~~~powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
~~~

Run npm.cmd --prefix frontend run dev alongside the local backend for the Vite UI on port 5173. The API schema is available at http://127.0.0.1:8000/docs while the server is running.

- [Editor guide](docs/EDITOR.md)
- [Workspace and model settings](docs/STUDIO_WORKSPACES.md)
- [Implementation and validation](docs/IMPLEMENTATION.md) · [Validation history](docs/VALIDATION.md)
- [Product architecture and roadmap](docs/ARCHITECTURE.md)

Model weights have their own licenses and are obtained separately. The repository includes the [Freefield license](frontend/src/catalog-source/FREEFIELD-LICENSE.txt) and [BiRefNet vendor license](backend/app/vendor/birefnet/LICENSE). Review each model's terms for your intended use.
