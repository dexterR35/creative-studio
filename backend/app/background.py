"""Read background-removal readiness from the shared ComfyUI node registry."""
from .comfy_client import comfy


def background_status():
    weights = comfy.choices('birefnet')
    return {'runtime_available': 'CreativeStudioBiRefNet' in comfy.information(),
            'variants': [{'id': variant, 'installed': any(name.replace('\\', '/').endswith(variant + '/model.safetensors') for name in weights)}
                         for variant in ('birefnet-hr', 'birefnet-matting')]}
