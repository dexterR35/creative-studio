"""Official FLUX prompt expansion submitted to the shared ComfyUI engine."""
import json
import math
import re
import time
import uuid

from .comfy_client import comfy
from .comfy_graphs import Graph
from .model_catalog import CATALOG, PROMPT_WEIGHTS, locate

OFFICIAL_ID = 'flux3-prompt-upsampler'
OFFICIAL_REPO = 'black-forest-labs/flux-3-image-klein-pup'


def official_info():
    names = comfy.choices('text_encoders')
    selected = next(((name, precision) for filename, precision in PROMPT_WEIGHTS for name in names
                     if name.replace('\\', '/').rsplit('/', 1)[-1] == filename), None)
    system = locate(CATALOG[OFFICIAL_ID]['artifacts'][1])
    ready = {'CLIPLoader', 'TextGenerateV2', 'SaveText'} <= comfy.information().keys()
    info = {'model_id': OFFICIAL_ID, 'installed': bool(selected and system), 'runtime_available': ready,
            'engine': 'comfy', 'precision': selected[1] if selected else None,
            'missing_bytes': (0 if selected else CATALOG[OFFICIAL_ID]['artifacts'][0]['size'])
            + (0 if system else CATALOG[OFFICIAL_ID]['artifacts'][1]['size'])}
    return info, selected[0] if selected else None, system


def status():
    official, model, system = official_info()
    available = official['installed'] and official['runtime_available']
    return {'available': available, 'official_only': True, 'provider': 'flux3' if available else None,
            'model': OFFICIAL_REPO if available else None, 'label': 'Official FLUX 3 · ComfyUI',
            'instructions': 'BFL FLUX 3 dedicated upsampler instructions', 'official': official,
            'message': None if available else 'The shared ComfyUI engine needs the official FLUX upsampler weights, instructions and text-generation nodes.'}


def canvas(width, height):
    if not width or not height:
        return ''
    divisor = math.gcd(int(width), int(height))
    return f'TARGET CANVAS: {int(width)//divisor}:{int(height)//divisor}\n'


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


def expand(prompt, width=None, height=None, expected_provider=None, *, check=lambda: None,
           update=lambda **values: None, submitted=lambda prompt_id: None):
    if expected_provider and expected_provider != 'flux3':
        raise ValueError('Select the official FLUX 3 prompt upsampler.')
    official, model_name, system_path = official_info()
    if not official['installed'] or not official['runtime_available']:
        raise ValueError('Prompt expansion is unavailable in ComfyUI. Check its official FLUX upsampler setup, or turn off Auto-expand.')
    try:
        system = json.loads(system_path.read_text(encoding='utf-8'))['t2i']
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError('The official upsampler instructions are invalid.') from exc
    if not isinstance(system, str) or not system.strip():
        raise ValueError('The official upsampler instructions are empty.')
    graph = Graph()
    clip = graph.add('CLIPLoader', clip_name=model_name, type='flux3', device='default')
    text = graph.add('TextGenerateV2', 'Expanding the prompt', clip=clip, prompt=canvas(width, height) + prompt.strip(),
                     max_length=3584, sampling_mode='on', thinking=False, use_default_template=True, mtp='off', system_prompt=system,
                     **{'sampling_mode.temperature': 1.0, 'sampling_mode.top_k': 1, 'sampling_mode.top_p': .95,
                        'sampling_mode.min_p': 0.0, 'sampling_mode.repetition_penalty': 1.0,
                        'sampling_mode.presence_penalty': 1.5, 'sampling_mode.seed': 0})
    prompt_id = str(uuid.uuid4())
    output = graph.add('SaveText', text=text, filename_prefix='Creative_Studio/Prompts/' + prompt_id, format='txt')
    started = time.monotonic()
    history = comfy.execute(graph.nodes, prompt_id, check=check, update=update, submitted=lambda: submitted(prompt_id))
    result = history.get('outputs', {}).get(output[0], {}).get('text', [])
    caption = result if isinstance(result, str) else result[0] if result else ''
    return {'prompt': _caption(caption), 'provider': 'flux3', 'model': OFFICIAL_REPO, 'engine': 'comfy',
            'seconds': round(time.monotonic()-started, 1), 'input_tokens': None, 'output_tokens': None}
