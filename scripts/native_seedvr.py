"""SeedVR2 still-image restoration using the installed native implementation.

Outputs up to SINGLE_PASS_PIXELS run in one pass. Larger outputs are restored in
overlapping tiles that are colour-matched to the reference and feather-blended,
so memory stays bounded on a 16 GB card and only the run time grows.
"""
SINGLE_PASS_PIXELS = 4_194_304   # 2048 x 2048
TILE = 1536                      # output pixels per tile side
OVERLAP = 256                    # blended border between neighbouring tiles


def tile_starts(length, tile=TILE, overlap=OVERLAP):
    if length <= tile:
        return [0]
    stride = tile - overlap
    starts = list(range(0, length - tile, stride))
    starts.append(length - tile)
    return sorted(set(starts))


def feather(length, start, end, total, overlap=OVERLAP):
    """1D weights: ramps only on sides that touch another tile."""
    import numpy as np
    weights = np.ones(length, dtype=np.float32)
    ramp = np.linspace(1 / (overlap + 1), 1, overlap, dtype=np.float32)
    if start > 0:
        weights[:overlap] = np.minimum(weights[:overlap], ramp)
    if end < total:
        weights[-overlap:] = np.minimum(weights[-overlap:], ramp[::-1])
    return weights


def restore_image(request, status, progress_stage):
    import numpy as np
    from PIL import Image
    import torch
    import nodes
    from comfy_extras.nodes_seedvr import SeedVR2Preprocess, SeedVR2Conditioning, SeedVR2PostProcessing

    p = request['payload']
    source = Image.open(request['input_path']).convert('RGBA')
    size = (source.width * p['factor'], source.height * p['factor'])
    if size[0] * size[1] > request['max_output_pixels']:
        raise ValueError('The requested SeedVR2 output exceeds this computer’s configured size limit.')
    status('Loading ' + request['model_name'], 2)
    model = nodes.UNETLoader().load_unet(request['files'][0], 'default')[0]
    vae = nodes.VAELoader().load_vae(request['files'][1])[0]
    reference = np.array(source.convert('RGB').resize(size, Image.Resampling.LANCZOS)).astype(np.float32) / 255

    def restore(region):
        pixels = torch.from_numpy(np.ascontiguousarray(region))[None]
        preprocessed = SeedVR2Preprocess.execute(pixels)[0]
        latent = nodes.VAEEncodeTiled().encode(vae, preprocessed, 512, 128, 4096, 8)[0]
        positive, negative = SeedVR2Conditioning.execute(model, latent).result
        sampled = nodes.common_ksampler(model, p['seed'], 1, 1, 'euler', 'simple', positive, negative, latent)[0]
        decoded = nodes.VAEDecodeTiled().decode(vae, sampled, 512, 128, 4096, 8)[0]
        restored = SeedVR2PostProcessing.execute(decoded, pixels, p['color_correction'])[0]
        if restored.ndim == 5:
            restored = restored.reshape(-1, *restored.shape[-3:])
        out = restored[0].clamp(0, 1).cpu().numpy()
        h, w = region.shape[:2]
        if out.shape[:2] != (h, w):
            out = np.array(Image.fromarray((out * 255).round().astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)).astype(np.float32) / 255
        return out

    width, height = size
    if width * height <= SINGLE_PASS_PIXELS:
        status('Restoring image detail', 10)
        progress_stage[0] = 'Restoring image detail'
        result = restore(reference)
    else:
        xs, ys = tile_starts(width), tile_starts(height)
        tiles = [(x, y) for y in ys for x in xs]
        import comfy.utils
        current = [0]
        def tile_progress(value, total, preview=None, **kwargs):
            # Overall progress across tiles instead of restarting for each one.
            done = (current[0] - 1 + min(1, value / max(1, total))) / len(tiles)
            status(f'{progress_stage[0]}', 5 + 85 * done)
        comfy.utils.set_progress_bar_global_hook(tile_progress)
        canvas = np.zeros((height, width, 3), dtype=np.float32)
        weight = np.zeros((height, width, 1), dtype=np.float32)
        for index, (x, y) in enumerate(tiles, 1):
            w, h = min(TILE, width), min(TILE, height)
            current[0] = index
            label = f'Restoring tile {index} / {len(tiles)}'
            status(label, 5 + 85 * (index - 1) / len(tiles))
            progress_stage[0] = label
            restored = restore(reference[y:y + h, x:x + w])
            mask = (feather(h, y, y + h, height)[:, None] * feather(w, x, x + w, width)[None, :])[..., None]
            canvas[y:y + h, x:x + w] += restored * mask
            weight[y:y + h, x:x + w] += mask
        result = canvas / np.maximum(weight, 1e-6)

    status('Saving restored image', 95)
    image = Image.fromarray((np.clip(result, 0, 1) * 255).round().astype(np.uint8)).convert('RGBA')
    image.putalpha(source.getchannel('A').resize(size, Image.Resampling.LANCZOS))
    image.save(request['output_path'])
    status('Complete', 100, done=True, width=image.width, height=image.height, frames=1, peak_vram_mb=round(torch.cuda.max_memory_allocated() / 1024 ** 2))
