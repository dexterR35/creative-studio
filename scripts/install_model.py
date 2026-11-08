"""Download only SDXL inference files, at an immutable revision, without remote code."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.config import MODEL, prepare_storage
from huggingface_hub import HfApi, snapshot_download

prepare_storage()
repo = 'stabilityai/stable-diffusion-xl-base-1.0'
manifest = MODEL / 'aics-model.json'
revision = json.loads(manifest.read_text())['revision'] if manifest.exists() else HfApi().model_info(repo).sha
print(f'Installing {repo} at revision {revision}', flush=True)
snapshot_download(repo_id=repo, revision=revision, local_dir=MODEL, allow_patterns=['*.json', 'tokenizer/*', 'tokenizer_2/*', 'text_encoder/*.fp16.safetensors', 'text_encoder_2/*.fp16.safetensors', 'unet/*.fp16.safetensors', 'vae/*.fp16.safetensors', 'LICENSE*', 'README.md'])
manifest.write_text(json.dumps({'repository': repo, 'revision': revision, 'license': 'CreativeML Open RAIL++-M'}, indent=2))
print('SDXL installed. Restart or refresh the app.', flush=True)
