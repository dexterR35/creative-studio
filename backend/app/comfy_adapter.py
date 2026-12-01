"""Studio asset/history handling around inference submitted to ComfyUI's shared queue."""
import math
import uuid
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageMath

from .assets import asset_path, save_image
from .comfy_client import comfy
from .comfy_graphs import WAN_I2V_FPS, Graph, image_graph, upscale_graph, video_graph, wan_i2v_frames, wan_video_frames
from .config import DATA
from .storage import now


def execute(runtime, id, graph, label='render', *, start=0, span=95):
    runtime.check(id)
    job = runtime.store.get('jobs', id)
    runs = job.get('comfy_runs', {})
    prompt_id = runs.get(label) or str(uuid.uuid4())
    def submitted():
        runs[label] = prompt_id
        runtime.store.update('jobs', id, comfy_runs=runs)
        runtime.store.put('workbench_prompts', {'id': prompt_id, 'created_at': now()})
    def update(**values):
        if 'progress' in values:
            values['progress'] = round(start + span * values['progress'] / 100, 1)
        runtime.store.update('jobs', id, **values)
    return comfy.execute(graph, prompt_id, resume=label in runs, check=lambda: runtime.check(id), update=update, submitted=submitted)


def output_media(history, output_id, extensions):
    output = history.get('outputs', {}).get(str(output_id), {})
    for key in ('images', 'videos', 'gifs', 'files'):
        for media in output.get(key, []):
            if Path(media.get('filename', '')).suffix.lower() in extensions:
                return media
    raise ValueError('ComfyUI completed without the expected saved output.')


def upload_asset(runtime, asset_id, label, p=None, *, thumbnail=False):
    with Image.open(asset_path(runtime.store, asset_id)) as source:
        rgba = source.convert('RGBA')
    image = Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB')
    if p:
        image = image.resize((p['width'], p['height']), Image.Resampling.LANCZOS)
    elif thumbnail:
        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    return comfy.upload(image, label)


def run_image(runtime, id, p):
    images = []
    for field in ('asset_id', 'mask_id'):
        if p.get(field):
            images.append(upload_asset(runtime, p[field], id + '-' + field, p))
    for index, asset_id in enumerate(p.get('reference_ids', [])):
        images.append(upload_asset(runtime, asset_id, f'{id}-ref-{index}', p if not images else None, thumbnail=bool(images)))
    graph, output = image_graph(p, images, id)
    history = execute(runtime, id, graph)
    runtime.check(id)
    generated = comfy.image(output_media(history, output, {'.png'}))
    if p.get('asset_id'):
        source = runtime.store.get('assets', p['asset_id'])
        generated = generated.resize((source['width'], source['height']), Image.Resampling.LANCZOS)
    return save_result(runtime, id, p, generated)


def save_result(runtime, id, p, generated, mask=None):
    runtime.check(id)
    existing = runtime.store.get('jobs', id).get('comfy_result')
    if existing:
        return existing
    source_asset = None if 'variant' in p else save_image(runtime.store, generated, name=p.get('prompt', 'Generated image')[:80], generation_id=id)
    asset = source_asset
    mask_asset = None
    if p.get('mask_id') and mask is None:
        with Image.open(asset_path(runtime.store, p['mask_id'])) as source:
            mask = source.convert('L').resize(generated.size, Image.Resampling.LANCZOS)
        mask = ImageChops.multiply(mask, mask.filter(ImageFilter.GaussianBlur(p.get('feather', 0))))
    if mask is not None:
        mask_asset = save_image(runtime.store, mask, name='Subject mask' if 'variant' in p else 'AI fill mask', generation_id=id)
        generated = generated.convert('RGBA')
        generated.putalpha(ImageChops.multiply(generated.getchannel('A'), mask))
        asset = save_image(runtime.store, generated, name='Background removed' if 'variant' in p else 'Fill · ' + p['prompt'][:70], generation_id=id)
    result = {'asset_id': asset['id'], 'url': asset['url']}
    if mask_asset:
        result.update(source_asset_id=p['asset_id'] if 'variant' in p else source_asset['id'], mask_id=mask_asset['id'])
    if 'factor' in p and 'operation' not in p:
        result.update(source_asset_id=p['asset_id'], factor=p['factor'])
    runtime.store.update('jobs', id, comfy_result=result)
    if p.get('model'):
        runtime.store.put('model_validation', {'id': p['model'], 'job_id': id, 'validated_at': now(), 'runtime': 'comfy-server'})
    return result


def run_video(runtime, id, p):
    images = {}
    for key, field in (('first_frame', 'asset_id'), ('last_frame', 'last_frame_id')):
        if p.get(field):
            images[key] = upload_asset(runtime, p[field], id + '-' + key)
    graph, output = video_graph(p, images, id)
    history = execute(runtime, id, graph)
    runtime.check(id)
    target = DATA / 'assets' / f'{id}.mp4'
    comfy.download(output_media(history, output, {'.mp4'}), target)
    fps = p.get('fps', 24)
    if p['model'] == 'wan22-i2v-lightning':
        fps = WAN_I2V_FPS
        frames = wan_i2v_frames(p['duration'])
    elif p['model'] == 'wan22-5b':
        frames = wan_video_frames(p['duration'])
    elif p['model'].startswith('ltx25'):
        frames = max(1, round(p['duration'] * fps / 8)) * 8 + 1
    else:
        frames = max(5, math.ceil((max(5, round(p['duration'] * 24)) - 5) / 17) * 17 + 5)
    duration = round(frames / fps, 3)
    record = dict(id=id, name=p['prompt'][:80], width=p['width'], height=p['height'], frames=frames, fps=fps,
                  duration=duration, generate_audio=p.get('generate_audio', True), url=f'/api/v1/videos/{id}/file', generation_id=id, created_at=now())
    runtime.store.put('videos', record)
    result = {key: record[key] for key in ('url', 'frames', 'fps', 'duration', 'generate_audio')}
    result['video_id'] = id
    runtime.store.update('jobs', id, comfy_result=result)
    runtime.store.put('model_validation', {'id': p['model'], 'job_id': id, 'validated_at': now(), 'runtime': 'comfy-server'})
    return result


def tile_starts(length, tile=1536, overlap=256):
    return [0] if length <= tile else sorted(set([*range(0, length - tile, tile - overlap), length - tile]))


def tile_weights(width, height, x, y, total_width, total_height, overlap=256):
    def weights(length, start, total):
        return [min(1, (index + 1) / (overlap + 1) if start > 0 else 1,
                    (length - index) / (overlap + 1) if start + length < total else 1) for index in range(length)]
    row = Image.new('F', (width, 1))
    row.putdata(weights(width, x, total_width))
    column = Image.new('F', (1, height))
    column.putdata(weights(height, y, total_height))
    return ImageMath.lambda_eval(lambda args: args['a'] * args['b'], a=row.resize((width, height)), b=column.resize((width, height)))


def run_upscale(runtime, id, p):
    with Image.open(asset_path(runtime.store, p['asset_id'])) as source:
        original = source.convert('RGBA')
    width, height = original.width * p['factor'], original.height * p['factor']
    protection_mask = None
    mask_id = (p.get('kandinsky') or {}).get('protection_mask_id')
    if mask_id:
        runtime.check(id)
        with Image.open(asset_path(runtime.store, mask_id)) as mask:
            pixels = mask.getchannel('A')
        if not pixels.getbbox():
            raise ValueError('Paint a protection mask before upscaling.')
        protection_mask = comfy.upload(pixels, id + '-protection')
    seedvr = p['model'].startswith('seedvr2')
    reference = original.convert('RGB').resize((width, height), Image.Resampling.LANCZOS) if seedvr else original.convert('RGB')
    tiles = [(x, y) for y in tile_starts(height) for x in tile_starts(width)] if seedvr and width * height > 4_194_304 else [(0, 0)]
    channels = [Image.new('F', (width, height)) for _ in range(3)] if len(tiles) > 1 else None
    weight = Image.new('F', (width, height)) if channels else None
    for index, (x, y) in enumerate(tiles):
        runtime.check(id)
        region = reference.crop((x, y, x + min(1536, width), y + min(1536, height))) if channels else reference
        uploaded = comfy.upload(region, f'{id}-tile-{index}')
        graph, output = upscale_graph(p, uploaded, width if not channels else region.width, height if not channels else region.height, f'{id}/tile-{index}', **({'protection_mask': protection_mask} if protection_mask else {}))
        history = execute(runtime, id, graph, f'tile-{index}', start=95 * index / len(tiles), span=95 / len(tiles))
        restored = comfy.image(output_media(history, output, {'.png'})).convert('RGB')
        if channels is None:
            generated = restored.resize((width, height), Image.Resampling.LANCZOS)
        else:
            restored = restored.resize(region.size, Image.Resampling.LANCZOS)
            box = (x, y, x + region.width, y + region.height)
            mask = tile_weights(region.width, region.height, x, y, width, height)
            for canvas, component in zip(channels, restored.split()):
                blended = ImageMath.lambda_eval(lambda args: args['a'] + args['b'] * args['m'], a=canvas.crop(box), b=component.convert('F'), m=mask)
                canvas.paste(blended, box)
            weight.paste(ImageMath.lambda_eval(lambda args: args['a'] + args['b'], a=weight.crop(box), b=mask), box)
    if channels:
        generated = Image.merge('RGB', [ImageMath.lambda_eval(lambda args: args['a'] / args['w'], a=channel, w=weight).convert('L') for channel in channels])
    generated = generated.convert('RGBA')
    generated.putalpha(original.getchannel('A').resize((width, height), Image.Resampling.LANCZOS))
    return save_result(runtime, id, p, generated)


def run_background(runtime, id, p):
    uploaded = upload_asset(runtime, p['asset_id'], id + '-subject')
    weights = next((name for name in comfy.choices('birefnet') if name.replace('\\', '/').endswith(p['variant'] + '/model.safetensors')), None)
    if not weights:
        raise ValueError('ComfyUI cannot see the selected BiRefNet weights. Load the Creative Studio extension and check its model folders.')
    g = Graph()
    image = g.add('LoadImage', image=uploaded)
    mask = g.add('CreativeStudioBiRefNet', 'Removing background', image=image, weights=weights, resolution=p['resolution'])
    pixels = g.add('MaskToImage', mask=mask)
    graph, output = g.save_image(pixels, id + '/mask')
    history = execute(runtime, id, graph)
    mask = comfy.image(output_media(history, output, {'.png'})).convert('L')
    with Image.open(asset_path(runtime.store, p['asset_id'])) as source:
        original = source.convert('RGBA')
    return save_result(runtime, id, p, original, mask.resize(original.size, Image.Resampling.LANCZOS))
