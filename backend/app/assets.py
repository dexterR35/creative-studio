import io
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from .config import DATA
from .schemas import uid
from .storage import now

Image.MAX_IMAGE_PIXELS = 40_000_000
MAX_UPLOAD = 30 * 1024 * 1024

def save_image(store, image, *, name='Image', generation_id=None):
    id = uid()
    image = image.convert('RGBA')
    if image.width * image.height > 40_000_000:
        raise ValueError('Images are limited to 40 megapixels.')
    path = DATA / 'assets' / f'{id}.png'
    temp = path.with_suffix('.tmp')
    image.save(temp, format='PNG')
    temp.replace(path)
    return store.put('assets', {'id': id, 'name': name[:150], 'width': image.width, 'height': image.height, 'url': f'/api/v1/assets/{id}/file', 'generation_id': generation_id, 'created_at': now()})

def import_image(store, raw, name='Imported image'):
    if len(raw) > MAX_UPLOAD:
        raise ValueError('Image uploads are limited to 30 MB.')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in {'PNG', 'JPEG', 'WEBP', 'TIFF'}:
                raise ValueError('Use PNG, JPEG, WebP or TIFF.')
            if im.width * im.height > 40_000_000:
                raise ValueError('Images are limited to 40 megapixels.')
            im.load()
            # Upload names are display text only, never disk paths.
            basename = name.replace('\\', '/').rsplit('/', 1)[-1]
            clean = ''.join(c for c in Path(basename).stem if ord(c) >= 32 and ord(c) != 127 and not 0xD800 <= ord(c) <= 0xDFFF).strip()[:150]
            return save_image(store, im, name=clean or 'Imported image')
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValueError('Invalid or oversized image.') from exc

def asset_path(store, id):
    if not store.get('assets', id):
        raise ValueError('Asset does not exist.')
    # IDs are always looked up, never interpreted as user-provided paths.
    return DATA / 'assets' / f'{store.get("assets", id)["id"]}.png'
