"""Official local FLUX 3 prompt upsampling, without external text-model providers."""
import json
import math
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import psutil

from .config import DATA, NATIVE_RUNTIME, ROOT
from .model_catalog import CATALOG, locate

OFFICIAL_ID = 'flux3-prompt-upsampler'
OFFICIAL_REPO = 'black-forest-labs/flux-3-image-klein-pup'
OFFICIAL_TIMEOUT = 900
QUANTIZED_MODELS = [
    ('W4A8', {'path': 'text_encoders/qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors', 'size': 6724090780}),
    ('INT8', {'path': 'text_encoders/qwen3.5_9b_flux3_prompt_upsampler_int8_convrot.safetensors', 'size': 9748113996}),
]

def official_info():
    """Read file/runtime readiness only; status never imports or loads a GPU model."""
    spec = CATALOG[OFFICIAL_ID]
    system_path = locate(spec['artifacts'][1])
    bf16_path = locate(spec['artifacts'][0])
    model_path = precision = None
    for candidate_precision, item in QUANTIZED_MODELS + [('BF16 / CPU offload', spec['artifacts'][0])]:
        candidate = locate(item)
        if candidate:
            model_path, precision = candidate, candidate_precision
            break
    comfy_available = all((NATIVE_RUNTIME / relative).is_file() for relative in (
        'venv/Scripts/python.exe', 'comfy_extras/nodes_textgen.py', 'comfy/text_encoders/qwen35.py',
    ))
    hf_available = ((NATIVE_RUNTIME / 'venv/Scripts/python.exe').is_file()
                    and (NATIVE_RUNTIME / 'venv/Lib/site-packages/transformers/models/qwen3_5/modeling_qwen3_5.py').is_file()
                    and (DATA / 'runtimes/flux-pup-python/bitsandbytes/__init__.py').is_file()
                    and (DATA / 'runtimes/flux-pup-python/accelerate/__init__.py').is_file()
                    and len(spec['artifacts']) > 2 and all(locate(item) for item in spec['artifacts'][2:]))
    engine_preference = os.environ.get('AICS_FLUX_PUP_ENGINE', 'auto').strip().lower()
    if engine_preference not in {'auto', 'transformers', 'comfy'}:
        raise ValueError('AICS_FLUX_PUP_ENGINE must be auto, transformers, or comfy.')
    engine = None
    if engine_preference == 'transformers':
        model_path = bf16_path
        precision = 'NF4 / BF16 compute'
        if hf_available:
            engine = 'transformers'
    elif engine_preference == 'comfy':
        if comfy_available:
            engine = 'comfy'
    elif hf_available and bf16_path and (precision == 'BF16 / CPU offload' or not comfy_available):
        model_path, engine, precision = bf16_path, 'transformers', 'NF4 / BF16 compute'
    elif comfy_available:
        engine = 'comfy'
    installed = bool(model_path and system_path)
    info = {'model_id': OFFICIAL_ID, 'installed': installed, 'runtime_available': engine is not None, 'engine': engine,
            'precision': precision, 'missing_bytes': (0 if model_path else spec['artifacts'][0]['size'])
            + (0 if system_path else spec['artifacts'][1]['size'])}
    return info, model_path, system_path


def _selection():
    official, model_path, system_path = official_info()
    if official['installed'] and official['runtime_available']:
        return ({'available': True, 'official_only': True, 'provider': 'flux3', 'model': OFFICIAL_REPO,
                 'label': ('Official FLUX 3 · 4-bit NF4' if official['engine'] == 'transformers'
                           else 'Official FLUX 3 · ' + official['precision']),
                 'instructions': 'BFL FLUX 3 dedicated upsampler instructions',
                 'message': None, 'official': official}, model_path, system_path)
    reason = ('Official FLUX 3 upsampler files are not installed.' if not official['installed']
              else 'The official upsampler needs the compatible local model runtime.')
    return ({'available': False, 'official_only': True, 'provider': None, 'model': None,
             'label': 'Official FLUX 3 prompt upsampler unavailable', 'message': reason,
             'official': official}, None, None)


def status():
    return _selection()[0]


def canvas(width, height):
    if not width or not height:
        return ''
    d = math.gcd(int(width), int(height))
    return f'TARGET CANVAS: {int(width) // d}:{int(height) // d}\n'


def clean(text):
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.S).strip()
    return text.strip().strip('"“”').strip()


def _caption(value):
    if not isinstance(value, str):
        raise ValueError('The prompt model returned an invalid caption. Try again.')
    text = clean(value)
    if len(text.split()) < 8:
        raise ValueError('The prompt model returned an empty caption. Try again.')
    if len(text) > 4000:
        raise ValueError('The expanded caption exceeds 4,000 characters. Shorten the request and try again.')
    return text


def _terminate(process):
    """Windows venv launchers can have a second Python process holding the GPU."""
    try:
        children = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        children = []
    for child in children:
        try:
            child.terminate()
        except psutil.NoSuchProcess:
            pass
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
    _, alive = psutil.wait_procs(children, timeout=5)
    for child in alive:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(alive, timeout=5)


def _official_expand(prompt, model_path, system_path, engine='comfy'):
    try:
        system = json.loads(system_path.read_text(encoding='utf-8'))['t2i']
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError('The official upsampler instructions are invalid. Reinstall the prompt model.') from exc
    if not isinstance(system, str) or not system.strip():
        raise ValueError('The official upsampler instructions are empty. Reinstall the prompt model.')
    temp_root, log_root = DATA / 'temp', DATA / 'logs'
    temp_root.mkdir(parents=True, exist_ok=True)
    log_root.mkdir(parents=True, exist_ok=True)
    log_path = log_root / ('prompt-upsampler-' + uuid4().hex + '.log')
    with tempfile.TemporaryDirectory(prefix='flux-pup-', dir=temp_root) as work:
        request_path, result_path = Path(work) / 'request.json', Path(work) / 'result.json'
        request = {'runtime': str(NATIVE_RUNTIME), 'model_path': str(model_path.resolve()),
                   'system_prompt': system, 'prompt': prompt, 'output_path': str(result_path)}
        if engine == 'transformers':
            metadata = locate(CATALOG[OFFICIAL_ID]['artifacts'][2])
            if not metadata:
                raise ValueError('The official upsampler tokenizer files are missing. Complete the model installation.')
            request.update(metadata_path=str(metadata.parent),
                           python_packages_path=str(DATA / 'runtimes/flux-pup-python'))
        request_path.write_text(json.dumps(request), encoding='utf-8')
        env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'HF_HUB_OFFLINE': '1',
               'TRANSFORMERS_OFFLINE': '1', 'HF_HUB_DISABLE_TELEMETRY': '1'}
        with log_path.open('w', encoding='utf-8') as log:
            try:
                process = subprocess.Popen([str(NATIVE_RUNTIME / 'venv/Scripts/python.exe'), '-u',
                    str(ROOT / 'scripts' / ('flux_prompt_transformers_worker.py' if engine == 'transformers' else 'flux_prompt_worker.py')), '--request', str(request_path)],
                    cwd=str(NATIVE_RUNTIME), stdout=log, stderr=subprocess.STDOUT, env=env,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except OSError as exc:
                raise ValueError('The official prompt upsampler runtime could not start.') from exc
            try:
                process.wait(timeout=OFFICIAL_TIMEOUT)
            except subprocess.TimeoutExpired as exc:
                _terminate(process)
                raise ValueError('The official prompt upsampler timed out. Its model process was stopped.') from exc
            finally:
                if process.poll() is None:
                    _terminate(process)
        if process.returncode:
            raise ValueError('Official FLUX 3 prompt expansion failed. Details are saved in the Studio logs.')
        try:
            if result_path.stat().st_size > 65536:
                raise ValueError('Oversized upsampler result')
            result = json.loads(result_path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as exc:
            raise ValueError('The official prompt upsampler returned an invalid result. Check the Studio logs.') from exc
        if not isinstance(result, dict):
            raise ValueError('The official prompt upsampler returned an invalid result.')
        result['prompt'] = _caption(result.get('prompt'))
        return result


def expand(prompt, width=None, height=None, expected_provider=None):
    selected, model_path, system_path = _selection()
    if expected_provider and selected['provider'] != expected_provider:
        raise ValueError('The prompt expander changed. Check the selected provider and try again.')
    if not selected['available']:
        raise ValueError('Prompt expansion is unavailable. Check the official FLUX 3 upsampler in Models, or turn off Auto-expand to use your original prompt.')
    model = selected['model']
    started = time.monotonic()
    result = _official_expand(canvas(width, height) + prompt.strip(), model_path, system_path,
                              selected['official'].get('engine', 'comfy'))
    from .telemetry import token_count
    return {'prompt': result['prompt'], 'provider': 'flux3', 'model': model,
            'engine': selected['official'].get('engine', 'comfy'),
            'seconds': round(time.monotonic() - started, 1), 'peak_vram_mb': result.get('peak_vram_mb'),
            'input_tokens': token_count(result.get('input_tokens')), 'output_tokens': token_count(result.get('output_tokens', result.get('tokens')))}
