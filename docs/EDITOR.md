# Photoshop-style editor

Implemented on 2 November 2026. The editor is a working local composition workspace, with independent saved documents and immutable source assets. It does not offer full Photoshop feature parity or PSD compatibility.

## Workspace

- File, Edit, Image, Layer, Select, View and Window menus expose working actions.
- A document tab, save status, export scope and export format controls sit above the canvas.
- The contextual options bar shows the current tool, selection dimensions, brush size/opacity, grid and fit controls.
- The left toolbar includes move/transform, rectangle/ellipse/lasso selections, paint, hide/reveal mask brushes, hand/pan, text, shape and image import.
- The right side contains a persistent Layers panel and separate Properties, Masks, Adjustments, AI Tools, History and Artboards tabs.
- The canvas has transparency checkerboard, rulers, optional grid/guides, zoom controls and scroll/pan. Editor guides and handles are excluded from exports.

## Layers and masks

Image, text and rectangle layers remain editable. Layers support ordering, duplicate/delete, visibility, locks, opacity, blend mode, movement, scaling, rotation and flips. Image sources and mask images are separate assets. Mask thumbnails open the Masks panel.

Masks support white/reveal, black/hide and gray/partial transparency. Use a selection to hide or reveal an area, or paint directly with the hide/reveal brushes. Each stroke creates a new immutable mask asset and a reversible document snapshot. Masks can be disabled, removed, inverted, feathered, expanded, contracted or thresholded. Applying a mask creates a new raster layer and hides the source layer, so the original source and editable mask remain in the native project. Undo restores the prior state.

Paint uses a transparent image layer; subsequent strokes replace its asset reference with a new immutable raster image. It is a raster brush, not a full pressure-sensitive Photoshop brush engine.

## Background removal

**Properties → Remove background** or **AI Tools → Remove background** runs the installed BiRefNet HR or Matting model. The result is a new subject layer using the original source image and a separate grayscale mask. The base layer is hidden, not deleted. Undo restores the previous visibility and layer list together. Masks can be painted or refined after segmentation; complex or dark subjects may require manual corrections.

The application uses local weights beneath `AIStudioData/models/birefnet` and this checkout's own `.venv/Scripts/python.exe`. Override those with `AICS_BIREFNET_MODELS` and `AICS_BIREFNET_RUNTIME` if needed. It no longer reads lluna's `D:\Studio` folder. Inference imports the fixed vendored MIT-licensed architecture, loads local safetensors with strict key/shape checks, and does not enable remote model code. Missing runtime/weight installations are reported; a BiRefNet installer UI is not implemented yet.

Background removal shares the same coordinated GPU job queue as generation. Each job runs in an isolated process, and results remain in the asset library if the editor is left before the result can be attached.

## Generative fill and image-to-image

1. Choose a rectangle, ellipse or freehand lasso selection.
2. Open AI Tools, choose Qwen-Image 2.1 Full (40 steps), Turbo (8 steps), or SDXL, and enter the desired content.
3. Choose Generate fill.
4. The app renders the current canvas or active artboard without guides, uploads that composition and its selection mask, then queues local inference.
5. The result is attached on a separate layer with an independently editable mask.

Qwen uses the composition and mask as reference images with a local editing instruction. Its model does not itself guarantee untouched surrounding pixels; the final mask controls exactly where the generated overlay is visible. SDXL uses its image/mask pipeline. Feathering softens the boundary. Unselected source layers are never rewritten.

Image-to-image variation uses the composition as its reference and adds a complete result layer. It can be hidden or undone to recover the previous composition. H3 is not offered in this still-image editor.

## Artboards and export

The document canvas can contain named artboards with independent dimensions and transparent or solid backgrounds. Layers can be assigned to an artboard and are clipped to that board. Adding the first extra board converts existing layers into Artboard 1 and creates Artboard 2 alongside it. Resizing keeps source pixels recoverable.

Choose an artboard from the Artboards panel or select one of its layers, then choose **Artboard** as the export scope. Canvas export includes the full document area; artboard export crops to the active board. PNG preserves transparency; JPEG composites over white. WebP, TIFF and editable `.aics` archives remain available.

Native projects preserve artboards, layer membership, source assets, masks, feather/enabled state and adjustment values. These optional fields extend the current version-1 document schema; older documents load with defaults. Applications that do not know the extensions are not guaranteed to read these newer archives.

## Adjustments and history

Brightness, contrast, saturation and blur are editable per-image settings rendered by Konva’s filters. They preserve source pixels and use the same rendering path for preview/export. These are per-layer adjustments; standalone adjustment layers and clipping groups are not implemented.

The History tab exposes in-memory command snapshots, with undo/redo for masks, transformations, artboards, brush strokes, AI results and layer operations. Autosave and backend save checkpoints persist document state. Reopening a document currently starts a new interactive undo session.

## Verified

- Both installed BiRefNet variants completed real inference.
- A BiRefNet operation launched from the browser created a subject layer and mask, hid the original and retained it.
- A reveal-mask brush stroke changed the intended mask pixels to white; undo and redo worked.
- Qwen masked editing completed with an unmasked result asset, editable mask and transparent preview asset.
- Generative fill launched from the browser on an artboard completed and added its own masked layer.
- Artboard creation, independent sizing, canvas sizing and saving/reopening were exercised in the browser.
- A 1344×768 active-artboard PNG contained only its expected rectangle at `(40,40)` with correct fill and transparent margins; guides/handles were absent.
- The automated suite has 21 passing checks, including new mask morphology, immutable source preservation, artboard validation and native round-trip preservation.
- Brightness adjustment was exercised in the browser and exported: RGB values changed as expected while alpha remained identical. Reset restored the editable adjustment value to zero.
- Applying a mask in the browser created a fifth raster layer while preserving the hidden masked source layer; undo restored the four-layer composition.
- The final native archive passed ZIP integrity checks and contained two artboards, four layers and two editable masks. The revised SDXL fill path also completed a real smoke test with separate source and mask assets.

## Remaining work

Layer groups, linked smart objects, selection combination modes, advanced crop/retouching, clone/heal, object detection/SAM, pressure-sensitive brushes, standalone adjustment layers, advanced typography and persistent interactive history restoration remain future work. Large-canvas performance, complex transformed-mask interactions and every blend/filter combination still need broader browser testing.
