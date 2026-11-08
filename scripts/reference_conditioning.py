"""Shared reference ordering for Qwen and FLUX image-edit conditioning."""
import numpy as np
from PIL import Image


def reference_prompt(request, payload):
    if request.get('mask_path'):
        return ('Edit the first image only inside the white regions shown by the second image mask. '
                'Keep the black-masked surroundings unchanged. Additional images are visual references. '
                + payload['prompt'])
    return payload['prompt']


def reference_images(request, payload):
    import torch
    paths = []
    if request.get('input_path'):
        paths.append(request['input_path'])
    if request.get('mask_path'):
        paths.append(request['mask_path'])
    paths.extend(request.get('reference_paths', []))
    images = []
    for index, path in enumerate(paths):
        with Image.open(path) as source:
            rgba = source.convert('RGBA')
            image = Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB')
        if index == 0 or path == request.get('mask_path'):
            image = image.resize((payload['width'], payload['height']), Image.Resampling.LANCZOS)
        else:
            image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        images.append(torch.from_numpy(np.array(image).astype(np.float32) / 255)[None])
    return images


def encode_qwen_references(request, payload, clip, vae):
    from comfy_extras.nodes_qwen import TextEncodeQwenImage21
    images = {f'image_{index+1}': image for index, image in enumerate(reference_images(request, payload))}
    encoded = TextEncodeQwenImage21.execute(clip, reference_prompt(request, payload), payload['negative_prompt'],
                                          vae=vae if images else None, resolution=0 if images else payload['width'], images=images)
    return encoded[0], encoded[1], encoded[2] if images else None


def encode_flux_references(request, payload, clip, vae):
    import nodes
    positive = nodes.CLIPTextEncode().encode(clip, reference_prompt(request, payload))[0]
    negative = nodes.CLIPTextEncode().encode(clip, payload['negative_prompt'])[0]
    references = reference_images(request, payload)
    if references:
        from comfy_extras.nodes_edit_model import ReferenceMultiLatent
        encoded = ReferenceMultiLatent.execute(positive, {'resolution': 'keep resolution'}, negative=negative, vae=vae,
                                              images={f'image{index+1}': image for index, image in enumerate(references)})
        positive, negative = encoded[0], encoded[1]
    return positive, negative
