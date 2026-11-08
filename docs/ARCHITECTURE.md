# AI Creative Studio
## Master Technical Architecture & Implementation Specification

**Version:** 2.0  
**Product:** Local AI Advertising Generator + Professional Image Editor  
**Target hardware:** NVIDIA RTX 5060 Ti 16GB VRAM, 64GB RAM  
**Architecture:** Local-first, modular, GPU-aware  
**Frontend:** React + TypeScript + Vite  
**Backend:** Python + FastAPI  
**AI runtime:** PyTorch + Hugging Face Diffusers + Transformers  
**Database:** SQLite  
**Primary model:** SDXL  
**Future models:** FLUX, Qwen-Image, Wan, LTX

---

# 1. Product vision

Build a professional local AI creative production application combining:

1. AI image generation.
2. Custom visual-style and character LoRAs.
3. Photoshop-style image editing.
4. AI-powered object removal and replacement.
5. Generative fill and outpainting.
6. Professional layer management.
7. Masking and object selection.
8. Advanced compositing.
9. Creative campaign creation.
10. Asset management and reusable creative libraries.
11. Image enhancement and restoration.
12. Future AI video generation and editing.

The application should provide its own professional interface and model runtime.

It should not require ComfyUI to operate.

ComfyUI may be used separately for workflow experimentation and model compatibility testing, but the production application should execute its own Python pipelines.

## Main product philosophy

The user should be able to:

- Generate an image.
- Open it immediately in the editor.
- Select an object.
- Remove it.
- Generate something else in its place.
- Add new elements on separate layers.
- Change backgrounds.
- Modify clothing or visual details.
- Resize and transform individual elements.
- Use AI to fill missing areas.
- Combine generated assets.
- Apply visual effects.
- Export the finished advertisement.

All these operations should be available inside one application.

---

# 2. Core application structure

The application should have six main workspaces.

```text
AI CREATIVE STUDIO
│
├── Dashboard
│
├── AI Generator
│
├── Photoshop-style Editor
│
├── Style & Character Studio
│
├── Campaign Studio
│
└── Model & Training Manager
```

## 2.1 Dashboard

Display:

- Recent projects.
- Recent generations.
- Favourite assets.
- Active GPU jobs.
- Installed models.
- Model download status.
- Training jobs.
- GPU utilisation.
- VRAM consumption.
- Available storage.
- Recent exports.

## 2.2 AI Generator

Generate images from prompts and reference images.

Features:

- Text-to-image.
- Image-to-image.
- Reference image conditioning.
- Model selection.
- LoRA selection.
- Style presets.
- Character references.
- Prompt templates.
- Negative prompts where supported.
- Seed control.
- Aspect ratios.
- Resolution selection.
- Batch generation.
- Generation history.
- Output comparison.

Every generated image should have an **Open in Editor** action.

## 2.3 Photoshop-style Editor

This is a core product feature, not a secondary utility.

It should support professional image manipulation independently of AI generation.

## 2.4 Style & Character Studio

Manage custom visual styles, character references, datasets and trained LoRAs.

## 2.5 Campaign Studio

Create advertising campaigns using generated and imported assets.

Support:

- Desktop banners.
- Mobile banners.
- Social media graphics.
- Promotional visuals.
- Website hero sections.
- VIP campaigns.
- Sportsbook advertising.
- Seasonal campaigns.

## 2.6 Model & Training Manager

Manage models, model versions, LoRAs, GPU memory and training jobs.

---

# 3. High-level architecture

```text
                    AI CREATIVE STUDIO
                           |
                  React + TypeScript
                           |
                 Application API Client
                           |
                       FastAPI
                           |
                  Application Services
                           |
       +-------------------+-------------------+
       |                   |                   |
   Generation           Editor              Campaign
    Service             Service              Service
       |                   |                   |
       +-------------------+-------------------+
                           |
                    Application Core
                           |
       +-------------------+-------------------+
       |                   |                   |
    Model Manager      Document Engine      Asset Manager
       |                   |                   |
       +-------------------+-------------------+
                           |
                      Job Manager
                           |
                     GPU Job Queue
                           |
                      GPU Runtime
                           |
       +-------------------+-------------------+
       |                   |                   |
    Diffusers          Transformers          PyTorch
       |                   |                   |
       +-------------------+-------------------+
                           |
                   NVIDIA RTX 5060 Ti
                           |
       +-------------------+-------------------+
       |                   |                   |
   Image Models       Vision Models       Restoration
       |                   |                   |
       +-------------------+-------------------+
                           |
                     Local Storage
```

The frontend communicates with backend services. It must never load models or execute GPU operations directly.

The document engine owns the editable project structure, while the rendering engine produces the final flattened image.

---

# 4. Technology stack

## 4.1 Frontend

| Technology | Responsibility |
|---|---|
| React | UI |
| TypeScript | Type safety |
| Vite | Build system |
| React Router | Navigation |
| Zustand | Editor and UI state |
| TanStack Query | Server state |
| React Hook Form | Forms |
| Zod | Validation |
| Tailwind CSS | Styling |
| Fabric.js or Konva | Canvas interactions |
| WebSocket | GPU job updates |
| Web Workers | Non-GPU image processing |
| IndexedDB | Optional temporary editor cache |

Use a canvas engine that supports object transforms, selection, layers and custom rendering.

The canvas library must not become the document database. The application should maintain its own document model and use the canvas engine as a rendering and interaction layer.

For the initial implementation, evaluate Konva against Fabric.js and select one. Avoid implementing both.

## 4.2 Backend

| Technology | Responsibility |
|---|---|
| Python 3.12 | Backend |
| FastAPI | API |
| Pydantic | Validation |
| PyTorch | GPU inference |
| Diffusers | Diffusion pipelines |
| Transformers | Vision and text models |
| Accelerate | Model offloading |
| PEFT | LoRA adapters |
| safetensors | Model weights |
| Pillow | Image processing |
| OpenCV | Computer vision |
| NumPy | Image calculations |
| SciPy | Image processing utilities |
| FFmpeg | Future video support |
| SQLite | Metadata |
| SQLAlchemy | Database access |
| Alembic | Migrations |

Use compatible CUDA/PyTorch packages for the RTX 5060 Ti. Pin and test the dependency versions before implementation.

## 4.3 Image processing

Use specialized tools for operations that do not require diffusion models.

Examples:

- Pillow for basic image manipulation.
- OpenCV for masks and image transformations.
- NumPy for pixel-level operations.
- Dedicated compositing functions for layers.
- FFmpeg for future video processing.

Do not use a diffusion model for simple cropping, resizing, rotations or text placement.

---

# 5. Photoshop-style editor architecture

This section is one of the most important parts of the application.

The editor must be non-destructive.

A user should never lose the original image simply because they removed an object or generated a replacement.

## 5.1 Editor interface

Design a professional desktop layout.

```text
+------------------------------------------------------------+
| File  Edit  Image  Layer  Select  Filter  View  Export     |
+------------------------------------------------------------+
| Tools |                                              |      |
|       |                                              |      |
| Move  |                                              |Layers|
| Brush |                                              |      |
| Erase |               CANVAS                         |Layer1|
| Select|                                              |Layer2|
| Crop  |                                              |Mask  |
| Text  |                                              |      |
| Clone |                                              |      |
|       |                                              |      |
+------------------------------------------------------------+
| Properties / Contextual AI Tools / History                 |
+------------------------------------------------------------+
```

The interface should have:

### Left toolbar

- Move.
- Transform.
- Selection.
- Brush.
- Eraser.
- Mask brush.
- Crop.
- Text.
- Shape.
- Eyedropper.
- Hand/pan.
- Zoom.
- Clone stamp.
- Healing brush.
- Gradient.
- Object selection.

### Main canvas

- Zoom and pan.
- Pixel-aware rendering.
- Selection outlines.
- Transform handles.
- Layer visibility.
- Guides and rulers.
- Canvas boundaries.
- Transparency checkerboard.
- Smart snapping.
- Multi-layer compositing.

### Right sidebar

Tabs:

1. Layers.
2. Properties.
3. Adjustments.
4. AI Tools.
5. History.

### Bottom contextual panel

Display tools relevant to the selected object or operation.

For example, selecting an image region should expose:

- Remove object.
- Generative fill.
- Replace selection.
- Expand selection.
- Refine mask.
- Feather.
- Invert selection.

---

# 6. Layer system

The application must support a real editable layer architecture.

Do not implement the editor as a single flattened image with visual overlays.

## 6.1 Layer types

| Layer type | Purpose |
|---|---|
| Image layer | Imported or generated images |
| Text layer | Editable typography |
| Shape layer | Vector-style shapes |
| Adjustment layer | Non-destructive visual corrections |
| Group layer | Organise multiple layers |
| Mask layer | Control visibility |
| Generated layer | AI-generated content |
| Background layer | Base image or background |
| Smart object | Reusable source asset |
| Effect layer | Non-destructive visual effects |

## 6.2 Layer operations

Every layer should support:

- Create.
- Delete.
- Duplicate.
- Rename.
- Hide/show.
- Lock/unlock.
- Reorder.
- Group/ungroup.
- Merge.
- Flatten.
- Transform.
- Scale.
- Rotate.
- Move.
- Opacity.
- Blend mode.
- Add mask.
- Remove mask.
- Apply mask.
- Replace image source.

## 6.3 Blend modes

Implement common compositing modes:

- Normal.
- Multiply.
- Screen.
- Overlay.
- Soft Light.
- Hard Light.
- Darken.
- Lighten.
- Difference.
- Add.
- Color Dodge.
- Color Burn.

Blend mode implementation must be consistent between the interactive canvas and final export renderer.

## 6.4 Layer masks

Each image layer should support a mask.

A mask controls which parts of the layer are visible.

Support:

- Paint white to reveal.
- Paint black to hide.
- Gray for partial opacity.
- Invert mask.
- Feather.
- Blur.
- Expand.
- Contract.
- Copy mask.
- Paste mask.
- Apply mask.

Mask editing must not permanently modify the original image.

---

# 7. Document engine

Create an independent document model.

Do not store the editor's entire state only inside React components or canvas objects.

Every project should be saved as an editable document.

Example:

```json
{
  "document_id": "project_001",
  "name": "Creative Campaign",
  "width": 1920,
  "height": 1080,
  "color_mode": "RGBA",
  "layers": [
    {
      "id": "layer_background",
      "type": "image",
      "name": "Background",
      "source": "assets/background.png",
      "visible": true,
      "locked": true,
      "opacity": 1,
      "blend_mode": "normal",
      "transform": {
        "x": 0,
        "y": 0,
        "scale_x": 1,
        "scale_y": 1,
        "rotation": 0
      },
      "mask": null
    },
    {
      "id": "layer_coins",
      "type": "image",
      "name": "Golden Coins",
      "source": "assets/coins.png",
      "visible": true,
      "locked": false,
      "opacity": 1,
      "blend_mode": "screen",
      "transform": {
        "x": 600,
        "y": 300,
        "scale_x": 1,
        "scale_y": 1,
        "rotation": 0
      },
      "mask": "masks/coins_mask.png"
    }
  ]
}
```

The actual schema should be versioned and validated.

## 7.1 Native project format

Use a native project format such as:

```text
creative-project.aics
```

The project should be a versioned archive containing:

```text
campaign.aics
│
├── document.json
├── assets/
│   ├── background.png
│   ├── character.png
│   └── coins.png
│
├── masks/
│   └── coins_mask.png
│
├── previews/
│   └── thumbnail.png
│
└── metadata/
    └── generation_history.json
```

The application must be able to reopen the project and reconstruct the layers, masks, transformations and editable text.

Use atomic saves and recovery files to protect against application crashes.

---

# 8. Non-destructive editing and history

The editor must support proper undo and redo.

Implement a command-based history system.

Example:

```text
History
│
├── Open image
├── Create layer
├── Move layer
├── Add mask
├── Paint mask
├── Generative fill
├── Change opacity
└── Export
```

Each command should store:

- Operation type.
- Affected layer IDs.
- Previous state or reversible operation data.
- New state.
- Timestamp.
- Associated generated assets.

For large image operations, use checkpointing and reversible document snapshots instead of storing a full copy of every image for every brush stroke.

Undo and redo must work across:

- Layer operations.
- Transformations.
- Mask editing.
- Image adjustments.
- AI-generated changes.
- Text changes.
- Selection changes.

A new AI generation should create a new layer rather than overwrite the original.

---

# 9. Selection and masking engine

Selection is the foundation of the Photoshop-style AI features.

## 9.1 Manual selection

Implement:

- Rectangle selection.
- Ellipse selection.
- Freehand lasso.
- Polygon lasso.
- Brush selection.
- Eraser selection.
- Add to selection.
- Subtract from selection.
- Intersect selections.
- Invert selection.

## 9.2 AI object selection

Integrate:

- SAM or a compatible SAM variant.
- Grounding DINO.
- Florence-2.

Workflow:

```text
User clicks object or enters description
                  |
                  v
          Object Detection
                  |
                  v
             SAM Mask
                  |
                  v
          Mask Refinement
                  |
                  v
           Active Selection
                  |
                  v
          AI Editing Tools
```

Examples:

- Click a person.
- Select a car.
- Select a roulette wheel.
- Select a group of coins.
- Select an object using a text description.

The application should display the selection as an editable mask.

Do not make the AI selection irreversible.

## 9.3 Mask refinement

Support:

- Brush refinement.
- Feathering.
- Expand.
- Contract.
- Smooth edges.
- Remove small regions.
- Fill holes.
- Edge refinement.
- Hair/detail refinement where supported.

The user should always be able to manually correct a bad AI selection.

---

# 10. AI editing features

This is the main differentiator from a normal image generator.

The editor should have a dedicated AI panel.

## 10.1 Remove object

Example:

User selects a roulette wheel and clicks Remove.

Pipeline:

```text
Image
  |
  v
Selection / Mask
  |
  v
Mask Refinement
  |
  v
Inpainting Model
  |
  v
Reconstructed Background
  |
  v
New Editable Layer
```

Use a dedicated inpainting pipeline.

Initial options:

- SDXL inpainting.
- LaMa for fast reconstruction.
- Qwen-Image-Edit for compatible editing tasks.

Do not assume these models provide identical results.

For simple object removal, a classical or dedicated inpainting model may be faster than diffusion.

The output must be created as a separate editable result, preserving the original layer.

## 10.2 Generative Fill

This should be a first-class editor feature.

Workflow:

1. User selects an area.
2. User enters a prompt.
3. The application extracts the relevant image region.
4. The selection is converted into a mask.
5. The model generates replacement content.
6. The result is composited into the original document.
7. The result appears as a new layer with its own mask.

Example prompt:

"Replace the selected area with a realistic ceramic vase, cinematic lighting, matching the existing surrounding environment."

Controls:

- Prompt.
- Negative prompt where supported.
- Model.
- Strength.
- Number of variations.
- Seed.
- Preserve surrounding image.
- Feather amount.
- Expand selection.
- Output placement.

The system must preserve unselected areas as closely as the selected model and compositing method allow.

## 10.3 Replace object

Workflow:

```text
Select object
     |
     v
Generate replacement
     |
     v
Create replacement layer
     |
     v
Apply mask
     |
     v
Adjust scale / position / rotation
     |
     v
Blend with background
```

Example:

Replace a slot machine with a roulette wheel while retaining the surrounding scene.

Provide:

- Reference image.
- Text prompt.
- Mask.
- Position.
- Scale.
- Rotation.
- Lighting guidance where supported.

## 10.4 Expand image / Outpainting

Allow the user to expand the canvas beyond its original dimensions.

Examples:

- Square image to 16:9.
- Portrait image to 9:16.
- Expand left or right.
- Extend the scene.
- Add additional background space for advertising text.

Pipeline:

1. Resize the document canvas.
2. Create transparent or empty canvas regions.
3. Generate a mask for the missing area.
4. Run an outpainting-capable model.
5. Composite the result.
6. Save it as a new layer.

## 10.5 Background removal

Support:

- Automatic background removal.
- AI segmentation.
- Manual mask refinement.
- Transparent PNG export.
- Replace background.
- Create background layer.

Use BiRefNet or another compatible segmentation/background-removal model.

## 10.6 Image-to-image editing

Allow users to modify existing images with prompts.

Examples:

- Change clothing.
- Modify the environment.
- Change lighting.
- Change material appearance.
- Add visual effects.
- Change the artistic style.

The original image should remain untouched.

---

# 11. Professional image editing tools

The editor should also provide tools that do not require AI.

## 11.1 Transform

- Move.
- Scale.
- Rotate.
- Flip horizontal.
- Flip vertical.
- Free transform.
- Perspective transform.
- Crop.
- Canvas resize.
- Align.
- Distribute.
- Snap to guides.

## 11.2 Brush tools

- Hard brush.
- Soft brush.
- Eraser.
- Mask brush.
- Brush opacity.
- Brush flow.
- Brush size.
- Hardness.
- Pressure support where available.

## 11.3 Retouching

- Clone stamp.
- Healing brush.
- Spot healing.
- Blur.
- Sharpen.
- Dodge.
- Burn.
- Smudge.

Implement the basic tools with conventional image-processing algorithms first. Add AI-assisted retouching separately.

## 11.4 Image adjustments

Implement adjustment layers:

- Brightness.
- Contrast.
- Exposure.
- Gamma.
- Saturation.
- Hue.
- Temperature.
- Tint.
- Levels.
- Curves.
- Color balance.
- Black and white.
- Vibrance.
- Sharpen.
- Blur.
- Vignette.

Adjustment layers must be reversible and independently editable.

## 11.5 Filters and effects

- Gaussian blur.
- Motion blur.
- Lens blur.
- Glow.
- Bloom.
- Vignette.
- Film grain.
- Noise.
- Chromatic aberration.
- Drop shadow.
- Outer glow.
- Inner shadow.
- Outline.
- Color overlay.
- Gradient overlay.

Start with the most useful filters rather than attempting to implement every Photoshop effect immediately.

---

# 12. Typography and composition

Creative production needs accurate text and logo placement.

The application should have a proper typography engine.

Features:

- Text layers.
- Font selection.
- Font size.
- Font weight.
- Line height.
- Letter spacing.
- Alignment.
- Text color.
- Gradient text.
- Stroke.
- Shadow.
- Text transform.
- Editable text boxes.
- Font import.

Text must remain editable after saving the project.

Do not rely on AI-generated lettering for promotional offers, bonus amounts, terms or brand names.

## Composition tools

- Grid.
- Guides.
- Rulers.
- Safe areas.
- Center alignment.
- Object snapping.
- Spacing guides.
- Aspect-ratio previews.

Provide export previews for desktop and mobile formats.

---

# 13. AI model architecture

The application should use a model registry and independent model adapters.

## 13.1 Image generation

### SDXL

Initial model:

`stabilityai/stable-diffusion-xl-base-1.0`

Use it for:

- General-purpose creative visuals.
- Characters.
- Backgrounds.
- Objects.
- Style LoRAs.
- Image-to-image.
- Compatible inpainting workflows.

Initial inference:

- FP16.
- Batch size 1.
- 1024 × 1024.
- Memory-efficient attention.
- Model preloading.
- CPU offloading when needed.

### FLUX

Add a compatible FLUX model variant for:

- Higher-detail visual concepts.
- Complex compositions.
- Premium advertising artwork.

Use compatible quantization where available. Full-precision FLUX variants should not be assumed to fit 16GB.

### Qwen-Image and Qwen-Image-Edit

Use for:

- Image generation.
- Image editing.
- Reference-driven modifications.
- Selected-area modifications where the chosen workflow supports them.

Implement dedicated adapters rather than forcing all models through one generic pipeline.

## 13.2 Segmentation and vision

| Model | Responsibility |
|---|---|
| SAM | Object segmentation |
| Grounding DINO | Text-guided object detection |
| Florence-2 | Image understanding and object descriptions |
| BiRefNet | Background removal |
| LaMa | Image inpainting |

Check exact model versions, licenses, compatibility and memory usage before integrating them.

## 13.3 Upscaling

Start with:

- Real-ESRGAN.
- Compatible tiled upscaling.
- Optional restoration models.

Support:

- 2× upscaling.
- 4× upscaling.
- Tile-based processing.
- Face restoration as an optional tool.
- Detail enhancement.

The user should be able to compare the original and enhanced versions.

---

# 14. GPU runtime and performance architecture

The RTX 5060 Ti has 16GB VRAM. The system must manage GPU memory deliberately.

## 14.1 Runtime components

```text
GPU Runtime
│
├── Model Registry
├── Model Loader
├── Model Cache
├── VRAM Manager
├── Precision Manager
├── Adapter Manager
├── Pipeline Factory
├── GPU Monitor
├── GPU Lock
└── Model Unloader
```

## 14.2 Required performance features

Implement these from Phase 1:

- Load models once and reuse them.
- Cache recently used models when memory allows.
- Unload unused models.
- Monitor VRAM before starting a job.
- Use compatible FP16 or quantized inference.
- Support CPU offloading.
- Use memory-efficient attention where supported.
- Enable VAE tiling/slicing when appropriate.
- Avoid unnecessary model reloads.
- Run large GPU jobs sequentially.
- Clean up GPU memory after failed jobs.
- Record model loading and generation time.

Do not call `torch.cuda.empty_cache()` indiscriminately after every operation. Use it as part of a deliberate memory recovery policy.

## 14.3 GPU job queue

Use one GPU-heavy worker initially.

Job types:

- Generation.
- Inpainting.
- Outpainting.
- Segmentation.
- Upscaling.
- Restoration.
- LoRA training.

CPU-only tasks may execute separately, but GPU-heavy tasks must be coordinated.

Training must have exclusive GPU access while running.

## 14.4 Performance dashboard

Display:

- GPU model.
- Total VRAM.
- Allocated VRAM.
- Reserved VRAM.
- GPU utilisation.
- GPU temperature.
- GPU power.
- System RAM.
- Model loading duration.
- Generation duration.
- Peak VRAM per job.
- Model precision.
- Resolution.
- Number of inference steps.

Store benchmark results for each model and configuration.

---

# 15. Performance expectations

These are planning estimates for the target hardware, not guaranteed benchmarks.

| Operation | Initial planning range |
|---|---:|
| SDXL 1024 × 1024 | 3–11 sec |
| FLUX Schnell | 3–10 sec |
| FLUX Dev FP8 | 30–60 sec |
| Segmentation | 2–15 sec |
| Simple background removal | 2–10 sec |
| Image upscaling | 5–30+ sec |
| AI inpainting | 10–60+ sec |
| Generative fill | 10–60+ sec |

Actual results depend on model variants, quantization, image dimensions, steps, CPU offloading and warm/cold model state.

The application must measure actual times rather than display hardcoded estimates.

For every job, record:

- Queue wait time.
- Model loading time.
- Processing time.
- Export time.
- Peak VRAM.
- Peak system RAM.

---

# 16. Generation-to-editor workflow

This must be a seamless workflow.

```text
User Prompt
    |
    v
Select Model + Style
    |
    v
Generate Image
    |
    v
Generation Results
    |
    +------> Regenerate
    |
    +------> Compare
    |
    +------> Save Asset
    |
    +------> Open in Editor
                    |
                    v
             Editable Document
                    |
           +--------+---------+
           |        |         |
         Layers   Masks     Text
           |        |         |
           +--------+---------+
                    |
             AI Editing Tools
                    |
          +---------+----------+
          |         |          |
       Remove    Generate    Replace
       Object      Fill      Object
          |         |          |
          +---------+----------+
                    |
             Final Composition
                    |
                    v
               Export
```

Opening a generated image in the editor should create a document with:

- The original image layer.
- Generation metadata.
- Editable dimensions.
- A background layer.
- An initial history entry.

AI modifications should create additional layers rather than overwrite the original.

---

# 17. Backend architecture

```text
backend/
│
├── app/
│   ├── main.py
│   ├── config.py
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── router.py
│   │       ├── health.py
│   │       ├── system.py
│   │       ├── generations.py
│   │       ├── models.py
│   │       ├── assets.py
│   │       ├── documents.py
│   │       ├── layers.py
│   │       ├── selections.py
│   │       ├── masks.py
│   │       ├── editing.py
│   │       ├── adjustments.py
│   │       ├── campaigns.py
│   │       ├── training.py
│   │       ├── exports.py
│   │       └── jobs.py
│   │
│   ├── core/
│   │   ├── logging.py
│   │   ├── exceptions.py
│   │   ├── lifecycle.py
│   │   └── security.py
│   │
│   ├── database/
│   │   ├── database.py
│   │   ├── models.py
│   │   └── migrations/
│   │
│   ├── schemas/
│   │   ├── generation.py
│   │   ├── model.py
│   │   ├── document.py
│   │   ├── layer.py
│   │   ├── mask.py
│   │   ├── selection.py
│   │   ├── asset.py
│   │   ├── job.py
│   │   └── training.py
│   │
│   ├── services/
│   │   ├── generation_service.py
│   │   ├── document_service.py
│   │   ├── layer_service.py
│   │   ├── editing_service.py
│   │   ├── selection_service.py
│   │   ├── mask_service.py
│   │   ├── asset_service.py
│   │   ├── campaign_service.py
│   │   ├── export_service.py
│   │   └── performance_service.py
│   │
│   ├── runtime/
│   │   ├── model_manager.py
│   │   ├── model_registry.py
│   │   ├── model_loader.py
│   │   ├── model_cache.py
│   │   ├── vram_manager.py
│   │   ├── precision_manager.py
│   │   ├── adapter_manager.py
│   │   ├── pipeline_factory.py
│   │   ├── gpu_monitor.py
│   │   ├── gpu_lock.py
│   │   └── adapters/
│   │       ├── base.py
│   │       ├── sdxl.py
│   │       ├── flux.py
│   │       ├── qwen_image.py
│   │       ├── segmentation.py
│   │       └── upscaling.py
│   │
│   ├── editor/
│   │   ├── document_engine.py
│   │   ├── layer_engine.py
│   │   ├── composite_engine.py
│   │   ├── mask_engine.py
│   │   ├── selection_engine.py
│   │   ├── transform_engine.py
│   │   ├── adjustment_engine.py
│   │   ├── history_engine.py
│   │   ├── text_engine.py
│   │   └── export_engine.py
│   │
│   ├── workers/
│   │   ├── gpu_worker.py
│   │   ├── cpu_worker.py
│   │   ├── job_queue.py
│   │   ├── job_recovery.py
│   │   └── benchmark_worker.py
│   │
│   ├── processing/
│   │   ├── image_processor.py
│   │   ├── image_compositor.py
│   │   ├── mask_processor.py
│   │   ├── image_transform.py
│   │   ├── image_filters.py
│   │   ├── typography.py
│   │   └── thumbnail_generator.py
│   │
│   ├── training/
│   │   ├── dataset_service.py
│   │   ├── caption_service.py
│   │   ├── trainer_manager.py
│   │   └── evaluation_service.py
│   │
│   └── websocket/
│       ├── job_events.py
│       └── system_events.py
│
├── scripts/
│   ├── validate_gpu.py
│   ├── download_model.py
│   ├── validate_model.py
│   └── train_sdxl_lora.py
│
├── tests/
├── pyproject.toml
└── .env.example
```

---

# 18. Frontend architecture

```text
frontend/
│
├── src/
│   ├── app/
│   │   ├── App.tsx
│   │   ├── router.tsx
│   │   └── providers.tsx
│   │
│   ├── components/
│   │   ├── layout/
│   │   ├── common/
│   │   ├── dialogs/
│   │   ├── panels/
│   │   └── feedback/
│   │
│   ├── features/
│   │   ├── dashboard/
│   │   ├── generator/
│   │   ├── image-editor/
│   │   │   ├── components/
│   │   │   ├── canvas/
│   │   │   ├── layers/
│   │   │   ├── masks/
│   │   │   ├── selections/
│   │   │   ├── tools/
│   │   │   ├── adjustments/
│   │   │   ├── history/
│   │   │   └── hooks/
│   │   ├── style-studio/
│   │   ├── character-studio/
│   │   ├── campaign-studio/
│   │   ├── asset-library/
│   │   ├── model-manager/
│   │   ├── training-studio/
│   │   └── performance/
│   │
│   ├── services/
│   │   ├── api-client.ts
│   │   ├── generation-api.ts
│   │   ├── document-api.ts
│   │   ├── layer-api.ts
│   │   ├── editing-api.ts
│   │   ├── asset-api.ts
│   │   ├── model-api.ts
│   │   └── training-api.ts
│   │
│   ├── stores/
│   │   ├── editor-store.ts
│   │   ├── selection-store.ts
│   │   ├── generation-store.ts
│   │   ├── job-store.ts
│   │   └── ui-store.ts
│   │
│   ├── hooks/
│   ├── types/
│   ├── utils/
│   └── styles/
│
├── public/
└── package.json
```

---

# 19. Document and asset database

Use SQLite for application metadata.

Store large image files, masks and project archives on disk.

## Core tables

### models

- id
- name
- family
- task_type
- repository
- revision
- local_path
- precision
- quantization
- license
- installed

### loras

- id
- name
- base_model_id
- local_path
- trigger_words
- description
- training_job_id

### documents

- id
- name
- width
- height
- color_mode
- project_path
- preview_path
- schema_version
- created_at
- updated_at

### layers

- id
- document_id
- parent_layer_id
- name
- type
- source_path
- mask_path
- visible
- locked
- opacity
- blend_mode
- transform_json
- order_index

### generations

- id
- model_id
- prompt
- negative_prompt
- seed
- width
- height
- steps
- parameters_json
- status
- created_at

### assets

- id
- generation_id
- asset_type
- file_path
- thumbnail_path
- width
- height
- metadata_json

### jobs

- id
- job_type
- status
- progress
- stage
- payload_json
- result_json
- error_message
- created_at
- started_at
- completed_at

### history_entries

- id
- document_id
- command_type
- command_data_json
- created_at

### campaigns

- id
- name
- description
- status
- created_at
- updated_at

### training_jobs

- id
- base_model_id
- dataset_path
- configuration_json
- output_path
- status
- created_at
- completed_at

---

# 20. API architecture

Prefix:

`/api/v1`

## Generation

```http
POST /generations
GET  /generations
GET  /generations/{id}
POST /generations/{id}/regenerate
```

## Documents

```http
POST   /documents
GET    /documents
GET    /documents/{id}
PATCH  /documents/{id}
DELETE /documents/{id}
POST   /documents/{id}/save
POST   /documents/{id}/duplicate
POST   /documents/{id}/export
```

## Layers

```http
POST   /documents/{id}/layers
GET    /documents/{id}/layers
PATCH  /layers/{id}
DELETE /layers/{id}
POST   /layers/{id}/duplicate
POST   /layers/{id}/transform
POST   /layers/{id}/merge
POST   /layers/{id}/mask
POST   /layers/{id}/reorder
```

## Selections and masks

```http
POST /documents/{id}/selections
POST /selections/{id}/refine
POST /selections/{id}/invert
POST /selections/{id}/expand
POST /selections/{id}/contract
POST /documents/{id}/masks
POST /masks/{id}/apply
POST /masks/{id}/invert
```

## AI editing

```http
POST /editing/remove-object
POST /editing/generative-fill
POST /editing/replace-object
POST /editing/inpaint
POST /editing/outpaint
POST /editing/remove-background
POST /editing/image-to-image
POST /editing/upscale
```

## History

```http
GET  /documents/{id}/history
POST /documents/{id}/undo
POST /documents/{id}/redo
```

## Models

```http
GET  /models
POST /models/install
POST /models/{id}/load
POST /models/{id}/unload
```

## System

```http
GET /system/gpu
GET /system/storage
GET /system/performance
```

## Jobs

```http
GET  /jobs
GET  /jobs/{id}
POST /jobs/{id}/cancel
```

WebSockets:

```text
/ws/jobs/{job_id}
/ws/system
```

All long-running operations should return job IDs rather than block HTTP requests.

---

# 21. Storage architecture

```text
AIStudioData/
│
├── models/
│   ├── checkpoints/
│   ├── vae/
│   ├── text_encoders/
│   ├── adapters/
│   └── vision/
│
├── loras/
│   ├── styles/
│   ├── characters/
│   └── experiments/
│
├── datasets/
│
├── documents/
│   ├── projects/
│   ├── autosaves/
│   └── previews/
│
├── assets/
│   ├── originals/
│   ├── generated/
│   ├── edited/
│   ├── masks/
│   ├── thumbnails/
│   └── exports/
│
├── campaigns/
├── database/
│   └── studio.db
├── cache/
├── temp/
├── backups/
└── logs/
```

Use a configurable storage root.

Never save every temporary generation, mask and intermediate image permanently. Provide storage controls and cleanup policies.

---

# 22. LoRA training

The initial training target is SDXL LoRA.

## Style LoRA

Train a custom visual style using original or properly licensed images.

Example categories:

- Luxury black and red.
- Gold jackpot.
- Editorial photography.
- Cinematic advertising.
- Premium 3D product assets.

## Character LoRA

Train a fictional character identity using a carefully prepared image dataset.

## Training pipeline

```text
Dataset
   |
   v
Dataset Validation
   |
   v
Captioning
   |
   v
Training Configuration
   |
   v
SDXL LoRA Training
   |
   v
Checkpoint Evaluation
   |
   v
Test Generation
   |
   v
Approved Adapter
   |
   v
Model Registry
```

For the RTX 5060 Ti:

- Batch size 1.
- Gradient checkpointing.
- Mixed precision where supported.
- Gradient accumulation.
- Memory-efficient attention.
- Conservative training resolution and steps.

Full model fine-tuning is outside the scope of the initial hardware target.

Use a dedicated process and exclusive GPU access during training.

---

# 23. Campaign composition engine

This module should connect generation and editing.

A campaign is a collection of editable documents and reusable assets.

Example:

```text
Campaign: Welcome Bonus
│
├── Desktop Hero
│   ├── Background
│   ├── Character
│   ├── Gold Coins
│   ├── Product Images
│   ├── Logo
│   └── Promotional Text
│
├── Mobile Hero
│
├── Social Square
│
└── Export Versions
```

Support:

- Multiple canvas sizes.
- Reusable elements.
- Linked assets.
- Campaign templates.
- Brand style presets.
- Export profiles.
- Version history.

Create a master composition and generate format-specific variants without flattening the original project.

---

# 24. Export system

Supported outputs:

### Images

- PNG.
- JPEG.
- WebP.
- TIFF.

### Project

- Native editable `.aics` archive.

### Future

- PSD import/export compatibility where technically supported.
- Video formats through FFmpeg.

For PSD compatibility, do not promise complete Photoshop feature parity. Start with a clearly defined subset of layer types and blend modes.

Export options:

- Resolution.
- Format.
- Quality.
- Transparency.
- Color profile.
- Metadata handling.
- Target aspect ratio.

Support both flattened images and editable native projects.

---

# 25. Testing and reliability

## Editor tests

- Layer ordering.
- Layer visibility.
- Blend modes.
- Masks.
- Transformations.
- Text editing.
- Undo/redo.
- Autosave.
- Project reopening.
- Export consistency.

## AI tests

- Model loading.
- LoRA loading.
- Image generation.
- Inpainting.
- Segmentation.
- Background removal.
- VRAM recovery.
- Failed job recovery.

## Document integrity tests

1. Create a document.
2. Add multiple image layers.
3. Add text.
4. Add masks.
5. Perform AI fill.
6. Save.
7. Close application.
8. Reopen project.
9. Verify all layers and masks.
10. Export flattened image.
11. Compare exported image with the canvas preview.

## Performance tests

Record:

- Model loading duration.
- Generation duration.
- Peak VRAM.
- Peak RAM.
- Editor frame rate.
- Canvas render duration.
- Mask processing duration.
- Export duration.

---

# 26. Security and licensing

- Run locally by default.
- Bind the API to localhost.
- Restrict filesystem access to configured directories.
- Validate all imported assets.
- Avoid arbitrary shell execution.
- Pin model revisions.
- Track model licenses.
- Do not execute downloaded model code automatically.
- Provide dataset provenance metadata.

Review commercial licenses for every model, LoRA and dataset used in commercial advertising.

Promotional text, jackpot values, bonus terms and other claims should be supplied and approved by the campaign owner. The application should not invent promotional facts or testimonials.

---

# 27. Implementation roadmap

Do not implement every feature in one enormous development cycle.

The editor architecture must be designed from the beginning, but features should be delivered in functional stages.

## Phase 1 — AI image generation foundation

Build:

- React frontend.
- FastAPI backend.
- PyTorch/CUDA validation.
- SDXL integration.
- Model manager.
- GPU job queue.
- VRAM management.
- Generation history.
- Asset storage.
- Performance monitoring.

Acceptance criterion:

Generate an image from the UI, display it, save its metadata and reproduce it using the same parameters.

## Phase 2 — Native image editor

Build:

- Editable document model.
- Canvas.
- Layer panel.
- Image layers.
- Text layers.
- Transform tools.
- Layer ordering.
- Opacity.
- Blend modes.
- Masks.
- Undo/redo.
- Autosave.
- Native project format.

Acceptance criterion:

Create a composition from multiple layers, save it, reopen it and export the correct flattened result.

## Phase 3 — Photoshop-style editing

Build:

- Selection tools.
- Brush and eraser.
- Mask painting.
- Crop.
- Transform.
- Adjustment layers.
- Text editing.
- Clone stamp.
- Healing.
- Filters.
- Color adjustments.
- Export controls.

Acceptance criterion:

Complete a conventional image-editing task without invoking an AI model.

## Phase 4 — AI image editing

Build:

- SAM object selection.
- Grounding DINO integration.
- Background removal.
- Object removal.
- Generative fill.
- Object replacement.
- Inpainting.
- Outpainting.
- Image-to-image editing.
- AI result layers.

Acceptance criterion:

Select an object, remove it, generate a replacement and preserve all original image layers.

## Phase 5 — Custom visual identity

Build:

- Style Studio.
- Character Studio.
- Dataset management.
- SDXL LoRA training.
- LoRA manager.
- Prompt presets.
- Character references.
- Evaluation tools.

Acceptance criterion:

Train a custom visual style LoRA and use it in the image generator.

## Phase 6 — Advanced models

Build:

- FLUX adapter.
- Qwen-Image adapter.
- Additional image-editing pipelines.
- Model-specific quantization.
- Advanced memory management.

Acceptance criterion:

Use multiple model families without changing the document format or editor architecture.

## Phase 7 — Campaign Studio

Build:

- Campaign projects.
- Templates.
- Desktop/mobile variants.
- Reusable assets.
- Brand presets.
- Multi-format exports.

Acceptance criterion:

Create one advertising campaign and export multiple formats from the same editable master document.

## Phase 8 — Video generation and editing

Future additions:

- Wan.
- LTX.
- Video inpainting.
- Video object removal.
- Frame processing.
- Temporal consistency.
- Video upscaling.
- FFmpeg rendering.

Video editing should be designed as a separate timeline/document system rather than forcing video frames into the image editor's layer architecture.

---

# 28. Final development priorities

The following are mandatory architectural requirements.

1. The editor must be non-destructive.
2. Every generated image must be editable.
3. AI modifications must create separate layers.
4. Original assets must remain recoverable.
5. Masks must be independently editable.
6. Undo and redo must cover AI operations.
7. Native projects must preserve layer structure.
8. GPU operations must run through one coordinated job system.
9. Models must load on demand and be reused where possible.
10. Actual performance must be benchmarked.
11. The application must work without ComfyUI.
12. Model adapters must be independent.
13. Training must be isolated from inference.
14. The application must support local storage and local inference.
15. The system must be extensible to video workflows.

# 29. Final product definition

The finished application should feel like a combination of:

- A professional AI image generator.
- Photoshop-style layer-based editing.
- An AI generative-fill and object-removal system.
- A visual asset management platform.
- A general-purpose creative production studio.
- A custom model and LoRA management platform.

The central workflow is:

**Generate → Open in Editor → Select → Remove / Replace / Generate Fill → Refine Layers → Composite → Export.**

The application should not simply generate an image and stop there.

It should let the user take complete creative control over the generated image, modify individual elements, combine assets, preserve editable layers and produce finished professional advertising artwork.

**Primary development objective:** deliver a reliable SDXL generator and a genuine non-destructive multi-layer image editor first. Add the advanced AI editing models on top of that foundation, then expand into campaign production and video.