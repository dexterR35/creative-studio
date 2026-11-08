# Implementation status

The source architecture remains the target. This file records actual implementation scope and avoids presenting placeholder workspaces as finished model integrations.

| Phase | Available now | Remaining before phase acceptance |
|---|---|---|
| 1: Generation | Real SDXL inference, CUDA validation, local pinned model snapshot, one-worker queue, cancellation, seeds, metadata, assets, measurements | Broader GPU recovery/load benchmarks, install jobs in UI, comprehensive runtime monitoring, independent model-adapter extraction |
| 2: Editor | Independent document schema, Konva canvas, image/text/rectangle layers, transforms, blend modes, editable masks, snapshots, recovery saves, native ZIP archives, artboards and scoped exports | Groups, additional layer types, reloadable interactive undo stack, larger document performance validation |
| 3: Conventional editing | Rectangle/ellipse/lasso selections, paint and mask brushes, mask refinement, editable text, canvas/artboard sizing, per-image adjustments, transforms and exports | Retouching, standalone adjustment layers, advanced typography and snapping |
| 4: AI editing | Qwen/SDXL masked fill from composition context, image-to-image result layers, BiRefNet background removal with editable masks, RealESRGAN/UltraSharp/Nomos/SeedVR AI enhancement and before/after comparison | Dedicated SDXL inpainting, SAM/object detection, outpainting, advanced replacement controls and more restoration models |
| 5: Visual identity | Persistent style and character prompt presets | Datasets, provenance UI, captions, LoRA training process, adapter loading/evaluation |
| 6: Advanced models | Qwen-Image 2.1 Full/Turbo and FLUX.2 Klein native-process adapters and quantized model downloads; shared local encoder reuse | Broader model compatibility, multi-reference Qwen controls, runtime packaging and benchmarks |
| 7: Campaigns | Document collections, editable mobile duplicates | Linked master compositions, reusable brand elements, templates, versions, batch exports |
| 8: Video | Initial MiniMax H3 text/first-frame video generation with audio and MP4 export | Separate video document/timeline, reference-to-video controls, Wan/LTX, temporal editing workflows |

## Architecture decisions

**Canvas: Konva.** Chosen over Fabric for explicit React scene composition, selection/transform controls and Canvas 2D blend operations. Only one canvas engine is included. Konva objects are reconstructed from the application document, which is separately validated and stored. Export captures that same stage without editor selection handles, avoiding a second compositor with different blend behavior.

**Persistence: SQLite JSON records through SQLAlchemy.** This establishes durable jobs, document/history snapshots, assets, campaigns and presets without prematurely creating unused tables. It is deliberately simpler than the final normalized schema. A migration to dedicated tables and Alembic revisions remains outstanding.

**History: bounded command-labelled document snapshots.** Image bytes are immutable on disk and referenced by ID. Snapshot commands therefore do not duplicate raster image data. The frontend keeps up to 99 undo snapshots in memory; the API keeps up to 100 persistent save checkpoints. Browser reload currently starts a new interactive undo session.

**Model runtime: local-only SDXL.** FP16 weights load with `use_safetensors` and `local_files_only`; the application never runs downloaded Python model code. CPU offloading and VAE tiling are enabled. Generation, image editing and unloading use a single worker. Advanced training must use an isolated process with exclusive GPU access when implemented.

## Next implementation order

1. Finish acceptance checks for generation reproducibility, native document reopening and exported alpha/blend behavior.
2. Improve editor persistence conflict handling, persistent history recovery, keyboard controls, zoom/pan and mask painting.
3. Add brush/eraser, groups and adjustment layers with document migrations.
4. Add a separately registered dedicated inpainting model, then SAM/vision-based selections and background removal.
5. Add dataset provenance, captioning and isolated SDXL LoRA training.
6. Complete linked campaign masters, brand presets and batch exports.
7. Validate FLUX/Qwen as independent adapters; add video only after the image workflows are reliable.
