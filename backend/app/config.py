import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('AICS_DATA_DIR', ROOT / 'AIStudioData')).resolve()
MODEL = DATA / 'models' / 'sdxl'
COMFY_PORTABLE = Path(os.environ.get('AICS_COMFY_PORTABLE_DIR', ROOT.parent / 'ComfyUI_windows_portable_nvidia' / 'ComfyUI_windows_portable')).resolve()
COMFY_ROOT = COMFY_PORTABLE / 'ComfyUI'
COMFY_URL = 'http://127.0.0.1:8188'
SHARED_MODELS = Path(os.environ.get('AICS_SHARED_MODELS_DIR', COMFY_ROOT / 'models')).resolve()
NATIVE_MODELS = DATA / 'models' / 'native'

def prepare_storage():
    for folder in ('models', 'assets', 'database', 'documents/projects', 'documents/autosaves', 'exports', 'datasets', 'loras', 'logs'):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
