import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get('AICS_DATA_DIR', ROOT / 'AIStudioData')).resolve()
MODEL = DATA / 'models' / 'sdxl'
NATIVE_RUNTIME = Path(os.environ.get('AICS_NATIVE_RUNTIME_DIR', 'D:/ComfyUI')).resolve()
NATIVE_MODELS = DATA / 'models' / 'native'
# BiRefNet runs in this checkout's own environment with weights kept in the studio data folder.
BIREFNET_RUNTIME = Path(os.environ.get('AICS_BIREFNET_RUNTIME', ROOT / '.venv' / 'Scripts' / 'python.exe'))
BIREFNET_MODELS = Path(os.environ.get('AICS_BIREFNET_MODELS', DATA / 'models' / 'birefnet'))

def prepare_storage():
    for folder in ('models', 'assets', 'database', 'documents/projects', 'documents/autosaves', 'exports', 'datasets', 'loras', 'logs'):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
